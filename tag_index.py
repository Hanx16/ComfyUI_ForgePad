"""Local Danbooru and Chinese categorized tag indexer for Anima Tag Storefront."""

from __future__ import annotations

import csv
import os
from typing import Any

import yaml

# Maps top-level Chinese category names to default Anima prompt column keys.
CATEGORY_ROUTE_MAP = {
    "人物": "character",
    "服饰": "character",
    "汉服": "character",
    "表情动作": "scene",
    "环境": "scene",
    "场景": "scene",
    "物品": "scene",
    "魔法系": "scene",
    "画面": "style",
    "镜头": "style",
    "反向提示词": "neg",
}

SUBCAT_ROUTE_OVERRIDES = {
    "对象": "quality",
    "画质": "quality",
}

# Built-in compact starter categories so the Tag Storefront works out-of-the-box
# even before configuring external zh_CN.yaml / danbooru_2025.csv dictionaries.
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
    def __init__(self, zh_yaml_path: str = "", danbooru_csv_path: str = "") -> None:
        self.zh_yaml_path = zh_yaml_path
        self.danbooru_csv_path = danbooru_csv_path
        self.categories: list[dict[str, Any]] = []
        self.zh_map: dict[str, str] = {}
        self.zh_entries: list[dict[str, Any]] = []
        self.danbooru_entries: list[tuple[str, str, int, int, str]] = []
        self.total_danbooru = 0
        self.loaded = False

    def load(self) -> None:
        if self.loaded:
            return
        self._load_danbooru_csv()
        self._load_zh_yaml()
        self.loaded = True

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

    def _load_zh_yaml(self) -> None:
        counts_map = getattr(self, "_counts_map", {})
        if self.zh_yaml_path and os.path.isfile(self.zh_yaml_path):
            with open(self.zh_yaml_path, encoding="utf-8", errors="ignore") as f:
                raw = yaml.safe_load(f) or []
        else:
            raw = BUILTIN_STARTER_CATEGORIES

        categories: list[dict[str, Any]] = []
        zh_entries: list[dict[str, Any]] = []
        seen_zh: set[str] = set()

        for ci, cat in enumerate(raw):
            if not isinstance(cat, dict):
                continue
            cname = str(cat.get("name", f"分类{ci + 1}")).strip()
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
                    cnt = counts_map.get(en_key, 0)
                    item = {
                        "en": en,
                        "zh": zh,
                        "count": format_count(cnt) if c_route != "neg" else "负向",
                        "rawCount": cnt,
                        "route": g_route,
                    }
                    tag_items.append(item)
                    if en_key not in self.zh_map:
                        self.zh_map[en_key] = zh
                    if en_key not in seen_zh:
                        seen_zh.add(en_key)
                        zh_entries.append(
                            {
                                **item,
                                "enLow": en.lower(),
                                "enSpaced": en.lower().replace("_", " "),
                                "zhLow": zh.lower(),
                                "catName": cname,
                                "subName": gname,
                            }
                        )
                if tag_items:
                    total_tags += len(tag_items)
                    subcats_out.append(
                        {
                            "id": f"c{ci}_s{si}",
                            "name": gname,
                            "route": g_route,
                            "tags": tag_items,
                        }
                    )

            if subcats_out:
                categories.append(
                    {
                        "id": f"c{ci}",
                        "name": cname,
                        "route": c_route,
                        "totalTags": total_tags,
                        "subcats": subcats_out,
                    }
                )

        self.categories = categories
        self.zh_entries = zh_entries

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

        # Flattened paginated view across all subcategories in this category
        flat: list[dict[str, Any]] = []
        for s in cat["subcats"]:
            for t in s["tags"]:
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
        by_en = {e["en"].lower().replace(" ", "_"): e for e in self.zh_entries}
        out: list[dict[str, Any]] = []
        for raw_en in fav_list:
            key = raw_en.strip().lower().replace(" ", "_")
            if not key:
                continue
            hit = by_en.get(key)
            if hit:
                out.append(
                    {
                        "en": hit["en"],
                        "zh": hit["zh"],
                        "count": hit["count"],
                        "route": hit["route"],
                    }
                )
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
            score = 0
            if zh_low == q or en_low == q_under or en_sp == q_space:
                score = 300
            elif zh_low.startswith(q) or en_low.startswith(q_under) or en_sp.startswith(q_space):
                score = 200
            elif q in zh_low or q_under in en_low or q_space in en_sp:
                score = 100
            if score:
                zh_hits.append((score, entry))

        zh_hits.sort(key=lambda x: (-x[0], -x[1]["rawCount"]))
        for _, e in zh_hits[:limit]:
            key = e["en"].lower().replace(" ", "_")
            if key in seen:
                continue
            seen.add(key)
            results.append(
                {
                    "en": e["en"],
                    "zh": e["zh"],
                    "count": e["count"],
                    "route": e["route"],
                    "source": f"{e['catName']} · {e['subName']}",
                }
            )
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
