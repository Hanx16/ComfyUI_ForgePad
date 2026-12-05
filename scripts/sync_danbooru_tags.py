"""Download and compile the unified Chinese Danbooru Tag Supermarket database.

Data sources:
1. Jannchie/danbooru-tags-tree (v3 structured Danbooru general taxonomy + zh-CN labels + frequency)
2. amenorira/danbooru-tags-data-zh (MIT, 100k+ curated zh-CN translations, aliases, notes,
   covering general, artist, character, copyright, and meta tags)

Output:
- data/danbooru_supermarket.json.gz (compact indexed structure consumed by tag_index.py)
"""

from __future__ import annotations

import csv
import gzip
import io
import json
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

import yaml

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
OUTPUT_PATH = DATA_DIR / "danbooru_supermarket.json.gz"

TOP_CAT_META: list[tuple[str, str, str]] = [
    ("character", "人物特征", "character"),
    ("apparel", "服饰穿戴", "character"),
    ("dynamics", "动作表情", "scene"),
    ("composition", "构图光影", "style"),
    ("environment", "环境场景", "scene"),
    ("object", "物品道具", "scene"),
    ("creature", "生物动物", "scene"),
    ("production", "画风制作", "style"),
    ("text", "文字图标", "scene"),
    ("fandom", "同人要素", "character"),
    ("explicit", "限制级 (R-18)", "character"),
]

SUB_ROUTE_OVERRIDES: dict[str, str] = {
    "character.demographic": "quality",
    "production.quality_control": "quality",
    "production.format": "quality",
}


def load_hf_mirror() -> str:
    cfg_path = BASE_DIR / "config.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            mirror = str(cfg.get("hf_mirror") or "").strip().rstrip("/")
            if mirror:
                return mirror
        except Exception:
            pass
    return "https://huggingface.co"


def fetch_bytes(urls: list[str], label: str, timeout: float = 45.0) -> tuple[bytes, str]:
    last_err: Exception | None = None
    for url in urls:
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ForgePad-TagSync/1.0"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    data = resp.read()
                    if data:
                        return data, url
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed to download {label}: {last_err}")


def collect_tree_tags(node: Any) -> list[str]:
    out: list[str] = []
    if isinstance(node, list):
        for item in node:
            if isinstance(item, str) and item.strip():
                out.append(item.strip())
    elif isinstance(node, dict):
        for v in node.values():
            out.extend(collect_tree_tags(v))
    return out


def parse_amenorira_csv(raw_bytes: bytes) -> dict[str, dict[str, Any]]:
    text = raw_bytes.decode("utf-8-sig", errors="ignore")
    reader = csv.DictReader(io.StringIO(text))
    result: dict[str, dict[str, Any]] = {}
    for row in reader:
        tag = (row.get("tag") or "").strip()
        if not tag:
            continue
        key = tag.lower().replace(" ", "_")
        try:
            cnt = int(row.get("count") or 0)
        except ValueError:
            cnt = 0
        try:
            cat_num = int(row.get("category") or 0)
        except ValueError:
            cat_num = 0
        zh = (row.get("zh") or "").strip()
        aliases = (row.get("aliases") or "").strip()
        notes = (row.get("notes") or "").strip()
        result[key] = {
            "en": tag,
            "zh": zh,
            "count": cnt,
            "catNum": cat_num,
            "aliases": aliases,
            "note": notes[:140],
        }
    return result


def build_bucketed_subcats(
    prefix_id: str,
    entries: list[dict[str, Any]],
    route: str,
    top_hot_n: int = 500,
    high_hot_n: int = 1500,
) -> list[dict[str, Any]]:
    """Group large entity catalogs (artists/characters/copyrights) into hot + alpha shelves."""
    sorted_entries = sorted(entries, key=lambda x: (-x["count"], x["en"]))
    subcats: list[dict[str, Any]] = []

    if top_hot_n > 0 and sorted_entries:
        subcats.append(
            {
                "id": f"{prefix_id}_hot1",
                "name": f"热门 TOP {min(top_hot_n, len(sorted_entries))}",
                "route": route,
                "tags": sorted_entries[:top_hot_n],
            }
        )
    if high_hot_n > 0 and len(sorted_entries) > top_hot_n:
        end_idx = min(top_hot_n + high_hot_n, len(sorted_entries))
        subcats.append(
            {
                "id": f"{prefix_id}_hot2",
                "name": f"高人气 ({top_hot_n + 1}–{end_idx})",
                "route": route,
                "tags": sorted_entries[top_hot_n:end_idx],
            }
        )

    alpha_groups: list[tuple[str, str, set[str]]] = [
        ("af", "A–F", set("abcdef")),
        ("gl", "G–L", set("ghijkl")),
        ("mr", "M–R", set("mnopqr")),
        ("sz", "S–Z", set("stuvwxyz")),
    ]
    buckets: dict[str, list[dict[str, Any]]] = {k: [] for k, _, _ in alpha_groups}
    buckets["other"] = []

    for item in sorted_entries:
        ch = item["en"][:1].lower()
        placed = False
        for k, _, chars in alpha_groups:
            if ch in chars:
                buckets[k].append(item)
                placed = True
                break
        if not placed:
            buckets["other"].append(item)

    for k, label, _ in alpha_groups:
        if buckets[k]:
            subcats.append({"id": f"{prefix_id}_{k}", "name": label, "route": route, "tags": buckets[k]})
    if buckets["other"]:
        subcats.append({"id": f"{prefix_id}_other", "name": "数字/符号", "route": route, "tags": buckets["other"]})

    return subcats


def sync_danbooru_supermarket(progress_cb: Any = None) -> dict[str, Any]:
    t0 = time.time()
    hf_base = load_hf_mirror()

    def log(msg: str) -> None:
        if progress_cb:
            progress_cb(msg)
        else:
            print(msg, flush=True)

    # 1. Fetch Jannchie danbooru-tags-tree YAML + multilingual + frequency
    jannchie_base_urls = [
        "https://raw.githubusercontent.com/Jannchie/danbooru-tags-tree/main/data/source",
        "https://fastly.jsdelivr.net/gh/Jannchie/danbooru-tags-tree@main/data/source",
        "https://cdn.jsdelivr.net/gh/Jannchie/danbooru-tags-tree@main/data/source",
    ]
    log("Downloading Danbooru taxonomy tree (Jannchie/danbooru-tags-tree)...")
    tree_raw, tree_src = fetch_bytes([f"{b}/danbooru_tag_tree_v3.yaml" for b in jannchie_base_urls], "tag_tree_v3.yaml")
    multi_raw, _ = fetch_bytes(
        [f"{b}/danbooru_tag_tree_v3.multilingual.yaml" for b in jannchie_base_urls], "tag_tree_v3.multilingual.yaml"
    )
    freq_raw, _ = fetch_bytes(
        [f"{b}/tag_frequency_general.csv" for b in jannchie_base_urls], "tag_frequency_general.csv"
    )

    tree_data = yaml.safe_load(tree_raw.decode("utf-8", errors="ignore")) or {}
    multi_data = yaml.safe_load(multi_raw.decode("utf-8", errors="ignore")) or {}

    freq_map: dict[str, int] = {}
    for row in csv.reader(io.StringIO(freq_raw.decode("utf-8-sig", errors="ignore"))):
        if len(row) >= 2:
            k = row[0].strip().lower().replace(" ", "_")
            try:
                freq_map[k] = int(row[1])
            except ValueError:
                pass

    # 2. Fetch amenorira/danbooru-tags-data-zh (all 5 CSVs: general, artist, character, copyright, meta)
    amen_bases = [
        f"{hf_base}/datasets/ame-la/danbooru-tags-data-zh/resolve/main/tags",
        "https://raw.githubusercontent.com/amenorira/danbooru-tags-data-zh/main/tags",
        "https://fastly.jsdelivr.net/gh/amenorira/danbooru-tags-data-zh@main/tags",
    ]
    if hf_base != "https://huggingface.co":
        amen_bases.append("https://huggingface.co/datasets/ame-la/danbooru-tags-data-zh/resolve/main/tags")

    amen_tables: dict[str, dict[str, dict[str, Any]]] = {}
    amen_all: dict[str, dict[str, Any]] = {}
    for part in ("general", "artist", "character", "copyright", "meta"):
        log(f"Downloading curated Chinese dictionary ({part}.csv)...")
        raw_csv, _ = fetch_bytes([f"{b}/{part}.csv" for b in amen_bases], f"amenorira/{part}.csv")
        parsed = parse_amenorira_csv(raw_csv)
        amen_tables[part] = parsed
        for k, v in parsed.items():
            if k not in amen_all:
                amen_all[k] = v

    def cat_label(dot_key: str, fallback: str) -> str:
        node = multi_data.get(f"category.{dot_key}")
        if isinstance(node, dict):
            lbl = str(node.get("zh-CN") or node.get("en") or "").strip()
            if lbl:
                return lbl
        return fallback.replace("_", " ")

    def make_tag_record(en_raw: str, route: str) -> dict[str, Any]:
        key = en_raw.strip().lower().replace(" ", "_")
        am = amen_all.get(key)
        mt = multi_data.get(f"tag.{en_raw}") or multi_data.get(f"tag.{key}")
        mt_zh = str(mt.get("zh-CN") or "").strip() if isinstance(mt, dict) else ""

        zh = (am["zh"] if am and am["zh"] else "") or mt_zh or en_raw.replace("_", " ")
        cnt = max(am["count"] if am else 0, freq_map.get(key, 0))
        rec: dict[str, Any] = {
            "en": en_raw.strip(),
            "zh": zh,
            "count": cnt,
            "route": route,
        }
        if am and am["note"]:
            rec["note"] = am["note"]
        if am and am["aliases"]:
            rec["aliases"] = am["aliases"]
        return rec

    # 3. Build structured general categories from Jannchie v3 tree
    log("Compiling unified categorized tag supermarket...")
    categories: list[dict[str, Any]] = []
    tree_covered_keys: set[str] = set()

    for ci, (top_key, top_zh, default_route) in enumerate(TOP_CAT_META):
        subtree = tree_data.get(top_key)
        if not isinstance(subtree, dict):
            continue
        subcats: list[dict[str, Any]] = []
        cat_total = 0

        for si, (l2_key, l2_val) in enumerate(subtree.items()):
            dot_l2 = f"{top_key}.{l2_key}"
            l2_zh = cat_label(dot_l2, l2_key)
            l2_route = SUB_ROUTE_OVERRIDES.get(dot_l2, default_route)
            l2_tags_all = collect_tree_tags(l2_val)

            # Expand very large 2nd-level branches (e.g. body, garment, pose, action, expression)
            # into focused 3rd-level shelves while keeping total pills concise.
            if isinstance(l2_val, dict) and len(l2_val) > 1 and len(l2_tags_all) >= 400:
                for ti, (l3_key, l3_val) in enumerate(l2_val.items()):
                    raw_tags = collect_tree_tags(l3_val)
                    seen_local: set[str] = set()
                    recs: list[dict[str, Any]] = []
                    for t in raw_tags:
                        tk = t.lower().replace(" ", "_")
                        if tk in seen_local:
                            continue
                        seen_local.add(tk)
                        tree_covered_keys.add(tk)
                        recs.append(make_tag_record(t, l2_route))
                    if not recs:
                        continue
                    recs.sort(key=lambda x: (-x["count"], x["en"]))
                    l3_zh = cat_label(f"{dot_l2}.{l3_key}", l3_key)
                    sub_name = l3_zh if l3_zh == l2_zh else f"{l2_zh} · {l3_zh}"
                    subcats.append(
                        {
                            "id": f"t{ci}_s{si}_{ti}",
                            "name": sub_name,
                            "route": l2_route,
                            "tags": recs,
                        }
                    )
                    cat_total += len(recs)
            else:
                seen_local = set()
                recs = []
                for t in l2_tags_all:
                    tk = t.lower().replace(" ", "_")
                    if tk in seen_local:
                        continue
                    seen_local.add(tk)
                    tree_covered_keys.add(tk)
                    recs.append(make_tag_record(t, l2_route))
                if not recs:
                    continue
                recs.sort(key=lambda x: (-x["count"], x["en"]))
                subcats.append(
                    {
                        "id": f"t{ci}_s{si}",
                        "name": l2_zh,
                        "route": l2_route,
                        "tags": recs,
                    }
                )
                cat_total += len(recs)

        if subcats:
            categories.append(
                {
                    "id": f"t{ci}",
                    "name": top_zh,
                    "route": default_route,
                    "totalTags": cat_total,
                    "subcats": subcats,
                }
            )

    # 4. Append amenorira general tags not yet covered in Jannchie tree as an extra shelf
    extra_general = [
        {
            "en": v["en"],
            "zh": v["zh"] or v["en"].replace("_", " "),
            "count": v["count"],
            "route": "character",
            **({"note": v["note"]} if v["note"] else {}),
            **({"aliases": v["aliases"]} if v["aliases"] else {}),
        }
        for k, v in amen_tables["general"].items()
        if k not in tree_covered_keys
    ]
    if extra_general:
        extra_general.sort(key=lambda x: (-x["count"], x["en"]))
        categories.append(
            {
                "id": "am_general",
                "name": "扩展通用词",
                "route": "character",
                "totalTags": len(extra_general),
                "subcats": build_bucketed_subcats("amg", extra_general, "character", top_hot_n=500, high_hot_n=1500),
            }
        )

    # 5. Append Artist, Character, Copyright, and Meta shelves from amenorira
    entity_specs = [
        ("am_artist", "画师串 (Artist)", "style", "artist", 500, 1500),
        ("am_character", "角色 (Character)", "character", "character", 500, 1500),
        ("am_copyright", "作品 (Copyright)", "character", "copyright", 300, 1000),
        ("am_meta", "元标签 (Meta)", "quality", "meta", 0, 0),
    ]
    for cid, cname, croute, part_key, hot1, hot2 in entity_specs:
        entries = [
            {
                "en": v["en"],
                "zh": v["zh"] or v["en"].replace("_", " "),
                "count": v["count"],
                "route": croute,
                **({"note": v["note"]} if v["note"] else {}),
                **({"aliases": v["aliases"]} if v["aliases"] else {}),
            }
            for v in amen_tables[part_key].values()
        ]
        if not entries:
            continue
        entries.sort(key=lambda x: (-x["count"], x["en"]))
        if hot1 > 0:
            subcats = build_bucketed_subcats(cid, entries, croute, top_hot_n=hot1, high_hot_n=hot2)
        else:
            subcats = [{"id": f"{cid}_all", "name": "全部元标签", "route": croute, "tags": entries}]
        categories.append(
            {
                "id": cid,
                "name": cname,
                "route": croute,
                "totalTags": len(entries),
                "subcats": subcats,
            }
        )

    # Compact storage: keep full structured categories plus unique counts metadata
    total_categorized = sum(c["totalTags"] for c in categories)
    payload = {
        "version": 1,
        "builtAt": int(time.time()),
        "sources": {
            "taxonomy": "Jannchie/danbooru-tags-tree (v3)",
            "dictionary": "amenorira/danbooru-tags-data-zh",
            "treeUrl": tree_src,
        },
        "stats": {
            "categoriesCount": len(categories),
            "subcatsCount": sum(len(c["subcats"]) for c in categories),
            "totalCategorizedTags": total_categorized,
            "uniqueCuratedTags": len(amen_all),
        },
        "categories": categories,
    }

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = OUTPUT_PATH.with_suffix(".gz.tmp")
    with gzip.open(tmp_path, "wt", encoding="utf-8", compresslevel=6) as gz:
        json.dump(payload, gz, ensure_ascii=False, separators=(",", ":"))
    tmp_path.replace(OUTPUT_PATH)

    elapsed = round(time.time() - t0, 1)
    size_mb = round(OUTPUT_PATH.stat().st_size / (1024 * 1024), 2)
    summary = {
        **payload["stats"],
        "fileSizeMB": size_mb,
        "elapsedSec": elapsed,
        "outputPath": str(OUTPUT_PATH),
    }
    log(
        f"Done in {elapsed}s -> {OUTPUT_PATH.name} ({size_mb} MB): "
        f"{summary['categoriesCount']} categories, {summary['subcatsCount']} subcats, "
        f"{summary['totalCategorizedTags']:,} shelf entries ({summary['uniqueCuratedTags']:,} curated zh-CN tags)."
    )
    return summary


if __name__ == "__main__":
    try:
        res = sync_danbooru_supermarket()
        print(json.dumps(res, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"Sync failed: {exc}", file=sys.stderr)
        sys.exit(1)
