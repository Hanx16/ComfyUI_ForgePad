"""Local indexer for hide1/MOSS-Image-Character-Catalog (34,249 entries)."""

from __future__ import annotations

import gzip
import json
from collections import Counter
from pathlib import Path
from typing import Any

CATALOG_GZ = Path(__file__).resolve().parent / "data" / "moss_character_catalog.json.gz"


class MossCharacterCatalog:
    def __init__(self, gz_path: Path = CATALOG_GZ) -> None:
        self.gz_path = gz_path
        self.entries: list[dict[str, Any]] = []
        self.top_series: list[dict[str, Any]] = []
        self.hair_colors: list[str] = []
        self.eye_colors: list[str] = []
        self.genders: list[str] = []
        self.total_characters = 0
        self.total_styles = 0
        self.loaded = False

    def reload(self) -> None:
        self.loaded = False
        self.load()

    def load(self) -> None:
        if self.loaded or not self.gz_path.is_file():
            return
        with gzip.open(self.gz_path, "rt", encoding="utf-8", errors="ignore") as f:
            raw = json.load(f)

        items_raw = raw.get("entries", []) if isinstance(raw, dict) else raw
        entries: list[dict[str, Any]] = []
        series_counter: Counter[str] = Counter()
        hair_counter: Counter[str] = Counter()
        eye_counter: Counter[str] = Counter()
        gender_counter: Counter[str] = Counter()
        n_char = 0
        n_style = 0

        for e in items_raw:
            if e.get("deleted") or e.get("hidden"):
                continue
            name = str(e.get("name") or "").strip()
            if not name:
                continue
            cp = str(e.get("copyright") or "original").strip() or "original"
            kind = str(e.get("kind") or "character").strip()
            facets = e.get("facets") or {}
            hair = [str(x).strip() for x in (facets.get("hairColor") or []) if x]
            eyes = [str(x).strip() for x in (facets.get("eyeColor") or []) if x]
            gender = [str(x).strip() for x in (facets.get("gender") or []) if x]
            sc = int(e.get("source_count") or 0)
            copy_prompt = str(e.get("copy_prompt") or "").strip()
            copy_tags = str(e.get("copy_tags") or "").strip()
            thumb = str(e.get("demo_thumbnail") or "").strip()

            if kind == "style":
                n_style += 1
            else:
                n_char += 1
                series_counter[cp] += 1
                for h in hair:
                    hair_counter[h] += 1
                for ey in eyes:
                    eye_counter[ey] += 1
                for g in gender:
                    gender_counter[g] += 1

            entries.append(
                {
                    "id": str(e.get("id") or name),
                    "name": name,
                    "copyright": cp,
                    "kind": kind,
                    "hair": hair,
                    "eyes": eyes,
                    "gender": gender,
                    "sourceCount": sc,
                    "copyPrompt": copy_prompt,
                    "copyTags": copy_tags,
                    "thumb": thumb,
                    "_search": f"{name} {cp} {copy_tags}".lower(),
                }
            )

        # Rank well-known characters first by Danbooru source_count
        entries.sort(key=lambda x: (-x["sourceCount"], x["name"]))
        self.entries = entries
        self.total_characters = n_char
        self.total_styles = n_style
        self.top_series = [
            {"name": s, "count": c}
            for s, c in series_counter.most_common(60)
        ]
        self.hair_colors = [k for k, _ in hair_counter.most_common(20)]
        self.eye_colors = [k for k, _ in eye_counter.most_common(16)]
        self.genders = [k for k, _ in gender_counter.most_common(8)]
        self.loaded = True

    def summary(self) -> dict[str, Any]:
        self.load()
        return {
            "available": self.loaded,
            "totalCharacters": self.total_characters,
            "totalStyles": self.total_styles,
            "topSeries": self.top_series,
            "hairColors": self.hair_colors,
            "eyeColors": self.eye_colors,
            "genders": self.genders,
        }

    def browse(
        self,
        copyright_name: str = "",
        kind: str = "character",
        gender: str = "",
        hair: str = "",
        query: str = "",
        ids_filter: set[str] | None = None,
        page: int = 1,
        limit: int = 48,
    ) -> dict[str, Any]:
        self.load()
        q = query.strip().lower()
        cp = copyright_name.strip().lower()
        g = gender.strip().lower()
        h = hair.strip().lower()

        matched: list[dict[str, Any]] = []
        for e in self.entries:
            if ids_filter is not None and e["id"] not in ids_filter:
                continue
            if kind and kind != "all" and e["kind"] != kind:
                continue
            if cp and cp != "all" and e["copyright"].lower() != cp:
                continue
            if g and g != "all" and not any(x.lower() == g for x in e["gender"]):
                continue
            if h and h != "all" and not any(x.lower() == h for x in e["hair"]):
                continue
            if q and q not in e["_search"]:
                continue
            matched.append(e)

        total = len(matched)
        start = max(0, (page - 1) * limit)
        slice_items = [
            {k: v for k, v in item.items() if not k.startswith("_")}
            for item in matched[start : start + limit]
        ]
        return {
            "total": total,
            "page": page,
            "limit": limit,
            "items": slice_items,
        }
