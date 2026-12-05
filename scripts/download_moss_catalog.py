"""Download hide1/MOSS-Image-Character-Catalog into data/moss_character_catalog.json.gz."""

from __future__ import annotations

import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DST = ROOT / "data" / "moss_character_catalog.json.gz"
REL = "spaces/hide1/MOSS-Image-Character-Catalog/resolve/main/catalog.json.gz"

MIRRORS = [
    os.environ.get("HF_MIRROR", "").rstrip("/"),
    "https://huggingface.co",
    "https://hf-mirror.com",
]


def main() -> int:
    DST.parent.mkdir(parents=True, exist_ok=True)
    for base in [m for m in MIRRORS if m]:
        url = f"{base}/{REL}"
        print(f"Downloading {url} ...")
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=60) as resp, open(DST, "wb") as f:
                f.write(resp.read())
            size_mb = DST.stat().st_size / (1024 * 1024)
            print(f"[OK] Saved {DST} ({size_mb:.2f} MB)")
            return 0
        except Exception as exc:
            print(f"[WARN] Failed from {base}: {exc}")
    print("[ERROR] Unable to download MOSS Character Catalog from any mirror.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
