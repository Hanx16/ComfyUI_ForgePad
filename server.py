"""ForgePad — Local aiohttp web frontend & WebSocket proxy for ComfyUI."""

from __future__ import annotations

import asyncio
import gzip
import hashlib
import io
import json
import os
import socket
import struct
import time
import urllib.parse
from pathlib import Path
from typing import Any

import aiohttp
from aiohttp import web
from PIL import Image, PngImagePlugin

try:
    import numpy as np
except Exception:
    np = None  # type: ignore

try:
    import yaml  # type: ignore
except Exception:
    yaml = None

from moss_catalog import MossCharacterCatalog
from tag_index import TagIndex
from workflow_builder import (
    build_character_repaint_graph,
    build_generation_graph,
    build_preprocess_graph,
)

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)


def load_config() -> dict[str, Any]:
    cfg: dict[str, Any] = {
        "comfy_url": "http://127.0.0.1:8188",
        "comfy_root": "",
        "port": 7865,
        "host": "0.0.0.0",
        "moss_styles_json": "",
        "tag_zh_yaml": "",
        "tag_danbooru_csv": "",
        "hf_mirror": "https://huggingface.co",
    }
    cfg_path = BASE_DIR / "config.json"
    if cfg_path.is_file():
        try:
            user_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(user_cfg, dict):
                cfg.update({k: v for k, v in user_cfg.items() if v not in (None, "")})
        except Exception:
            pass

    # Environment variable overrides
    if os.environ.get("COMFY_URL"):
        cfg["comfy_url"] = os.environ["COMFY_URL"]
    if os.environ.get("COMFY_ROOT"):
        cfg["comfy_root"] = os.environ["COMFY_ROOT"]
    if os.environ.get("FORGEPAD_PORT"):
        cfg["port"] = int(os.environ["FORGEPAD_PORT"])
    if os.environ.get("FORGEPAD_HOST"):
        cfg["host"] = os.environ["FORGEPAD_HOST"]
    if os.environ.get("HF_MIRROR"):
        cfg["hf_mirror"] = os.environ["HF_MIRROR"]
    return cfg


CFG = load_config()
COMFY_HTTP = str(CFG["comfy_url"]).rstrip("/")
COMFY_WS = COMFY_HTTP.replace("http://", "ws://").replace("https://", "wss://") + "/ws"
COMFY_ROOT = Path(CFG["comfy_root"]) if CFG.get("comfy_root") else None
MOSS_STYLES_JSON = Path(CFG["moss_styles_json"]) if CFG.get("moss_styles_json") else None

PRESETS_FILE = DATA_DIR / "presets.json"
FAVORITES_FILE = DATA_DIR / "favorites.json"
MOSS_FAVORITES_FILE = DATA_DIR / "moss_favorites.json"
HISTORY_FILE = DATA_DIR / "history.json"
MOSS_THUMB_CACHE = DATA_DIR / "moss_thumbs"
MOSS_THUMB_CACHE.mkdir(parents=True, exist_ok=True)
LOCAL_THUMB_CACHE = DATA_DIR / "local_thumbs"
LOCAL_THUMB_CACHE.mkdir(parents=True, exist_ok=True)
GRADED_DIR = DATA_DIR / "graded"
GRADED_DIR.mkdir(parents=True, exist_ok=True)
HF_DATASET_BASE = str(CFG.get("hf_mirror", "https://huggingface.co")).rstrip("/") + "/datasets/hide1/MOSS-Image-Character-Catalog/resolve/main"
HF_FALLBACK_BASES = []
for _b in (str(CFG.get("hf_mirror", "")).rstrip("/"), "https://hf-mirror.com", "https://huggingface.co"):
    if _b and _b not in HF_FALLBACK_BASES:
        HF_FALLBACK_BASES.append(_b)

PENDING_META: dict[str, dict[str, Any]] = {}
MOSS_SYNC_LOCK = asyncio.Lock()
TAG_SYNC_LOCK = asyncio.Lock()
MOSS_THUMB_SEM = asyncio.Semaphore(6)
MOSS_SYNC_STATE: dict[str, Any] = {"running": False, "lastError": "", "lastSyncedAt": 0, "source": ""}
TAG_INDEX = TagIndex(
    zh_yaml_path=str(CFG.get("tag_zh_yaml") or (DATA_DIR / "zh_CN.yaml")),
    danbooru_csv_path=str(CFG.get("tag_danbooru_csv") or (DATA_DIR / "danbooru_2025.csv")),
    supermarket_gz_path=str(DATA_DIR / "danbooru_supermarket.json.gz"),
)
MOSS_CATALOG = MossCharacterCatalog()


def load_json_file(path: Path, default: Any) -> Any:
    if not path.is_file():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return default


def save_json_file(path: Path, data: Any) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def prune_history(history: list[dict[str, Any]], max_unstarred: int = 500) -> list[dict[str, Any]]:
    """Keep all favorited (finished) artworks unconditionally plus up to max_unstarred rolling records."""
    kept: list[dict[str, Any]] = []
    unstarred = 0
    for item in history:
        if item.get("favorite"):
            kept.append(item)
        elif unstarred < max_unstarred:
            kept.append(item)
            unstarred += 1
    return kept


def strip_png_metadata_bytes(raw_bytes: bytes) -> bytes:
    """Losslessly re-save image bytes with all PNG text/workflow/EXIF metadata removed."""
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img.load()
        img.info.clear()
        out = io.BytesIO()
        fmt = (img.format or "PNG").upper()
        if fmt == "PNG":
            img.save(out, format="PNG", pnginfo=PngImagePlugin.PngInfo())
        elif fmt in ("JPEG", "JPG"):
            img.convert("RGB").save(out, format="JPEG", quality=95)
        else:
            img.save(out, format="PNG", pnginfo=PngImagePlugin.PngInfo())
        return out.getvalue()


def make_webp_thumb_bytes(raw_bytes: bytes, max_dim: int = 240) -> bytes:
    """Create a compact WebP thumbnail to drastically cut iPad bandwidth and RAM."""
    max_dim = max(96, min(512, int(max_dim)))
    with Image.open(io.BytesIO(raw_bytes)) as img:
        img.load()
        if img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")
        img.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
        out = io.BytesIO()
        img.save(out, format="WEBP", quality=82, method=4)
        return out.getvalue()


def normalize_color_grade_params(raw: dict[str, Any] | None) -> dict[str, float]:
    src = raw or {}

    def _clamp(key: str, lo: float, hi: float) -> float:
        try:
            v = float(src.get(key, 0))
        except (TypeError, ValueError):
            v = 0.0
        return round(max(lo, min(hi, v)), 1)

    return {
        "highlights": _clamp("highlights", -100.0, 100.0),
        "shadows": _clamp("shadows", -100.0, 100.0),
        "brightness": _clamp("brightness", -50.0, 50.0),
        "contrast": _clamp("contrast", -50.0, 50.0),
        "warmth": _clamp("warmth", -50.0, 50.0),
        "saturation": _clamp("saturation", -100.0, 100.0),
        "vibrance": _clamp("vibrance", -100.0, 100.0),
    }


def apply_color_grade_bytes(raw_bytes: bytes, params: dict[str, Any], strip_meta: bool = True) -> bytes:
    """Apply full-resolution non-destructive color grading matching the browser preview canvas."""
    p = normalize_color_grade_params(params)
    with Image.open(io.BytesIO(raw_bytes)) as img:
        has_alpha = img.mode in ("RGBA", "LA")
        rgba = img.convert("RGBA") if has_alpha else img.convert("RGB")
        if np is None:
            out = io.BytesIO()
            rgba.save(out, format="PNG")
            return out.getvalue()

        arr = np.asarray(rgba, dtype=np.float32) / 255.0
        rgb = arr[..., :3].copy()
        alpha = arr[..., 3:4] if has_alpha else None

        highlights = p["highlights"]
        shadows = p["shadows"]
        brightness = p["brightness"]
        contrast = p["contrast"]
        warmth = p["warmth"]
        saturation = p["saturation"]
        vibrance = p["vibrance"]

        # 1. Highlights & Shadows (luminance-masked smoothstep roll-off)
        if highlights != 0.0 or shadows != 0.0:
            lum = 0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2]
            if highlights != 0.0:
                ht = np.clip((lum - 0.45) / 0.55, 0.0, 1.0)
                hm = (ht * ht * (3.0 - 2.0 * ht))[..., None]
                if highlights < 0.0:
                    rgb = rgb * (1.0 + (highlights / 100.0) * 0.48 * hm)
                else:
                    rgb = rgb + (1.0 - rgb) * ((highlights / 100.0) * 0.42 * hm)
            if shadows != 0.0:
                st = np.clip((0.55 - lum) / 0.55, 0.0, 1.0)
                sm = (st * st * (3.0 - 2.0 * st))[..., None]
                if shadows > 0.0:
                    rgb = rgb + (1.0 - rgb) * ((shadows / 100.0) * 0.38 * sm)
                else:
                    rgb = rgb * (1.0 + (shadows / 100.0) * 0.45 * sm)

        # 2. Photographic exposure brightness
        if brightness != 0.0:
            mul = float(2.0 ** (brightness / 65.0))
            rgb = rgb * mul

        # 3. Contrast around 0.5 pivot
        if contrast != 0.0:
            cf = 1.0 + (contrast / 50.0) * 0.55
            rgb = (rgb - 0.5) * cf + 0.5

        # 4. Warmth (Kelvin warm/cool shift)
        if warmth != 0.0:
            w = (warmth / 100.0) * 0.24
            rgb[..., 0] *= 1.0 + w
            rgb[..., 1] *= 1.0 + w * 0.15
            rgb[..., 2] *= 1.0 - w

        # 5. Saturation & skin-safe Vibrance
        if saturation != 0.0 or vibrance != 0.0:
            lum = (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2])[..., None]
            if saturation != 0.0:
                sf = 1.0 + saturation / 100.0
                rgb = lum + (rgb - lum) * sf
            if vibrance != 0.0:
                rgb_c = np.clip(rgb, 0.0, 1.0)
                mx = np.max(rgb_c, axis=-1, keepdims=True)
                mn = np.min(rgb_c, axis=-1, keepdims=True)
                sat = mx - mn
                lum2 = (0.2126 * rgb[..., 0] + 0.7152 * rgb[..., 1] + 0.0722 * rgb[..., 2])[..., None]
                if vibrance > 0.0:
                    vf = 1.0 + (vibrance / 100.0) * (1.0 - sat) * 0.85
                else:
                    vf = 1.0 + (vibrance / 100.0) * (0.35 + 0.65 * sat)
                rgb = lum2 + (rgb - lum2) * vf

        rgb_u8 = np.clip(np.rint(rgb * 255.0), 0, 255).astype(np.uint8)
        if has_alpha and alpha is not None:
            a_u8 = np.clip(np.rint(alpha * 255.0), 0, 255).astype(np.uint8)
            out_arr = np.concatenate([rgb_u8, a_u8], axis=-1)
            out_img = Image.fromarray(out_arr, mode="RGBA")
        else:
            out_img = Image.fromarray(rgb_u8, mode="RGB")

        out = io.BytesIO()
        if strip_meta:
            out_img.save(out, format="PNG", pnginfo=PngImagePlugin.PngInfo(), optimize=False)
        else:
            out_img.save(out, format="PNG", optimize=False)
        return out.getvalue()


def strip_output_file_in_place(subfolder: str, filename: str) -> bool:
    """Strip PNG metadata directly on the saved file under ComfyUI/output if COMFY_ROOT is set."""
    if not COMFY_ROOT or not filename:
        return False
    out_root = (COMFY_ROOT / "output").resolve()
    target = (out_root / subfolder / filename).resolve()
    if not str(target).startswith(str(out_root)) or not target.is_file():
        return False
    try:
        cleaned = strip_png_metadata_bytes(target.read_bytes())
        tmp = target.with_suffix(target.suffix + ".clean.tmp")
        tmp.write_bytes(cleaned)
        tmp.replace(target)
        return True
    except Exception:
        return False


def classify_lora(filename: str) -> tuple[str, str, float, float, float]:
    low = filename.lower()
    if "krea2" in low:
        return "krea", "style", 0.7, 0.0, 1.5
    if "amateurslider" in low:
        return "moss", "slider", -1.0, -1.5, 1.5
    if "pure_text_slider" in low:
        return "moss", "slider", 0.5, 0.0, 1.0
    if "darknessmoss" in low:
        return "moss", "slider", 0.3, -0.5, 1.8
    if any(k in low for k in ("moss", "chen bin", "anireal", "sei_moss", "sky02", "lzzy")):
        if any(k in low for k in ("slider", "depth_control", "4step")):
            return "moss", "slider", 0.65, -1.0, 1.5
        return "moss", "style", 0.75, 0.0, 1.5
    if "anima" in low or "meion" in low:
        if any(k in low for k in ("improvement", "rl-v", "detail", "boost", "slider", "quality", "masterpiece")):
            return "anima", "slider", 0.60, 0.0, 1.2
        if any(k in low for k in ("character", "char_", "_char")):
            return "anima", "character", 0.80, 0.0, 1.2
        return "anima", "style", 0.70, 0.0, 1.2
    if any(k in low for k in ("detail", "slider", "boost", "angle", "cmpctrl")):
        return "other", "slider", 0.70, -1.5, 1.5
    return "other", "style", 0.75, -1.5, 1.5


def get_model_search_dirs(subdir: str) -> list[Path]:
    """Return ComfyUI's default models/<subdir> plus any extra_model_paths.yaml directories."""
    dirs: list[Path] = []
    seen: set[str] = set()

    def add_dir(p: Path) -> None:
        try:
            rp = p.resolve()
        except Exception:
            rp = p
        key = str(rp).lower()
        if key not in seen and rp.is_dir():
            seen.add(key)
            dirs.append(rp)

    if COMFY_ROOT:
        add_dir(COMFY_ROOT / "models" / subdir)
        extra_yaml = COMFY_ROOT / "extra_model_paths.yaml"
        if yaml is not None and extra_yaml.is_file():
            try:
                cfg_yaml = yaml.safe_load(extra_yaml.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(cfg_yaml, dict):
                    key_aliases = {
                        "diffusion_models": ("diffusion_models", "unet"),
                        "text_encoders": ("text_encoders", "clip"),
                    }.get(subdir, (subdir,))
                    for section in cfg_yaml.values():
                        if not isinstance(section, dict):
                            continue
                        base_raw = section.get("base_path")
                        base_path = Path(str(base_raw)) if base_raw else COMFY_ROOT
                        for k in key_aliases:
                            raw_val = section.get(k)
                            if not raw_val:
                                continue
                            entries = raw_val if isinstance(raw_val, list) else str(raw_val).splitlines()
                            for line in entries:
                                item = str(line).strip()
                                if not item or item.startswith("#"):
                                    continue
                                p = Path(item)
                                if not p.is_absolute():
                                    p = base_path / p
                                add_dir(p)
            except Exception:
                pass

    if subdir == "loras":
        extra_cfg = CFG.get("extra_lora_dirs")
        if isinstance(extra_cfg, str) and extra_cfg.strip():
            add_dir(Path(extra_cfg.strip()))
        elif isinstance(extra_cfg, list):
            for entry in extra_cfg:
                if str(entry).strip():
                    add_dir(Path(str(entry).strip()))

    return dirs


def find_lora_preview(rel: str, lora_roots: list[Path]) -> Path | None:
    if not rel or ".." in rel:
        return None
    suffixes = (".preview.png", ".preview.webp", ".preview.jpg", ".preview.jpeg", ".png", ".webp", ".jpg", ".jpeg")
    for root in lora_roots:
        try:
            base = (root / rel).resolve()
            if not base.is_relative_to(root):
                continue
        except Exception:
            continue
        for sfx in suffixes:
            cand = base.with_suffix(sfx)
            if cand.is_file():
                return cand
    return None


def find_lora_meta_file(rel: str, lora_roots: list[Path]) -> Path | None:
    if not rel or ".." in rel:
        return None
    for root in lora_roots:
        try:
            base = (root / rel).resolve()
            if not base.is_relative_to(root):
                continue
        except Exception:
            continue
        for sfx in (".json", ".civitai.info"):
            cand = base.with_suffix(sfx)
            if cand.is_file():
                return cand
    return None


def build_lora_item(rel: str, lora_roots: list[Path] | None = None) -> dict[str, Any]:
    stem = Path(rel).stem
    family, category, def_w, min_w, max_w = classify_lora(rel)
    roots = lora_roots or []
    preview_file = find_lora_preview(rel, roots)
    has_preview = preview_file is not None
    triggers: list[str] = []
    note = ""

    meta_file = find_lora_meta_file(rel, roots)
    if meta_file and meta_file.is_file():
        try:
            mj = json.loads(meta_file.read_text(encoding="utf-8", errors="ignore"))
            tw = mj.get("trainedWords") or mj.get("activation text") or []
            if isinstance(tw, str):
                triggers = [x.strip() for x in tw.split(",") if x.strip()][:6]
            elif isinstance(tw, list):
                triggers = [str(x).strip() for x in tw if str(x).strip()][:6]
            note = str(mj.get("description") or mj.get("notes") or "").strip()[:140]

            # Respect NeoForge/A1111 sidecar metadata for model family & preferred weight
            sd_ver = str(mj.get("sd version") or mj.get("baseModel") or "").strip().lower()
            if "anima" in sd_ver:
                family = "anima"
                min_w, max_w = (min(min_w, 0.0), max(max_w, 1.2))
            elif "moss" in sd_ver:
                family = "moss"
            elif "krea" in sd_ver:
                family = "krea"

            low_meta = f"{rel} {note}".lower()
            if any(k in low_meta for k in ("角色", "character", "char_", "_char")) and category != "slider":
                category = "character"

            pref_w = mj.get("preferred weight")
            if pref_w not in (None, "", 0, 0.0) and "amateurslider" not in rel.lower():
                try:
                    pw = float(pref_w)
                    if pw != 0.0:
                        min_w = min(min_w, pw)
                        max_w = max(max_w, pw)
                        def_w = pw
                except (TypeError, ValueError):
                    pass
        except Exception:
            pass

    low = rel.lower()
    if "amateurslider" in low:
        note = "负值增强（推荐 -1.0）：去灰雾、画面更通透"
    elif "pure_text_slider" in low:
        note = "构图与线稿稳定滑块（推荐 0.50）"
    elif "chen bin" in low:
        note = "MOSS 通用画风底（线稿细、脸型稳）"
    elif "sei_moss" in low:
        note = "厚涂油画笔触强度（漫画建议 0~0.2，厚涂 0.9）"
    elif "sky02" in low:
        note = "提亮高光与柔和氛围（可搭 Darkness 微调）"
    elif "darknessmoss" in low:
        note = "压暗明暗滑块（0.3 起压暗，夜景 0.8~1.5）"
    elif "anireal" in low:
        note = "写实质感融合（专配 MOSS 写实场景）"

    return {
        "file": rel,
        "title": stem,
        "family": family,
        "category": category,
        "defaultWeight": def_w,
        "min": min_w,
        "max": max_w,
        "hasPreview": has_preview,
        "previewUrl": f"/api/lora-preview?file={urllib.parse.quote(rel)}" if has_preview else "",
        "triggers": triggers,
        "note": note,
    }


def scan_local_files(subdir: str, exts: tuple[str, ...]) -> list[str]:
    dirs = get_model_search_dirs(subdir)
    if not dirs:
        return []
    norm_exts = tuple(e.lstrip("*").lower() for e in exts)
    out: set[str] = set()
    for d in dirs:
        for dirpath, _dirnames, filenames in os.walk(d, followlinks=True):
            for fn in filenames:
                if fn.lower().endswith(norm_exts):
                    rel = os.path.relpath(os.path.join(dirpath, fn), d)
                    out.add(rel)
    return sorted(out, key=str.lower)


def load_moss_styles() -> dict[str, Any]:
    if MOSS_STYLES_JSON and MOSS_STYLES_JSON.is_file():
        try:
            return json.loads(MOSS_STYLES_JSON.read_text(encoding="utf-8"))
        except Exception:
            pass
    # Generic fallback MOSS style presets when moss_styles.json is not configured
    return {
        "presets": {
            "anime": {"suffix": "cel shading anime key visual, clean lineart, upper body, 85mm lens", "negative": "", "steps": 22, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "loras": []},
            "impasto": {"suffix": "expressive oil painting impasto brushstrokes, rich warm lighting", "negative": "", "steps": 22, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "loras": []},
            "novel": {"suffix": "delicate watercolor light novel illustration, soft luminous highlights", "negative": "text, title, logo, letters, caption", "steps": 22, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "loras": []},
            "real": {"suffix": "photorealistic background with anime character, shallow depth of field", "negative": "", "steps": 22, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "loras": []},
            "manga_bw": {"suffix": "monochrome black and white Japanese manga page, pure black ink lineart on white paper, no color at all", "negative": "color, colored eyes, blush, pink, saturated colors, speech bubble", "steps": 22, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "loras": []},
            "manga_color": {"suffix": "soft pastel colors, light everyday Japanese manga illustration, clean ink lineart", "negative": "speech bubble, dialogue bubble, text", "steps": 22, "cfg": 2.5, "sampler_name": "er_sde", "scheduler": "simple", "loras": []},
        },
        "scene_library": {
            "classroom": "in a sunlit Japanese high school classroom by the window, warm afternoon sunbeams",
            "rooftop_golden": "on a school rooftop overlooking the city at golden hour, warm low sun, long shadows",
            "cafe": "sitting inside a cozy corner cafe, soft warm window light, wooden table",
            "flower_field": "in a vast sunlit flower field under clear blue sky, petals drifting in the breeze",
            "subway_platform": "on a quiet subway platform at night, photorealistic background, cold fluorescent light",
        },
    }


def get_lan_ips() -> list[str]:
    ips: list[str] = []
    try:
        hostname = socket.gethostname()
        for info in socket.getaddrinfo(hostname, None, socket.AF_INET):
            ip = info[4][0]
            if not ip.startswith(("127.", "169.254.", "198.18.")) and ip not in ips:
                ips.append(ip)
    except Exception:
        pass
    return ips


async def fetch_comfy_json(session: aiohttp.ClientSession, path: str, timeout: float = 5.0) -> Any:
    async with session.get(f"{COMFY_HTTP}{path}", timeout=aiohttp.ClientTimeout(total=timeout)) as resp:
        resp.raise_for_status()
        return await resp.json()


async def discover_from_comfy_api(session: aiohttp.ClientSession, node_name: str, field_name: str) -> list[str]:
    try:
        data = await fetch_comfy_json(session, f"/object_info/{node_name}", timeout=4.0)
        vals = data.get(node_name, {}).get("input", {}).get("required", {}).get(field_name, [[]])[0]
        return [str(v) for v in vals] if isinstance(vals, list) else []
    except Exception:
        return []


# -------------------- Route Handlers --------------------


async def handle_index(request: web.Request) -> web.StreamResponse:
    raw = (STATIC_DIR / "index.html").read_bytes()
    headers = {
        "Cache-Control": "no-store, no-cache, must-revalidate, max-age=0",
        "Pragma": "no-cache",
    }
    if "gzip" in request.headers.get("Accept-Encoding", "").lower():
        headers["Content-Encoding"] = "gzip"
        return web.Response(body=gzip.compress(raw, compresslevel=6), content_type="text/html", charset="utf-8", headers=headers)
    return web.Response(body=raw, content_type="text/html", charset="utf-8", headers=headers)


async def handle_static_file(request: web.Request) -> web.StreamResponse:
    rel = request.match_info.get("name", "").lstrip("/")
    if not rel or ".." in rel:
        raise web.HTTPBadRequest()
    static_root = STATIC_DIR.resolve()
    target = (static_root / rel).resolve()
    if not target.is_relative_to(static_root) or not target.is_file():
        raise web.HTTPNotFound()
    raw = target.read_bytes()
    ext = target.suffix.lower()
    ctype = {
        ".js": "application/javascript",
        ".css": "text/css",
        ".html": "text/html",
        ".json": "application/json",
        ".svg": "image/svg+xml",
    }.get(ext, "application/octet-stream")
    headers = {"Cache-Control": "no-store, no-cache, must-revalidate, max-age=0"}
    charset = "utf-8" if ext in (".js", ".css", ".html", ".json", ".svg") else None
    if charset and "gzip" in request.headers.get("Accept-Encoding", "").lower():
        headers["Content-Encoding"] = "gzip"
        return web.Response(body=gzip.compress(raw, compresslevel=6), content_type=ctype, charset=charset, headers=headers)
    return web.Response(body=raw, content_type=ctype, charset=charset, headers=headers)


async def handle_bootstrap(request: web.Request) -> web.Response:
    session: aiohttp.ClientSession = request.app["http"]
    comfy_online = False
    system_stats: dict[str, Any] = {}
    samplers = ["er_sde", "euler", "euler_ancestral", "dpmpp_2m", "dpmpp_2m_sde", "res_multistep", "uni_pc"]
    schedulers = ["simple", "normal", "sgm_uniform", "karras", "beta", "ddim_uniform"]

    anima_models = [m for m in scan_local_files("diffusion_models", ("*.safetensors",)) if "anima" in m.lower()]
    upscalers = scan_local_files("upscale_models", ("*.pth", "*.safetensors", "*.onnx"))
    model_patches = scan_local_files("model_patches", ("*.safetensors",))
    lora_files = scan_local_files("loras", ("*.safetensors",))

    try:
        system_stats = await fetch_comfy_json(session, "/system_stats", timeout=3.0)
        comfy_online = True
        ks_info = await fetch_comfy_json(session, "/object_info/KSampler", timeout=3.0)
        req_in = ks_info.get("KSampler", {}).get("input", {}).get("required", {})
        if "sampler_name" in req_in:
            samplers = req_in["sampler_name"][0]
        if "scheduler" in req_in:
            schedulers = req_in["scheduler"][0]

        # Always merge live ComfyUI object_info with local/extra_model_paths scan
        api_unets = await discover_from_comfy_api(session, "UNETLoader", "unet_name")
        if api_unets:
            api_anima = [m for m in api_unets if "anima" in m.lower()]
            anima_models = sorted(set(anima_models) | set(api_anima), key=str.lower) or api_unets[:10]
        api_loras = await discover_from_comfy_api(session, "LoraLoaderModelOnly", "lora_name")
        if api_loras:
            lora_files = sorted(set(lora_files) | set(api_loras), key=str.lower)
        api_upscalers = await discover_from_comfy_api(session, "UpscaleModelLoader", "model_name")
        if api_upscalers:
            upscalers = sorted(set(upscalers) | set(api_upscalers), key=str.lower)
        api_patches = await discover_from_comfy_api(session, "ModelPatchLoader", "name")
        if api_patches:
            model_patches = sorted(set(model_patches) | set(api_patches), key=str.lower)
    except Exception:
        pass

    lora_roots = get_model_search_dirs("loras")
    loras = [build_lora_item(f, lora_roots) for f in lora_files]

    moss_lib = load_moss_styles()
    presets = load_json_file(PRESETS_FILE, [])
    favorites = load_json_file(FAVORITES_FILE, ["white_thighhighs", "beret", "golden_hour", "backlighting"])
    moss_favorites = load_json_file(MOSS_FAVORITES_FILE, [])
    history = load_json_file(HISTORY_FILE, [])

    return web.json_response(
        {
            "comfyOnline": comfy_online,
            "comfyUrl": COMFY_HTTP,
            "previewWarning": False,
            "systemStats": system_stats,
            "lanIps": get_lan_ips(),
            "animaModels": anima_models,
            "upscalers": upscalers,
            "modelPatches": model_patches,
            "loras": loras,
            "mossLibrary": moss_lib,
            "samplers": samplers,
            "schedulers": schedulers,
            "presets": presets,
            "favorites": favorites,
            "mossFavorites": moss_favorites,
            "history": prune_history(history, max_unstarred=250),
            "tagStats": TAG_INDEX.stats(),
            "mossCatalogStats": {
                "loaded": MOSS_CATALOG.loaded,
                "totalCharacters": MOSS_CATALOG.total_characters,
                "totalStyles": MOSS_CATALOG.total_styles,
            },
        },
        headers={"Cache-Control": "no-store, max-age=0"},
    )


async def handle_lora_preview(request: web.Request) -> web.StreamResponse:
    rel = request.query.get("file", "")
    if not rel or ".." in rel:
        raise web.HTTPBadRequest()
    target = find_lora_preview(rel, get_model_search_dirs("loras"))
    if not target:
        raise web.HTTPNotFound()

    thumb_dim = request.query.get("thumb", "")
    if thumb_dim.isdigit():
        dim = max(96, min(480, int(thumb_dim)))
        key = hashlib.sha1(f"lora:{rel}:{target.stat().st_mtime_ns}:{dim}".encode()).hexdigest()
        cached = LOCAL_THUMB_CACHE / f"{key}.webp"
        if not cached.is_file():
            raw = await asyncio.to_thread(target.read_bytes)
            wb = await asyncio.to_thread(make_webp_thumb_bytes, raw, dim)
            await asyncio.to_thread(cached.write_bytes, wb)
        return web.FileResponse(cached, headers={"Cache-Control": "public, max-age=604800"})

    return web.FileResponse(target, headers={"Cache-Control": "public, max-age=86400"})


async def handle_tags_categories(request: web.Request) -> web.Response:
    TAG_INDEX.load()
    stats = TAG_INDEX.stats()
    if request.query.get("lite") == "1":
        return web.json_response(
            {
                "categories": TAG_INDEX.tree(),
                "totalDanbooru": TAG_INDEX.total_danbooru,
                "stats": stats,
            }
        )
    return web.json_response(
        {
            "categories": TAG_INDEX.categories,
            "totalDanbooru": TAG_INDEX.total_danbooru,
            "stats": stats,
        }
    )


async def handle_tags_sync(request: web.Request) -> web.Response:
    if TAG_SYNC_LOCK.locked():
        return web.json_response({"error": "全量词库正在同步中，请稍候..."}, status=409)
    async with TAG_SYNC_LOCK:
        try:
            import importlib.util

            script_path = BASE_DIR / "scripts" / "sync_danbooru_tags.py"
            spec = importlib.util.spec_from_file_location("sync_danbooru_tags", str(script_path))
            if spec is None or spec.loader is None:
                raise RuntimeError("sync_danbooru_tags.py not found")
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            summary = await asyncio.to_thread(mod.sync_danbooru_supermarket)
            await asyncio.to_thread(TAG_INDEX.reload)
            return web.json_response(
                {
                    "ok": True,
                    "summary": summary,
                    "categories": TAG_INDEX.tree(),
                    "stats": TAG_INDEX.stats(),
                }
            )
        except Exception as exc:
            return web.json_response({"error": f"全量词库同步失败：{exc}"}, status=502)


async def handle_tags_items(request: web.Request) -> web.Response:
    cat_id = request.query.get("cat", "c0")
    sub_id = request.query.get("subcat", "all")
    offset = max(0, int(request.query.get("offset", "0")))
    limit = min(120, max(20, int(request.query.get("limit", "60"))))
    if cat_id == "favorites":
        favs = load_json_file(FAVORITES_FILE, [])
        items = TAG_INDEX.lookup_favorites(favs)
        return web.json_response(
            {
                "catId": "favorites",
                "catName": "★ 我的收藏",
                "subId": "all",
                "subName": "收藏夹",
                "total": len(items),
                "offset": 0,
                "hasMore": False,
                "items": items,
            }
        )
    return web.json_response(TAG_INDEX.get_items(cat_id, sub_id, offset=offset, limit=limit))


async def handle_tags_search(request: web.Request) -> web.Response:
    q = request.query.get("q", "")
    limit = min(150, max(10, int(request.query.get("limit", "80"))))
    hits = TAG_INDEX.search(q, limit=limit)
    return web.json_response({"query": q, "results": hits})


async def handle_save_favorites(request: web.Request) -> web.Response:
    body = await request.json()
    favs = [str(x).strip() for x in (body.get("favorites") or []) if str(x).strip()]
    save_json_file(FAVORITES_FILE, favs)
    return web.json_response({"ok": True, "favorites": favs})


async def handle_moss_catalog_summary(request: web.Request) -> web.Response:
    return web.json_response(MOSS_CATALOG.summary())


async def handle_moss_catalog_browse(request: web.Request) -> web.Response:
    q = request.query.get("q", "")
    cp = request.query.get("copyright", "")
    kind = request.query.get("kind", "character")
    gender = request.query.get("gender", "")
    hair = request.query.get("hair", "")
    fav_only = request.query.get("favoritesOnly") == "1"
    page = max(1, int(request.query.get("page", "1")))
    limit = min(96, max(12, int(request.query.get("limit", "48"))))
    ids_filter = set(load_json_file(MOSS_FAVORITES_FILE, [])) if fav_only else None
    res = MOSS_CATALOG.browse(
        copyright_name=cp,
        kind=kind,
        gender=gender,
        hair=hair,
        query=q,
        ids_filter=ids_filter,
        page=page,
        limit=limit,
    )
    return web.json_response(res)


async def handle_moss_catalog_favorites(request: web.Request) -> web.Response:
    body = await request.json()
    favs = [str(x).strip() for x in (body.get("favorites") or []) if str(x).strip()]
    save_json_file(MOSS_FAVORITES_FILE, favs)
    return web.json_response({"ok": True, "favorites": favs})


async def handle_moss_catalog_sync_status(request: web.Request) -> web.Response:
    return web.json_response({**MOSS_SYNC_STATE, "available": MOSS_CATALOG.loaded})


async def handle_moss_catalog_sync(request: web.Request) -> web.Response:
    """Download latest MOSS Character Catalog gzip from HF / mirror and reload index in memory."""
    if MOSS_SYNC_LOCK.locked():
        return web.json_response({"ok": False, "running": True, "error": "角色库正在同步中，请稍候"}, status=409)

    async with MOSS_SYNC_LOCK:
        MOSS_SYNC_STATE["running"] = True
        MOSS_SYNC_STATE["lastError"] = ""
        rel = "spaces/hide1/MOSS-Image-Character-Catalog/resolve/main/catalog.json.gz"
        candidates = []
        for base in (
            str(CFG.get("hf_mirror", "")).rstrip("/"),
            "https://huggingface.co",
            "https://hf-mirror.com",
        ):
            if base and base not in candidates:
                candidates.append(base)

        dst = MOSS_CATALOG.gz_path
        dst.parent.mkdir(parents=True, exist_ok=True)
        tmp = dst.with_suffix(".gz.tmp")
        session: aiohttp.ClientSession = request.app["http"]
        errors: list[str] = []

        try:
            for base in candidates:
                url = f"{base}/{rel}"
                try:
                    async with session.get(
                        url,
                        timeout=aiohttp.ClientTimeout(total=120.0),
                        headers={"User-Agent": "Mozilla/5.0"},
                    ) as resp:
                        if resp.status != 200:
                            errors.append(f"{base}: HTTP {resp.status}")
                            continue
                        with open(tmp, "wb") as f:
                            async for chunk in resp.content.iter_chunked(262144):
                                f.write(chunk)
                    if tmp.stat().st_size < 100_000:
                        errors.append(f"{base}: downloaded file too small")
                        tmp.unlink(missing_ok=True)
                        continue
                    tmp.replace(dst)
                    await asyncio.to_thread(MOSS_CATALOG.reload)
                    MOSS_SYNC_STATE["lastSyncedAt"] = int(time.time())
                    MOSS_SYNC_STATE["source"] = base
                    return web.json_response(
                        {
                            "ok": True,
                            "source": base,
                            "sizeMb": round(dst.stat().st_size / (1024 * 1024), 2),
                            "summary": MOSS_CATALOG.summary(),
                        }
                    )
                except Exception as exc:
                    errors.append(f"{base}: {exc}")
                    tmp.unlink(missing_ok=True)

            err_msg = "; ".join(errors) or "无法连接到任何镜像源"
            MOSS_SYNC_STATE["lastError"] = err_msg
            return web.json_response({"ok": False, "error": err_msg}, status=502)
        finally:
            MOSS_SYNC_STATE["running"] = False


async def handle_moss_catalog_thumb(request: web.Request) -> web.StreamResponse:
    rel = request.query.get("path", "").lstrip("/")
    if not rel or ".." in rel or not rel.startswith(("thumbnails/", "images/")):
        raise web.HTTPBadRequest()
    # Shard cache by subdirectory (e.g. thumbnails/89/xxx.webp -> moss_thumbs/89/xxx.webp)
    parts = Path(rel).parts
    if len(parts) >= 3:
        cached = MOSS_THUMB_CACHE / parts[-2] / parts[-1]
    else:
        cached = MOSS_THUMB_CACHE / rel.replace("/", "_")
    if cached.is_file():
        return web.FileResponse(cached, headers={"Cache-Control": "public, max-age=604800"})

    session: aiohttp.ClientSession = request.app["http"]
    try:
        async with MOSS_THUMB_SEM:
            if cached.is_file():
                return web.FileResponse(cached, headers={"Cache-Control": "public, max-age=604800"})
            for base in HF_FALLBACK_BASES:
                url = f"{base}/datasets/hide1/MOSS-Image-Character-Catalog/resolve/main/{rel}"
                try:
                    async with session.get(
                        url,
                        timeout=aiohttp.ClientTimeout(total=12.0),
                        headers={"User-Agent": "Mozilla/5.0"},
                    ) as resp:
                        if resp.status != 200:
                            continue
                        data = await resp.read()
                        cached.parent.mkdir(parents=True, exist_ok=True)
                        await asyncio.to_thread(cached.write_bytes, data)
                        return web.Response(
                            body=data,
                            content_type="image/webp",
                            headers={"Cache-Control": "public, max-age=604800"},
                        )
                except (asyncio.CancelledError, ConnectionResetError):
                    return web.Response(status=499)
                except Exception:
                    continue
            raise web.HTTPNotFound()
    except web.HTTPException:
        raise
    except (asyncio.CancelledError, ConnectionResetError):
        return web.Response(status=499)
    except Exception:
        raise web.HTTPNotFound()


async def handle_get_presets(request: web.Request) -> web.Response:
    return web.json_response({"presets": load_json_file(PRESETS_FILE, [])})


async def handle_save_preset(request: web.Request) -> web.Response:
    body = await request.json()
    presets = load_json_file(PRESETS_FILE, [])
    pid = str(body.get("id") or f"p_{int(time.time() * 1000)}")
    entry = {
        "id": pid,
        "name": str(body.get("name", "未命名预设")).strip() or "未命名预设",
        "type": str(body.get("type", "full")),
        "workflow": str(body.get("workflow", "anima")),
        "summary": str(body.get("summary", "")),
        "data": body.get("data") or {},
        "updatedAt": int(time.time()),
    }
    presets = [p for p in presets if p.get("id") != pid]
    presets.insert(0, entry)
    save_json_file(PRESETS_FILE, presets)
    return web.json_response({"ok": True, "preset": entry, "presets": presets})


async def handle_delete_preset(request: web.Request) -> web.Response:
    pid = request.match_info["preset_id"]
    presets = [p for p in load_json_file(PRESETS_FILE, []) if p.get("id") != pid]
    save_json_file(PRESETS_FILE, presets)
    return web.json_response({"ok": True, "presets": presets})


async def handle_upload_image(request: web.Request) -> web.Response:
    reader = await request.multipart()
    field = await reader.next()
    if field is None:
        raise web.HTTPBadRequest(text="Missing multipart file field")
    filename = field.filename or f"ipad_{int(time.time())}.png"
    data = await field.read(decode=False)

    form = aiohttp.FormData()
    form.add_field("image", data, filename=filename, content_type=field.headers.get("Content-Type", "image/png"))
    form.add_field("overwrite", "true")

    session: aiohttp.ClientSession = request.app["http"]
    async with session.post(f"{COMFY_HTTP}/upload/image", data=form) as resp:
        text = await resp.text()
        if resp.status >= 400:
            return web.json_response({"error": text}, status=resp.status)
        return web.json_response(json.loads(text))


async def handle_preprocess(request: web.Request) -> web.Response:
    body = await request.json()
    image_name = str(body.get("imageName", "")).strip()
    preprocessor = str(body.get("preprocessor", "dwpose")).strip()
    if not image_name:
        return web.json_response({"error": "请先上传参考图"}, status=400)
    try:
        graph = build_preprocess_graph(image_name, preprocessor)
    except ValueError as e:
        return web.json_response({"error": str(e)}, status=400)

    session: aiohttp.ClientSession = request.app["http"]
    async with session.post(
        f"{COMFY_HTTP}/prompt",
        json={"prompt": graph, "client_id": "forgepad-prep"},
    ) as resp:
        if resp.status >= 400:
            return web.json_response({"error": await resp.text()}, status=resp.status)
        res = await resp.json()
    pid = res["prompt_id"]

    t0 = time.time()
    while time.time() - t0 < 90:
        await asyncio.sleep(0.8)
        hist = await fetch_comfy_json(session, f"/history/{pid}", timeout=10.0)
        if pid in hist:
            st = hist[pid].get("status", {})
            if st.get("status_str") == "error":
                return web.json_response({"error": "预处理器执行失败", "detail": st}, status=500)
            for out_val in hist[pid].get("outputs", {}).values():
                for im in out_val.get("images", []):
                    qs = urllib.parse.urlencode(
                        {"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "temp")}
                    )
                    return web.json_response({"ok": True, "previewUrl": f"/api/image?{qs}"})
    return web.json_response({"error": "预处理超时"}, status=504)


async def handle_generate(request: web.Request) -> web.Response:
    body = await request.json()
    client_id = str(body.get("clientId") or "forgepad-web")
    built = build_generation_graph(body)
    graph = built["graph"]
    meta = built["meta"]

    session: aiohttp.ClientSession = request.app["http"]
    async with session.post(
        f"{COMFY_HTTP}/prompt",
        json={
            "prompt": graph,
            "client_id": client_id,
            "extra_data": {"preview_method": "latent2rgb"},
        },
    ) as resp:
        text = await resp.text()
        if resp.status >= 400:
            return web.json_response({"error": "ComfyUI 拒绝了工作流", "detail": text[:800]}, status=resp.status)
        res = json.loads(text)

    pid = res["prompt_id"]
    meta["promptId"] = pid
    meta["startedAt"] = time.time()
    meta["stripMetadata"] = bool(body.get("stripMetadata", True))
    meta["promptMode"] = str(body.get("promptMode", "structured"))
    if isinstance(body.get("fields"), dict):
        meta["fields"] = body.get("fields")
    PENDING_META[pid] = meta
    return web.json_response({"ok": True, "promptId": pid, "meta": meta})


async def handle_repaint_character(request: web.Request) -> web.Response:
    body = await request.json()
    client_id = str(body.get("clientId") or "forgepad-web")
    src_filename = str(body.get("sourceFilename", "")).strip()
    src_subfolder = str(body.get("sourceSubfolder", "")).strip()
    if not src_filename:
        return web.json_response({"error": "缺少源图文件名"}, status=400)

    # Fetch source output image via ComfyUI /view and upload to /upload/image over HTTP
    # so localized repaint works cleanly even without local filesystem access to ComfyUI.
    session: aiohttp.ClientSession = request.app["http"]
    qs = urllib.parse.urlencode({"filename": src_filename, "subfolder": src_subfolder, "type": "output"})
    async with session.get(f"{COMFY_HTTP}/view?{qs}") as view_resp:
        if view_resp.status >= 400:
            return web.json_response({"error": f"无法从 ComfyUI 读取源图: {src_filename}"}, status=404)
        img_bytes = await view_resp.read()

    in_name = f"fp_repaint_{int(time.time())}_{Path(src_filename).name}"
    form = aiohttp.FormData()
    form.add_field("image", img_bytes, filename=in_name, content_type="image/png")
    form.add_field("overwrite", "true")
    async with session.post(f"{COMFY_HTTP}/upload/image", data=form) as up_resp:
        if up_resp.status >= 400:
            return web.json_response({"error": "源图上传至 ComfyUI input 失败"}, status=up_resp.status)
        up_data = await up_resp.json()
    uploaded_name = up_data.get("name", in_name)

    built = build_character_repaint_graph(body, uploaded_name)
    async with session.post(
        f"{COMFY_HTTP}/prompt",
        json={
            "prompt": built["graph"],
            "client_id": client_id,
            "extra_data": {"preview_method": "latent2rgb"},
        },
    ) as resp:
        text = await resp.text()
        if resp.status >= 400:
            return web.json_response({"error": "ComfyUI 拒绝了局部重绘工作流", "detail": text[:800]}, status=resp.status)
        res = json.loads(text)

    pid = res["prompt_id"]
    meta = built["meta"]
    meta["promptId"] = pid
    meta["startedAt"] = time.time()
    meta["stripMetadata"] = bool(body.get("stripMetadata", True))
    PENDING_META[pid] = meta
    return web.json_response({"ok": True, "promptId": pid, "meta": meta})


async def handle_interrupt(request: web.Request) -> web.Response:
    session: aiohttp.ClientSession = request.app["http"]
    async with session.post(f"{COMFY_HTTP}/interrupt") as resp:
        return web.json_response({"ok": resp.status < 400})


async def handle_history_item(request: web.Request) -> web.Response:
    pid = request.match_info["prompt_id"]
    session: aiohttp.ClientSession = request.app["http"]
    hist = await fetch_comfy_json(session, f"/history/{pid}", timeout=10.0)
    if pid not in hist:
        return web.json_response({"ready": False})

    entry_raw = hist[pid]
    st = entry_raw.get("status", {})
    if st.get("status_str") == "error":
        errs = [m for m in st.get("messages", []) if m[0] == "execution_error"]
        return web.json_response({"ready": True, "error": errs})

    images = []
    for out_val in entry_raw.get("outputs", {}).values():
        for im in out_val.get("images", []):
            qs = urllib.parse.urlencode(
                {"filename": im["filename"], "subfolder": im.get("subfolder", ""), "type": im.get("type", "output")}
            )
            images.append(
                {
                    "filename": im["filename"],
                    "subfolder": im.get("subfolder", ""),
                    "type": im.get("type", "output"),
                    "url": f"/api/image?{qs}",
                }
            )

    meta = PENDING_META.pop(pid, None)
    if meta and images:
        strip_flag = bool(meta.get("stripMetadata", False))
        if strip_flag:
            for im in images:
                if im.get("type", "output") == "output":
                    await asyncio.to_thread(
                        strip_output_file_in_place,
                        im.get("subfolder", ""),
                        im["filename"],
                    )
                    im["url"] = im["url"] + "&strip=1"
        elapsed = round(time.time() - float(meta.get("startedAt", time.time())), 1)
        record = {
            **meta,
            "id": pid,
            "elapsed": f"{elapsed}s",
            "image": images[0],
            "metadataStripped": strip_flag,
            "createdAt": int(time.time()),
        }
        history = load_json_file(HISTORY_FILE, [])
        history = [h for h in history if h.get("id") != pid]
        history.insert(0, record)
        save_json_file(HISTORY_FILE, prune_history(history, max_unstarred=500))
        return web.json_response({"ready": True, "record": record})

    return web.json_response({"ready": True, "images": images})


async def handle_history_favorite(request: web.Request) -> web.Response:
    record_id = request.match_info["record_id"]
    try:
        body = await request.json()
    except Exception:
        body = {}
    history = load_json_file(HISTORY_FILE, [])
    target = next((h for h in history if str(h.get("id")) == record_id), None)
    if not target:
        return web.json_response({"error": "未找到对应的历史记录"}, status=404)
    if "favorite" in body:
        new_val = bool(body["favorite"])
    else:
        new_val = not bool(target.get("favorite"))
    target["favorite"] = new_val
    if new_val:
        target["favoritedAt"] = int(time.time())
    else:
        target.pop("favoritedAt", None)
    save_json_file(HISTORY_FILE, prune_history(history, max_unstarred=500))
    return web.json_response({"ok": True, "id": record_id, "favorite": new_val})


async def _load_source_image_bytes(
    session: aiohttp.ClientSession,
    filename: str,
    subfolder: str,
    img_type: str,
) -> bytes | None:
    if not filename or ".." in filename or ".." in subfolder:
        return None
    if img_type == "graded":
        target = (GRADED_DIR / Path(filename).name).resolve()
        if target.is_relative_to(GRADED_DIR.resolve()) and target.is_file():
            return await asyncio.to_thread(target.read_bytes)
        return None
    if COMFY_ROOT and img_type in ("output", "input", "temp"):
        root = (COMFY_ROOT / img_type).resolve()
        target = (root / subfolder / filename).resolve()
        if target.is_relative_to(root) and target.is_file():
            return await asyncio.to_thread(target.read_bytes)
    try:
        qs = urllib.parse.urlencode({"filename": filename, "subfolder": subfolder, "type": img_type})
        async with session.get(f"{COMFY_HTTP}/view?{qs}", timeout=aiohttp.ClientTimeout(total=15)) as resp:
            if resp.status == 200:
                return await resp.read()
    except Exception:
        pass
    return None


async def handle_color_grade(request: web.Request) -> web.StreamResponse:
    body = await request.json()
    filename = str(body.get("filename") or "").strip()
    subfolder = str(body.get("subfolder") or "").strip()
    img_type = str(body.get("type") or "output").strip()
    source_hist_id = str(body.get("sourceHistoryId") or "").strip()
    strip_flag = bool(body.get("stripMetadata", True))
    save_to_history = bool(body.get("saveToHistory", False))
    params = normalize_color_grade_params(body.get("params"))

    if not filename or ".." in filename or ".." in subfolder:
        return web.json_response({"error": "无效的源图路径"}, status=400)

    session: aiohttp.ClientSession = request.app["http"]
    raw_bytes = await _load_source_image_bytes(session, filename, subfolder, img_type)
    if not raw_bytes:
        return web.json_response({"error": f"无法读取源图：{filename}"}, status=404)

    graded_bytes = await asyncio.to_thread(apply_color_grade_bytes, raw_bytes, params, strip_flag)
    stem = Path(filename).stem
    ts_tag = time.strftime("%H%M%S")

    if not save_to_history:
        dl_name = f"{stem}_graded.png"
        return web.Response(
            body=graded_bytes,
            content_type="image/png",
            headers={
                "Content-Disposition": f'attachment; filename="{dl_name}"',
                "Cache-Control": "no-store",
            },
        )

    new_filename = f"{stem}_grade_{ts_tag}.png"
    out_subfolder = subfolder or "ForgePad"
    out_type = "output"

    if COMFY_ROOT:
        out_root = (COMFY_ROOT / "output").resolve()
        dest_dir = (out_root / out_subfolder).resolve()
        if not dest_dir.is_relative_to(out_root):
            return web.json_response({"error": "非法输出目录"}, status=400)
        dest_dir.mkdir(parents=True, exist_ok=True)
        dest_path = dest_dir / new_filename
    else:
        out_type = "graded"
        out_subfolder = ""
        dest_path = GRADED_DIR / new_filename

    await asyncio.to_thread(dest_path.write_bytes, graded_bytes)

    qs = urllib.parse.urlencode({"filename": new_filename, "subfolder": out_subfolder, "type": out_type})
    img_url = f"/api/image?{qs}" + ("&strip=1" if strip_flag else "")

    history = load_json_file(HISTORY_FILE, [])
    base_rec = next(
        (
            h
            for h in history
            if (source_hist_id and h.get("id") == source_hist_id)
            or (h.get("image", {}).get("filename") == filename)
        ),
        None,
    )
    now_ts = int(time.time())
    rec_id = f"grade-{now_ts}-{hashlib.sha1(new_filename.encode()).hexdigest()[:6]}"
    new_record: dict[str, Any] = {
        **(base_rec or {}),
        "id": rec_id,
        "elapsed": "调色",
        "image": {
            "filename": new_filename,
            "subfolder": out_subfolder,
            "type": out_type,
            "url": img_url,
        },
        "metadataStripped": strip_flag,
        "colorGrade": params,
        "gradedFrom": filename,
        "favorite": False,
        "createdAt": now_ts,
    }
    history.insert(0, new_record)
    save_json_file(HISTORY_FILE, prune_history(history, max_unstarred=500))
    return web.json_response({"ok": True, "record": new_record})


async def handle_image_proxy(request: web.Request) -> web.StreamResponse:
    params = {
        k: v
        for k, v in request.query.items()
        if k not in ("download", "strip", "thumb")
    }
    qs = urllib.parse.urlencode(params)
    thumb_dim = request.query.get("thumb", "")
    if thumb_dim.isdigit():
        dim = max(96, min(480, int(thumb_dim)))
        key = hashlib.sha1(f"img:{qs}:{dim}".encode()).hexdigest()
        cached = LOCAL_THUMB_CACHE / f"{key}.webp"
        if cached.is_file():
            return web.FileResponse(cached, headers={"Cache-Control": "public, max-age=604800"})

    data = await _load_source_image_bytes(
        request.app["http"],
        params.get("filename", ""),
        params.get("subfolder", ""),
        params.get("type", "output"),
    )
    if data is None:
        raise web.HTTPNotFound()
    ctype = "image/png"
    if thumb_dim.isdigit():
        dim = max(96, min(480, int(thumb_dim)))
        key = hashlib.sha1(f"img:{qs}:{dim}".encode()).hexdigest()
        cached = LOCAL_THUMB_CACHE / f"{key}.webp"
        wb = await asyncio.to_thread(make_webp_thumb_bytes, data, dim)
        await asyncio.to_thread(cached.write_bytes, wb)
        return web.Response(body=wb, content_type="image/webp", headers={"Cache-Control": "public, max-age=604800"})
    if request.query.get("strip") == "1":
        data = await asyncio.to_thread(strip_png_metadata_bytes, data)
        ctype = "image/png"
    headers = {"Cache-Control": "public, max-age=86400"}
    if request.query.get("download") == "1":
        fname = request.query.get("filename", "forgepad.png")
        headers["Content-Disposition"] = f'attachment; filename="{fname}"'
    return web.Response(body=data, content_type=ctype, headers=headers)


async def handle_ws_proxy(request: web.Request) -> web.WebSocketResponse:
    client_id = request.match_info["client_id"]
    peer = request.remote or "unknown"
    ws_browser = web.WebSocketResponse(heartbeat=25)
    await ws_browser.prepare(request)

    session: aiohttp.ClientSession = request.app["http"]
    try:
        async with session.ws_connect(f"{COMFY_WS}?clientId={urllib.parse.quote(client_id)}", heartbeat=25) as ws_comfy:
            print(f"[ForgePad][WS] {peer} connected -> ComfyUI ({client_id})")
            await ws_browser.send_json({"type": "forgepad_comfy_online"})

            async def comfy_to_browser() -> None:
                async for msg in ws_comfy:
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        await ws_browser.send_str(msg.data)
                    elif msg.type == aiohttp.WSMsgType.BINARY:
                        raw = msg.data
                        if len(raw) > 8:
                            ev_type, img_fmt = struct.unpack(">II", raw[:8])
                            if ev_type == 1:
                                await ws_browser.send_bytes(bytes([img_fmt]) + raw[8:])
                    elif msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                        break

            async def browser_to_comfy() -> None:
                async for msg in ws_browser:
                    if msg.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.ERROR):
                        break

            t1 = asyncio.create_task(comfy_to_browser())
            t2 = asyncio.create_task(browser_to_comfy())
            _, pending = await asyncio.wait([t1, t2], return_when=asyncio.FIRST_COMPLETED)
            for p in pending:
                p.cancel()
    except Exception as exc:
        if not ws_browser.closed:
            await ws_browser.send_json({"type": "forgepad_error", "message": str(exc)})
    finally:
        if not ws_browser.closed:
            await ws_browser.close()
    return ws_browser


async def _watch_parent_pid(parent_pid: int) -> None:
    """Exit cleanly if the parent launcher process (e.g. ComfyUI) terminates."""
    import ctypes

    def is_alive(pid: int) -> bool:
        if os.name == "nt":
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            handle = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
            if not handle:
                return False
            try:
                code = ctypes.c_ulong()
                ok = ctypes.windll.kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
                return bool(ok and code.value == STILL_ACTIVE)
            finally:
                ctypes.windll.kernel32.CloseHandle(handle)
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False

    while True:
        await asyncio.sleep(2.0)
        if not is_alive(parent_pid):
            os._exit(0)


def _quiet_win_loop_exception(loop: asyncio.AbstractEventLoop, context: dict[str, Any]) -> None:
    exc = context.get("exception")
    if isinstance(exc, (ConnectionResetError, BrokenPipeError)):
        return
    loop.default_exception_handler(context)


async def on_startup(app: web.Application) -> None:
    loop = asyncio.get_running_loop()
    loop.set_exception_handler(_quiet_win_loop_exception)
    connector = aiohttp.TCPConnector(limit=24, keepalive_timeout=30)
    app["http"] = aiohttp.ClientSession(connector=connector, trust_env=False)
    asyncio.create_task(asyncio.to_thread(TAG_INDEX.load))
    asyncio.create_task(asyncio.to_thread(MOSS_CATALOG.load))
    parent_pid_str = os.environ.get("FORGEPAD_PARENT_PID", "").strip()
    if parent_pid_str.isdigit():
        asyncio.create_task(_watch_parent_pid(int(parent_pid_str)))


async def on_cleanup(app: web.Application) -> None:
    await app["http"].close()


def create_app() -> web.Application:
    app = web.Application(client_max_size=30 * 1024 * 1024)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    app.router.add_get("/", handle_index)
    app.router.add_get("/static/{name:.+}", handle_static_file)

    app.router.add_get("/api/bootstrap", handle_bootstrap)
    app.router.add_get("/api/lora-preview", handle_lora_preview)
    app.router.add_get("/api/tags/categories", handle_tags_categories)
    app.router.add_post("/api/tags/sync", handle_tags_sync)
    app.router.add_get("/api/tags/items", handle_tags_items)
    app.router.add_get("/api/tags/search", handle_tags_search)
    app.router.add_post("/api/tags/favorites", handle_save_favorites)
    app.router.add_get("/api/moss-catalog/summary", handle_moss_catalog_summary)
    app.router.add_get("/api/moss-catalog/browse", handle_moss_catalog_browse)
    app.router.add_post("/api/moss-catalog/favorites", handle_moss_catalog_favorites)
    app.router.add_get("/api/moss-catalog/sync-status", handle_moss_catalog_sync_status)
    app.router.add_post("/api/moss-catalog/sync", handle_moss_catalog_sync)
    app.router.add_get("/api/moss-catalog/thumb", handle_moss_catalog_thumb)
    app.router.add_get("/api/presets", handle_get_presets)
    app.router.add_post("/api/presets", handle_save_preset)
    app.router.add_delete("/api/presets/{preset_id}", handle_delete_preset)
    app.router.add_post("/api/upload-image", handle_upload_image)
    app.router.add_post("/api/preprocess", handle_preprocess)
    app.router.add_post("/api/generate", handle_generate)
    app.router.add_post("/api/repaint-character", handle_repaint_character)
    app.router.add_post("/api/color-grade", handle_color_grade)
    app.router.add_post("/api/interrupt", handle_interrupt)
    app.router.add_get("/api/history/{prompt_id}", handle_history_item)
    app.router.add_post("/api/history/{record_id}/favorite", handle_history_favorite)
    app.router.add_get("/api/image", handle_image_proxy)
    app.router.add_get("/ws/{client_id}", handle_ws_proxy)

    return app


if __name__ == "__main__":
    if os.name == "nt":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    host = str(CFG.get("host", "0.0.0.0"))
    port = int(CFG.get("port", 7865))
    ips = get_lan_ips()
    print(f"ForgePad running at http://127.0.0.1:{port}")
    for ip in ips:
        print(f"  iPad / LAN URL : http://{ip}:{port}")
    print(f"  ComfyUI backend: {COMFY_HTTP}")
    web.run_app(create_app(), host=host, port=port, print=None)
