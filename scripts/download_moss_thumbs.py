"""Optional offline pre-downloader for MOSS Character Catalog WebP thumbnails (~7-12 KB each).

Usage:
  python scripts/download_moss_thumbs.py --top 3000
  python scripts/download_moss_thumbs.py --series "genshin impact" "blue archive" "touhou"
  python scripts/download_moss_thumbs.py --all --workers 12
"""

from __future__ import annotations

import argparse
import concurrent.futures
import gzip
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG_GZ = ROOT / "data" / "moss_character_catalog.json.gz"
THUMB_CACHE = ROOT / "data" / "moss_thumbs"


def load_mirror() -> str:
    cfg_path = ROOT / "config.json"
    if cfg_path.is_file():
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if cfg.get("hf_mirror"):
                return str(cfg["hf_mirror"]).rstrip("/")
        except Exception:
            pass
    return os.environ.get("HF_MIRROR", "https://hf-mirror.com").rstrip("/")


def target_path(rel: str) -> Path:
    parts = Path(rel).parts
    if len(parts) >= 3:
        return THUMB_CACHE / parts[-2] / parts[-1]
    return THUMB_CACHE / rel.replace("/", "_")


def download_one(rel: str, base_url: str) -> str:
    dst = target_path(rel)
    if dst.is_file() and dst.stat().st_size > 200:
        return "skip"
    url = f"{base_url}/datasets/hide1/MOSS-Image-Character-Catalog/resolve/main/{rel}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with urllib.request.urlopen(req, timeout=15) as resp:
            data = resp.read()
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(".tmp")
        tmp.write_bytes(data)
        tmp.replace(dst)
        return "ok"
    except Exception:
        return "fail"


def main() -> int:
    ap = argparse.ArgumentParser(description="Pre-download MOSS Character Catalog WebP thumbnails")
    ap.add_argument("--top", type=int, default=0, help="Download top N most popular characters")
    ap.add_argument("--series", nargs="*", default=[], help="Filter by copyright series names")
    ap.add_argument("--all", action="store_true", help="Download all ~34k thumbnails (~340 MB)")
    ap.add_argument("--workers", type=int, default=10, help="Parallel download workers (default 10)")
    args = ap.parse_args()

    if not CATALOG_GZ.is_file():
        print(f"[ERROR] Catalog not found: {CATALOG_GZ}. Run download_moss_catalog.py or sync in web UI first.")
        return 1

    with gzip.open(CATALOG_GZ, "rt", encoding="utf-8", errors="ignore") as f:
        raw = json.load(f)
    entries = [e for e in (raw.get("entries") or []) if not e.get("deleted") and not e.get("hidden") and e.get("demo_thumbnail")]
    entries.sort(key=lambda e: -(int(e.get("source_count") or 0)))

    if args.series:
        wanted = {s.strip().lower() for s in args.series}
        entries = [e for e in entries if str(e.get("copyright") or "").strip().lower() in wanted]
    elif args.top > 0:
        entries = entries[: args.top]
    elif not args.all:
        entries = entries[:2000]
        print("[INFO] No filter specified; defaulting to --top 2000 most popular characters.")

    rels = [str(e["demo_thumbnail"]).lstrip("/") for e in entries]
    base_url = load_mirror()
    print(f"Downloading {len(rels)} WebP thumbnails from {base_url} using {args.workers} workers...")

    ok = skip = fail = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(24, args.workers))) as ex:
        for i, status in enumerate(ex.map(lambda r: download_one(r, base_url), rels), 1):
            if status == "ok":
                ok += 1
            elif status == "skip":
                skip += 1
            else:
                fail += 1
            if i % 200 == 0 or i == len(rels):
                print(f"  Progress: {i}/{len(rels)} (ok={ok}, cached={skip}, fail={fail})")

    print(f"Done. ok={ok}, already_cached={skip}, fail={fail}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
