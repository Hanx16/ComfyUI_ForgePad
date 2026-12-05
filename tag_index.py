"""Local Danbooru and Chinese categorized tag indexer for Anima Tag Storefront.

Supports:
1. Unified full-scale Chinese Tag Supermarket (data/danbooru_supermarket.json.gz)
   compiled from Jannchie/danbooru-tags-tree + amenorira/danbooru-tags-data-zh.
2. Local zh_CN.yaml specialty shelves (e.g. Hanfu, Magic, Negative Prompts) merged alongside
   the unified supermarket, or standalone fallback when the full database is not synced yet.
3. Optional danbooru_2025.csv extended English index.
"""

from __future__ import annotations

import csv
import gzip
import json
import os
from typing import Any

import yaml

# Maps top-level Chinese category names to default Anima prompt column keys.
CATEGORY_ROUTE_MAP = {
    "人物": "character",
    "人物特征": "character",
    "服饰": "character",
    "服饰穿戴": "character",
    "汉服": "character",
    "角色 (Character)": "character",
    "作品 (Copyright)": "character",
    "同人要素": "character",
    "扩展通用词": "character",
    "限制级 (R-18)": "character",
    "表情动作": "scene",
    "动作表情": "scene",
    "环境": "scene",
    "环境场景": "scene",
    "场景": "scene",
    "物品": "scene",
    "物品道具": "scene",
    "生物动物": "scene",
    "文字图标": "scene",
    "魔法系": "scene",
    "画面": "style",
    "构图光影": "style",
    "画风制作": "style",
    "画师串 (Artist)": "style",
    "镜头": "style",
    "元标签 (Meta)": "quality",
    "反向提示词": "neg",
}

SUBCAT_ROUTE_OVERRIDES = {
    "对象": "quality",
    "画质": "quality",
}

# Local zh_CN.yaml specialty categories preserved alongside the full supermarket
LOCAL_SPECIALTY_CATS = {"汉服", "魔法系", "反向提示词"}

# Built-in compact starter categories so the Tag Storefront works out-of-the-box
# even before configuring external zh_CN.yaml / danbooru_2025.csv or syncing online.
BUILTIN_STARTER_CATEGORIES = [
    {
        "name": "画面",
        "groups": [
            {
                "name": "画质",
                "tags": {
                    "masterpiece": "杰作",
                    "best_quality": "最佳画质",
                    "highres": "高分辨率",
                    "absurdres": "超高分辨率",
                    "newest": "最新画风",
                },
            },
            {
                "name": "艺术风格",
                "tags": {
                    "anime_coloring": "动画赛璐璐",
                    "watercolor_(medium)": "水彩质感",
                    "painterly": "厚涂笔触",
                    "flat_color": "平涂色块",
                },
            },
        ],
    },
    {
        "name": "人物",
        "groups": [
            {
                "name": "对象",
                "tags": {
                    "1girl": "1个女孩",
                    "solo": "单人",
                    "1boy": "1个男孩",
                    "2girls": "2个女孩",
                },
            },
            {
                "name": "头发",
                "tags": {
                    "long_hair": "长发",
                    "short_hair": "短发",
                    "twintails": "双马尾",
                    "ponytail": "单马尾",
                    "silver_hair": "银发",
                    "blonde_hair": "金发",
                    "black_hair": "黑发",
                    "blue_eyes": "蓝瞳",
                    "red_eyes": "红瞳",
                },
            },
        ],
    },
    {
        "name": "服饰",
        "groups": [
            {
                "name": "制服",
                "tags": {
                    "sailor_uniform": "水手服",
                    "school_uniform": "校服",
                    "sundress": "夏日连衣裙",
                    "hoodie": "连帽卫衣",
                    "maid": "女仆装",
                    "white_thighhighs": "白丝过膝袜",
                    "black_thighhighs": "黑丝过膝袜",
                    "beret": "贝雷帽",
                },
            }
        ],
    },
    {
        "name": "表情动作",
        "groups": [
            {
                "name": "基础动作",
                "tags": {
                    "looking_at_viewer": "看向镜头",
                    "smile": "微笑",
                    "blush": "脸红",
                    "standing": "站姿",
                    "sitting": "坐姿",
                    "upper_body": "上半身",
                    "cowboy_shot": "七分身",
                    "full_body": "全身",
                },
            }
        ],
    },
    {
        "name": "场景",
        "groups": [
            {
                "name": "场景与光线",
                "tags": {
                    "classroom": "教室",
                    "rooftop": "天台",
                    "cafe": "咖啡厅",
                    "flower_field": "花田",
                    "golden_hour": "黄金时刻",
                    "backlighting": "逆光",
                    "depth_of_field": "景深虚化",
                },
            }
        ],
    },
    {
        "name": "反向提示词",
        "groups": [
            {
                "name": "常用负向",
                "tags": {
                    "worst_quality": "最差画质",
                    "low_quality": "低画质",
                    "bad_anatomy": "解剖畸形",
                    "extra_fingers": "多余手指",
                    "split_screen": "分屏",
                    "watermark": "水印",
                    "text": "多余文字",
                },
            }
        ],
    },
]


def format_count(n: int) -> str:
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n / 1_000:.0f}K"
    return str(n) if n > 0 else ""


class TagIndex:
    def __init__(
        self,
        zh_yaml_path: str = "",
        danbooru_csv_path: str = "",
        supermarket_gz_path: str = "",
    ) -> None:
        self.zh_yaml_path = zh_yaml_path
        self.danbooru_csv_path = danbooru_csv_path
        self.supermarket_gz_path = supermarket_gz_path
        self.categories: list[dict[str, Any]] = []
        self.zh_map: dict[str, str] = {}
        self.zh_entries: list[dict[str, Any]] = []
        self._by_en: dict[str, dict[str, Any]] = {}
        self.danbooru_entries: list[tuple[str, str, int, int, str]] = []
        self.total_danbooru = 0
        self.supermarket_loaded = False
        self.supermarket_built_at = 0
        self.loaded = False

    def reload(self) -> None:
        self.categories = []
        self.zh_map = {}
        self.zh_entries = []
        self._by_en = {}
        self.danbooru_entries = []
        self.total_danbooru = 0
        self.supermarket_loaded = False
        self.supermarket_built_at = 0
        self.loaded = False
        self.load()

    def load(self) -> None:
        if self.loaded:
            return
        self._load_danbooru_csv()
        if self.supermarket_gz_path and os.path.isfile(self.supermarket_gz_path):
            self._load_supermarket_gz()
            self._append_local_specialty_categories()
        else:
            self._load_zh_yaml()
        self.loaded = True

    def stats(self) -> dict[str, Any]:
        self.load()
        return {
            "supermarketLoaded": self.supermarket_loaded,
            "builtAt": self.supermarket_built_at,
            "categoriesCount": len(self.categories),
            "subcatsCount": sum(len(c["subcats"]) for c in self.categories),
            "totalShelfTags": sum(c["totalTags"] for c in self.categories),
            "uniqueZhTags": len(self.zh_entries),
            "danbooruCount": self.total_danbooru,
        }

    def _register_search_entry(
        self,
        item: dict[str, Any],
        cat_name: str,
        sub_name: str,
        aliases: str = "",
    ) -> None:
        en = item["en"]
        en_key = en.lower().replace(" ", "_")
        zh = item["zh"]
        if en_key not in self.zh_map and zh:
            self.zh_map[en_key] = zh
        if en_key in self._by_en:
            return
        aliases_low = aliases.lower() if aliases else ""
        rec = {
            **item,
            "enLow": en.lower(),
            "enSpaced": en.lower().replace("_", " "),
            "zhLow": zh.lower(),
            "aliasesLow": aliases_low,
            "catName": cat_name,
            "subName": sub_name,
        }
        self._by_en[en_key] = rec
        self.zh_entries.append(rec)

    def _load_danbooru_csv(self) -> None:
        if not self.danbooru_csv_path or not os.path.isfile(self.danbooru_csv_path):
            self._counts_map: dict[str, int] = {}
            return
        counts_map: dict[str, int] = {}
        entries: list[tuple[str, str, int, int, str]] = []
        with open(self.danbooru_csv_path, encoding="utf-8", errors="ignore") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 3:
                    continue
                tag = row[0].strip()
                if not tag:
                    continue
                try:
                    cat = int(row[1])
                    cnt = int(row[2])
                except ValueError:
                    continue
                aliases = row[3].strip().lower() if len(row) > 3 else ""
                tag_low = tag.lower()
                entries.append((tag, tag_low, cat, cnt, aliases))
                counts_map[tag_low] = cnt
        self.danbooru_entries = entries
        self._counts_map = counts_map
        self.total_danbooru = len(entries)

    def _load_supermarket_gz(self) -> None:
        counts_map = getattr(self, "_counts_map", {})
        with gzip.open(self.supermarket_gz_path, "rt", encoding="utf-8") as gz:
            data = json.load(gz)

        self.supermarket_built_at = int(data.get("builtAt") or 0)
        categories: list[dict[str, Any]] = []

        for cat in data.get("categories") or []:
            cname = str(cat.get("name", "")).strip()
            cid = str(cat.get("id", "")).strip()
            c_route = str(cat.get("route") or CATEGORY_ROUTE_MAP.get(cname, "character"))
            subcats_out: list[dict[str, Any]] = []

            for sub in cat.get("subcats") or []:
                sname = str(sub.get("name", "")).strip()
                sid = str(sub.get("id", "")).strip()
                s_route = str(sub.get("route") or c_route)
                tags_out: list[dict[str, Any]] = []

                for t in sub.get("tags") or []:
                    en = str(t.get("en", "")).strip()
                    if not en:
                        continue
                    en_key = en.lower().replace(" ", "_")
                    zh = str(t.get("zh") or en.replace("_", " ")).strip()
                    cnt = max(int(t.get("count") or 0), counts_map.get(en_key, 0))
                    note = str(t.get("note") or "").strip()
                    aliases = str(t.get("aliases") or "").strip()
                    route = str(t.get("route") or s_route)
                    item: dict[str, Any] = {
                        "en": en,
                        "zh": zh,
                        "count": format_count(cnt) if route != "neg" else "负向",
                        "rawCount": cnt,
                        "route": route,
                    }
                    if note:
                        item["note"] = note
                    tags_out.append(item)
                    self._register_search_entry(item, cname, sname, aliases=aliases)

                if tags_out:
                    subcats_out.append(
                        {
                            "id": sid,
                            "name": sname,
                            "route": s_route,
                            "tags": tags_out,
                        }
                    )

            if subcats_out:
                categories.append(
                    {
                        "id": cid,
                        "name": cname,
                        "route": c_route,
                        "totalTags": int(cat.get("totalTags") or sum(len(s["tags"]) for s in subcats_out)),
                        "subcats": subcats_out,
                    }
                )

        self.categories = categories
        self.supermarket_loaded = True

    def _parse_yaml_categories(self, raw: list[Any], only_names: set[str] | None = None, id_prefix: str = "c") -> list[dict[str, Any]]:
        counts_map = getattr(self, "_counts_map", {})
        out_cats: list[dict[str, Any]] = []

        for ci, cat in enumerate(raw):
            if not isinstance(cat, dict):
                continue
            cname = str(cat.get("name", f"分类{ci + 1}")).strip()
            if only_names is not None and cname not in only_names:
                continue
            c_route = CATEGORY_ROUTE_MAP.get(cname, "character")
            subcats_out: list[dict[str, Any]] = []
            total_tags = 0

            for si, grp in enumerate(cat.get("groups") or []):
                if not isinstance(grp, dict):
                    continue
                gname = str(grp.get("name", f"分组{si + 1}")).strip()
                g_route = SUBCAT_ROUTE_OVERRIDES.get(gname, c_route)
                tags_dict = grp.get("tags") or {}
                if not isinstance(tags_dict, dict):
                    continue
                tag_items: list[dict[str, Any]] = []
                for en_raw, zh_raw in tags_dict.items():
                    en = str(en_raw).strip()
                    zh = str(zh_raw).strip() if zh_raw is not None else en
                    if not en:
                        continue
                    en_key = en.lower().replace(" ", "_")
                    existing = self._by_en.get(en_key)
                    cnt = max(counts_map.get(en_key, 0), existing["rawCount"] if existing else 0)
                    item: dict[str, Any] = {
                        "en": en,
                        "zh": zh,
                        "count": format_count(cnt) if c_route != "neg" else "负向",
                        "rawCount": cnt,
                        "route": g_route,
                    }
                    if existing and existing.get("note"):
                        item["note"] = existing["note"]
                    tag_items.append(item)
                    self._register_search_entry(item, cname, gname)
                if tag_items:
                    total_tags += len(tag_items)
                    subcats_out.append(
                        {
                            "id": f"{id_prefix}{ci}_s{si}",
                            "name": gname,
                            "route": g_route,
                            "tags": tag_items,
                        }
                    )

            if subcats_out:
                out_cats.append(
                    {
                        "id": f"{id_prefix}{ci}",
                        "name": cname,
                        "route": c_route,
                        "totalTags": total_tags,
                        "subcats": subcats_out,
                    }
                )
        return out_cats

    def _append_local_specialty_categories(self) -> None:
        if self.zh_yaml_path and os.path.isfile(self.zh_yaml_path):
            with open(self.zh_yaml_path, encoding="utf-8", errors="ignore") as f:
                raw = yaml.safe_load(f) or []
            extras = self._parse_yaml_categories(raw, only_names=LOCAL_SPECIALTY_CATS, id_prefix="loc_")
        else:
            extras = self._parse_yaml_categories(BUILTIN_STARTER_CATEGORIES, only_names={"反向提示词"}, id_prefix="loc_")
        self.categories.extend(extras)

    def _load_zh_yaml(self) -> None:
        if self.zh_yaml_path and os.path.isfile(self.zh_yaml_path):
            with open(self.zh_yaml_path, encoding="utf-8", errors="ignore") as f:
                raw = yaml.safe_load(f) or []
        else:
            raw = BUILTIN_STARTER_CATEGORIES
        self.categories = self._parse_yaml_categories(raw, only_names=None, id_prefix="c")

    def tree(self) -> list[dict[str, Any]]:
        """Return lightweight category/subcategory metadata without tag payloads."""
        self.load()
        return [
            {
                "id": c["id"],
                "name": c["name"],
                "route": c["route"],
                "totalTags": c["totalTags"],
                "subcats": [
                    {
                        "id": s["id"],
                        "name": s["name"],
                        "route": s["route"],
                        "count": len(s["tags"]),
                    }
                    for s in c["subcats"]
                ],
            }
            for c in self.categories
        ]

    def get_items(
        self,
        cat_id: str,
        subcat_id: str = "all",
        offset: int = 0,
        limit: int = 60,
    ) -> dict[str, Any]:
        """Return paginated tag items for a single category / subcategory."""
        self.load()
        cat = next((c for c in self.categories if c["id"] == cat_id), None)
        if not cat:
            return {"items": [], "total": 0, "hasMore": False, "catName": "", "subName": ""}

        if subcat_id and subcat_id != "all":
            sub = next((s for s in cat["subcats"] if s["id"] == subcat_id), None)
            if not sub:
                return {"items": [], "total": 0, "hasMore": False, "catName": cat["name"], "subName": ""}
            pool = sub["tags"]
            total = len(pool)
            sliced = pool[offset : offset + limit]
            return {
                "catId": cat["id"],
                "catName": cat["name"],
                "subId": sub["id"],
                "subName": sub["name"],
                "route": sub["route"],
                "total": total,
                "offset": offset,
                "hasMore": (offset + len(sliced)) < total,
                "items": sliced,
            }

        # Deduplicated flattened view across subcategories (sorted by popularity)
        flat: list[dict[str, Any]] = []
        seen_en: set[str] = set()
        for s in cat["subcats"]:
            for t in s["tags"]:
                ek = t["en"].lower()
                if ek in seen_en:
                    continue
                seen_en.add(ek)
                flat.append({**t, "subName": s["name"]})
        total = len(flat)
        sliced = flat[offset : offset + limit]
        return {
            "catId": cat["id"],
            "catName": cat["name"],
            "subId": "all",
            "subName": "全部货架",
            "route": cat["route"],
            "total": total,
            "offset": offset,
            "hasMore": (offset + len(sliced)) < total,
            "items": sliced,
        }

    def lookup_favorites(self, fav_list: list[str]) -> list[dict[str, Any]]:
        """Enrich favorite English tags with localized Chinese labels and counts."""
        self.load()
        out: list[dict[str, Any]] = []
        for raw_en in fav_list:
            key = raw_en.strip().lower().replace(" ", "_")
            if not key:
                continue
            hit = self._by_en.get(key)
            if hit:
                item = {
                    "en": hit["en"],
                    "zh": hit["zh"],
                    "count": hit["count"],
                    "route": hit["route"],
                }
                if hit.get("note"):
                    item["note"] = hit["note"]
                out.append(item)
            else:
                out.append(
                    {
                        "en": raw_en,
                        "zh": self.zh_map.get(key, raw_en.replace("_", " ")),
                        "count": "★",
                        "route": "character",
                    }
                )
        return out

    def search(self, query: str, limit: int = 80) -> list[dict[str, Any]]:
        self.load()
        q = query.strip().lower()
        if not q:
            return []
        q_under = q.replace(" ", "_")
        q_space = q.replace("_", " ")

        results: list[dict[str, Any]] = []
        seen: set[str] = set()

        zh_hits: list[tuple[int, dict[str, Any]]] = []
        for entry in self.zh_entries:
            en_low = entry["enLow"]
            en_sp = entry["enSpaced"]
            zh_low = entry["zhLow"]
            aliases_low = entry.get("aliasesLow", "")
            score = 0
            if zh_low == q or en_low == q_under or en_sp == q_space:
                score = 400
            elif zh_low.startswith(q) or en_low.startswith(q_under) or en_sp.startswith(q_space):
                score = 300
            elif q in zh_low or q_under in en_low or q_space in en_sp:
                score = 200
            elif aliases_low and (q in aliases_low or q_under in aliases_low or q_space in aliases_low):
                score = 120
            if score:
                zh_hits.append((score, entry))

        zh_hits.sort(key=lambda x: (-x[0], -x[1]["rawCount"]))
        for _, e in zh_hits[:limit]:
            key = e["en"].lower().replace(" ", "_")
            if key in seen:
                continue
            seen.add(key)
            rec = {
                "en": e["en"],
                "zh": e["zh"],
                "count": e["count"],
                "route": e["route"],
                "source": f"{e['catName']} · {e['subName']}",
            }
            if e.get("note"):
                rec["note"] = e["note"]
            results.append(rec)
            if len(results) >= limit:
                return results

        danbooru_cat_route = {
            0: "character",
            1: "style",
            3: "character",
            4: "character",
            5: "quality",
        }
        for tag, tag_low, cat, cnt, aliases in self.danbooru_entries:
            if tag_low in seen:
                continue
            if (
                q_under in tag_low
                or (q_space != q_under and q_space in tag_low.replace("_", " "))
                or (aliases and q_under in aliases)
            ):
                seen.add(tag_low)
                zh_label = self.zh_map.get(tag_low, "")
                results.append(
                    {
                        "en": tag,
                        "zh": zh_label or tag.replace("_", " "),
                        "count": format_count(cnt),
                        "route": danbooru_cat_route.get(cat, "character"),
                        "source": "Danbooru 2025",
                    }
                )
                if len(results) >= limit:
                    break

        return results
