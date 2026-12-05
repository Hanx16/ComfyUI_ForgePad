"""Dynamic ComfyUI API workflow compiler for Anima and MOSS Image.

Strict invariants:
- batch_size is always locked to 1.
- MOSS uses LoraLoaderModelOnly, EmptyFlux2LatentImage, Qwen3.5-9B (type=moss_image),
  Flux2 VAE, and SkipLayerGuidanceDiTSimple (single_layers=22).
- Anima uses Qwen3-0.6B (type=stable_diffusion), Qwen-Image VAE, EmptyLatentImage,
  LoraLoaderModelOnly, and native ModelPatchLoader + AnimaLLLiteApply.
- Anima regional ConditioningSetMask strictly locks set_cond_area="default" because
  Anima uses 5D latents where "mask bounds" fails inside ComfyUI's 4D cropper.
"""

from __future__ import annotations

import random
from typing import Any

ANIMA_ANTISPLIT_NEG = (
    "split screen, vertical split, white border, divider line, "
    "comic panel, 2koma, collage, multiple views"
)

PREPROCESSOR_CLASS_MAP = {
    "dwpose": "DWPreprocessor",
    "anime_lineart": "AnimeLineArtPreprocessor",
    "lineart": "LineArtPreprocessor",
    "depth_anything_v2": "DepthAnythingV2Preprocessor",
}

CN_PATCH_FILE_MAP = {
    "pose": "anima-lllite-pose-1.safetensors",
    "lineart": "anima-lllite-lineart-1.safetensors",
    "depth": "anima-lllite-depth-1.safetensors",
}


def align16(val: int, lo: int = 512, hi: int = 2048) -> int:
    v = max(lo, min(hi, int(val)))
    return max(lo, (v // 16) * 16)


def resolve_seed(seed_raw: Any) -> int:
    try:
        s = int(seed_raw)
    except (TypeError, ValueError):
        s = -1
    if s < 0:
        return random.randint(1, 2_147_483_647)
    return s


def grid_pos_to_phrase(x_norm: float, y_norm: float, scale: str = "medium", workflow: str = "moss") -> str:
    """Convert normalized 5x5 grid coordinates (0..1) into natural spatial prose."""
    if x_norm < 0.28:
        h_pos = "on the far left"
    elif x_norm < 0.44:
        h_pos = "on the left"
    elif x_norm <= 0.56:
        h_pos = "in the center"
    elif x_norm <= 0.72:
        h_pos = "on the right"
    else:
        h_pos = "on the far right"

    if y_norm < 0.32:
        v_pos = "in the upper background"
    elif y_norm > 0.68:
        v_pos = "in the lower foreground"
    else:
        v_pos = ""

    scale_map = {
        "close": "in the close foreground",
        "medium": "",
        "far": "further back in the distance, small figure in frame",
    }
    s_phrase = scale_map.get(scale, "")

    parts = [p for p in [h_pos, v_pos, s_phrase] if p]
    return ", ".join(parts)


def compile_prompt_text(payload: dict[str, Any]) -> tuple[str, str, bool]:
    """Compile structured prompt + composition characters into (positive, negative, is_multi_spatial)."""
    workflow = payload.get("workflow", "anima")
    prompt_mode = payload.get("promptMode", "structured")
    neg = str(payload.get("negative", "") or "").strip()

    comp = payload.get("composition") or {}
    comp_enabled = bool(comp.get("enabled", False))
    comp_chars = [c for c in (comp.get("characters") or []) if str(c.get("prompt", "")).strip()]

    if prompt_mode == "raw":
        pos = str(payload.get("rawPrompt", "") or "").strip()
        return pos, neg, False

    fields = payload.get("fields") or {}

    if not comp_enabled or not comp_chars:
        if workflow == "anima":
            order = ["quality", "character", "scene", "style"]
        else:
            order = ["subject", "action", "scene", "style"]
        parts = [str(fields.get(k, "")).strip() for k in order]
        pos = ", ".join(p for p in parts if p)
        return pos, neg, False

    # Composition mode enabled (supports both single-character off-center wallpaper & multi-character)
    n_chars = len(comp_chars)
    # Sort characters left-to-right for natural linguistic flow
    sorted_chars = sorted(comp_chars, key=lambda c: float(c.get("x", 0.5)))

    if workflow == "moss":
        scene = str(fields.get("scene", "")).strip()
        style = str(fields.get("style", "")).strip()
        action = str(fields.get("action", "")).strip()
        comp_preset = str(comp.get("preset", "") or "")

        sentences: list[str] = []
        if n_chars == 1:
            c = sorted_chars[0]
            pos_phrase = grid_pos_to_phrase(
                float(c.get("x", 0.5)),
                float(c.get("y", 0.5)),
                str(c.get("scale", "medium")),
                "moss",
            )
            c_txt = str(c.get("prompt", "")).strip().rstrip(".")
            lead = f"{c_txt}, positioned {pos_phrase}"
            if comp_preset in ("left_third", "right_third"):
                opp = "right" if float(c.get("x", 0.5)) < 0.5 else "left"
                lead += f", rule of thirds composition with expansive scenic negative space on the {opp} side"
            elif comp_preset == "wide_scenic":
                lead += ", wide landscape vista with vast open sky and scenic environment"
            if action:
                lead += f", {action.rstrip('.')}"
            sentences.append(lead + ".")
        else:
            count_word = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six"}.get(n_chars, str(n_chars))
            header = f"{count_word} characters together in a single unified scene"
            if scene:
                header += f", {scene.rstrip('.')}"
            if action:
                header += f", {action.rstrip('.')}"
            sentences.append(header + ".")
            for c in sorted_chars:
                pos_phrase = grid_pos_to_phrase(
                    float(c.get("x", 0.5)),
                    float(c.get("y", 0.5)),
                    str(c.get("scale", "medium")),
                    "moss",
                )
                c_txt = str(c.get("prompt", "")).strip().rstrip(".")
                sentences.append(f"{pos_phrase.capitalize()}, {c_txt}.")

        if n_chars == 1 and scene:
            sentences.append(scene.rstrip(".") + ".")
        if style:
            sentences.append(style.rstrip(".") + ".")

        return " ".join(sentences), neg, n_chars >= 2

    # Anima composition compilation (1 or 2 characters)
    quality = str(fields.get("quality", "")).strip()
    scene = str(fields.get("scene", "")).strip()
    style = str(fields.get("style", "")).strip()
    comp_preset = str(comp.get("preset", "") or "")

    if n_chars == 1:
        c = sorted_chars[0]
        pos_phrase = grid_pos_to_phrase(
            float(c.get("x", 0.5)),
            float(c.get("y", 0.5)),
            str(c.get("scale", "medium")),
            "anima",
        )
        extra_comp = ""
        if comp_preset in ("left_third", "right_third"):
            opp = "right" if float(c.get("x", 0.5)) < 0.5 else "left"
            extra_comp = f"rule of thirds, character positioned {pos_phrase}, wide scenic negative space on the {opp}"
        elif comp_preset == "wide_scenic":
            extra_comp = f"wide shot, character {pos_phrase}, vast scenery, atmospheric perspective"
        else:
            extra_comp = f"character positioned {pos_phrase}"

        parts = [quality, str(c.get("prompt", "")).strip(), extra_comp, scene, style]
        return ", ".join(p for p in parts if p), neg, False

    # Anima 2-character spatial prose
    c_parts = []
    for idx, c in enumerate(sorted_chars[:2]):
        pos_phrase = grid_pos_to_phrase(
            float(c.get("x", 0.5)),
            float(c.get("y", 0.5)),
            str(c.get("scale", "medium")),
            "anima",
        )
        c_txt = str(c.get("prompt", "")).strip().rstrip(".")
        c_parts.append(f"The character {pos_phrase}: {c_txt}")

    head_parts = [p for p in [quality, "2girls" if "2girls" not in quality and "2boys" not in quality and "1girl, 1boy" not in quality else "", "standing together in a single unified scene", scene] if p]
    pos = ", ".join(head_parts) + ". " + ". ".join(c_parts) + (f". {style}" if style else "")

    # Auto-inject anti-split negative tokens for Anima spatial multi-character
    if "split screen" not in neg.lower():
        neg = f"{neg}, {ANIMA_ANTISPLIT_NEG}" if neg else ANIMA_ANTISPLIT_NEG

    return pos, neg, True


def _add_rect_mask_nodes(
    g: dict[str, Any],
    next_id: list[int],
    width: int,
    height: int,
    x: int,
    y: int,
    mw: int,
    mh: int,
    feather: int = 80,
) -> str:
    def nid() -> str:
        val = str(next_id[0])
        next_id[0] += 1
        return val

    bg_id = nid()
    fg_id = nid()
    comp_id = nid()
    fth_id = nid()

    x = max(0, min(width - 16, int(x)))
    y = max(0, min(height - 16, int(y)))
    mw = max(16, min(width - x, int(mw)))
    mh = max(16, min(height - y, int(mh)))

    g[bg_id] = {"class_type": "SolidMask", "inputs": {"value": 0.0, "width": width, "height": height}}
    g[fg_id] = {"class_type": "SolidMask", "inputs": {"value": 1.0, "width": mw, "height": mh}}
    g[comp_id] = {
        "class_type": "MaskComposite",
        "inputs": {"destination": [bg_id, 0], "source": [fg_id, 0], "x": x, "y": y, "operation": "add"},
    }
    g[fth_id] = {
        "class_type": "FeatherMask",
        "inputs": {
            "mask": [comp_id, 0],
            "left": feather if x > 0 else 0,
            "top": feather if y > 0 else 0,
            "right": feather if (x + mw) < width else 0,
            "bottom": feather if (y + mh) < height else 0,
        },
    }
    return fth_id


def _append_hires_nodes(
    g: dict[str, Any],
    next_id: list[int],
    model_ref: list[Any],
    vae_ref: list[Any],
    pos_ref: list[Any],
    neg_ref: list[Any],
    latent_ref: list[Any],
    width: int,
    height: int,
    seed: int,
    cfg: float,
    sampler: str,
    scheduler: str,
    hires: dict[str, Any],
) -> tuple[list[Any], int, int]:
    def nid() -> str:
        val = str(next_id[0])
        next_id[0] += 1
        return val

    scale = float(hires.get("scale", 1.5))
    out_w = align16(round(width * scale), 512, 2560)
    out_h = align16(round(height * scale), 512, 2560)
    upscaler = str(hires.get("upscaler", "RealESRGAN_x4plus.pth"))
    denoise = max(0.10, min(0.80, float(hires.get("denoise", 0.38))))
    h_steps = max(4, min(40, int(hires.get("steps", 12))))
    tiled_vae = bool(hires.get("tiledVae", True))

    if upscaler.startswith("latent_"):
        method = "bislerp" if upscaler == "latent_bislerp" else "nearest-exact"
        up_id = nid()
        g[up_id] = {
            "class_type": "LatentUpscaleBy",
            "inputs": {"samples": latent_ref, "upscale_method": method, "scale_by": scale},
        }
        up_latent_ref = [up_id, 0]
    else:
        # Pixel upscaler path: VAEDecode -> UpscaleModel -> ImageScale(out_w, out_h) -> VAEEncode
        dec_id = nid()
        if tiled_vae:
            g[dec_id] = {
                "class_type": "VAEDecodeTiled",
                "inputs": {
                    "samples": latent_ref,
                    "vae": vae_ref,
                    "tile_size": 512,
                    "overlap": 64,
                    "temporal_size": 64,
                    "temporal_overlap": 8,
                },
            }
        else:
            g[dec_id] = {"class_type": "VAEDecode", "inputs": {"samples": latent_ref, "vae": vae_ref}}

        um_id = nid()
        g[um_id] = {"class_type": "UpscaleModelLoader", "inputs": {"model_name": upscaler}}

        iu_id = nid()
        g[iu_id] = {
            "class_type": "ImageUpscaleWithModel",
            "inputs": {"upscale_model": [um_id, 0], "image": [dec_id, 0]},
        }

        sc_id = nid()
        g[sc_id] = {
            "class_type": "ImageScale",
            "inputs": {
                "image": [iu_id, 0],
                "upscale_method": "lanczos",
                "width": out_w,
                "height": out_h,
                "crop": "disabled",
            },
        }

        enc_id = nid()
        if tiled_vae:
            g[enc_id] = {
                "class_type": "VAEEncodeTiled",
                "inputs": {
                    "pixels": [sc_id, 0],
                    "vae": vae_ref,
                    "tile_size": 512,
                    "overlap": 64,
                    "temporal_size": 64,
                    "temporal_overlap": 8,
                },
            }
        else:
            g[enc_id] = {"class_type": "VAEEncode", "inputs": {"pixels": [sc_id, 0], "vae": vae_ref}}
        up_latent_ref = [enc_id, 0]

    ks2_id = nid()
    g[ks2_id] = {
        "class_type": "KSampler",
        "inputs": {
            "model": model_ref,
            "seed": seed,
            "steps": h_steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "positive": pos_ref,
            "negative": neg_ref,
            "latent_image": up_latent_ref,
            "denoise": denoise,
        },
    }
    return [ks2_id, 0], out_w, out_h


def build_generation_graph(payload: dict[str, Any]) -> dict[str, Any]:
    """Build complete ComfyUI API graph and return {'graph', 'meta'}."""
    workflow = payload.get("workflow", "anima")
    width = align16(int(payload.get("width", 896)), 512, 1536)
    height = align16(int(payload.get("height", 1152)), 512, 1536)
    steps = max(2, min(60, int(payload.get("steps", 26 if workflow == "anima" else 22))))
    cfg = max(1.0, min(15.0, float(payload.get("cfg", 4.0 if workflow == "anima" else 2.5))))
    sampler = str(payload.get("sampler", "er_sde"))
    scheduler = str(payload.get("scheduler", "simple"))
    seed = resolve_seed(payload.get("seed", -1))

    pos_text, neg_text, _ = compile_prompt_text(payload)
    loras = [l for l in (payload.get("loras") or []) if l.get("enabled", True) and float(l.get("weight", 0)) != 0]

    g: dict[str, Any] = {}
    next_id = [100]

    def nid() -> str:
        val = str(next_id[0])
        next_id[0] += 1
        return val

    # 1. Load base UNET / CLIP / VAE
    if workflow == "moss":
        unet_name = "moss_image_base_int8_convrot.safetensors"
        g["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet_name, "weight_dtype": "default"}}
        g["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3.5_9b_w4a8_gptq.safetensors", "type": "moss_image", "device": "default"}}
        g["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae_small.safetensors"}}
        g["6"] = {"class_type": "EmptyFlux2LatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
        if payload.get("mossTurbo"):
            loras = list(loras) + [{"file": "moss_image_sft_4step_v2.safetensors", "weight": 1.0, "enabled": True}]
    else:
        unet_name = str(payload.get("animaCheckpoint", "anima-base-v1.0.safetensors"))
        g["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet_name, "weight_dtype": "default"}}
        g["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_06b_base.safetensors", "type": "stable_diffusion", "device": "default"}}
        g["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}
        g["6"] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}

    model_ref: list[Any] = ["1", 0]
    clip_ref: list[Any] = ["2", 0]
    vae_ref: list[Any] = ["3", 0]

    # 2. Chain LoRAs via LoraLoaderModelOnly
    for l in loras:
        lfile = str(l.get("file", "")).strip()
        if not lfile:
            continue
        lid = nid()
        g[lid] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": model_ref, "lora_name": lfile, "strength_model": float(l.get("weight", 1.0))},
        }
        model_ref = [lid, 0]

    # 3. MOSS SLG 22
    if workflow == "moss" and not payload.get("mossTurbo"):
        slg_id = nid()
        g[slg_id] = {
            "class_type": "SkipLayerGuidanceDiTSimple",
            "inputs": {
                "model": model_ref,
                "double_layers": "",
                "single_layers": "22",
                "start_percent": 0.0,
                "end_percent": 0.5,
            },
        }
        model_ref = [slg_id, 0]

    # 4. Anima ControlNet (LLLite) units
    cn_summary: list[str] = []
    cn = payload.get("controlnet") or {}
    if workflow == "anima" and cn.get("enabled"):
        for unit in cn.get("units") or []:
            if not unit.get("enabled", True):
                continue
            img_name = str(unit.get("imageName", "")).strip()
            if not img_name:
                continue
            ctype = str(unit.get("type", "pose"))
            patch_file = CN_PATCH_FILE_MAP.get(ctype, "anima-lllite-pose-1.safetensors")
            prep = str(unit.get("preprocessor", "none"))
            strength = float(unit.get("strength", 0.85))
            start_p = max(0.0, min(1.0, float(unit.get("startPercent", 0.0))))
            end_p = max(start_p, min(1.0, float(unit.get("endPercent", 0.85))))

            img_id = nid()
            g[img_id] = {"class_type": "LoadImage", "inputs": {"image": img_name}}
            ctrl_img_ref = [img_id, 0]

            if prep in PREPROCESSOR_CLASS_MAP:
                p_id = nid()
                g[p_id] = {"class_type": PREPROCESSOR_CLASS_MAP[prep], "inputs": {"image": ctrl_img_ref}}
                ctrl_img_ref = [p_id, 0]

            mp_id = nid()
            g[mp_id] = {"class_type": "ModelPatchLoader", "inputs": {"name": patch_file}}

            app_id = nid()
            g[app_id] = {
                "class_type": "AnimaLLLiteApply",
                "inputs": {
                    "model": model_ref,
                    "model_patch": [mp_id, 0],
                    "image": ctrl_img_ref,
                    "strength": strength,
                    "start_percent": start_p,
                    "end_percent": end_p,
                },
            }
            model_ref = [app_id, 0]
            cn_summary.append(f"{ctype.upper()}({strength:.2f})")

    # 5. Conditioning (standard / spatial prose vs Anima Regional Route)
    comp = payload.get("composition") or {}
    comp_chars = [c for c in (comp.get("characters") or []) if str(c.get("prompt", "")).strip()]
    use_anima_regional = (
        workflow == "anima"
        and bool(comp.get("enabled", False))
        and comp.get("route") == "regional"
        and len(comp_chars) >= 1
    )

    neg_id = nid()
    g[neg_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": neg_text, "clip": clip_ref}}
    neg_ref = [neg_id, 0]

    if use_anima_regional:
        fields = payload.get("fields") or {}
        quality = str(fields.get("quality", "")).strip()
        scene = str(fields.get("scene", "")).strip()
        style = str(fields.get("style", "")).strip()
        global_txt = ", ".join(p for p in [quality, scene, style] if p) or pos_text

        g_enc = nid()
        g[g_enc] = {"class_type": "CLIPTextEncode", "inputs": {"text": global_txt, "clip": clip_ref}}
        full_mask = nid()
        g[full_mask] = {"class_type": "SolidMask", "inputs": {"value": 1.0, "width": width, "height": height}}
        g_cond = nid()
        g[g_cond] = {
            "class_type": "ConditioningSetMask",
            "inputs": {
                "conditioning": [g_enc, 0],
                "mask": [full_mask, 0],
                "strength": 0.60,
                "set_cond_area": "default",  # Mandatory for Anima 5D latent
            },
        }
        combined_ref = [g_cond, 0]

        end_ratio = max(0.35, min(0.95, float(comp.get("regionalEnd", 0.65))))
        for c in comp_chars[:2]:
            cx = float(c.get("x", 0.5))
            cy = float(c.get("y", 0.5))
            bw = float(c.get("w", 0.52))
            bh = float(c.get("h", 1.0))
            rx = int((cx - bw / 2.0) * width)
            ry = int((cy - bh / 2.0) * height)
            rw = int(bw * width)
            rh = int(bh * height)
            rmask = _add_rect_mask_nodes(g, next_id, width, height, rx, ry, rw, rh, feather=80)

            c_txt = ", ".join(p for p in [quality, str(c.get("prompt", "")).strip(), scene, style] if p)
            c_enc = nid()
            g[c_enc] = {"class_type": "CLIPTextEncode", "inputs": {"text": c_txt, "clip": clip_ref}}
            c_set = nid()
            g[c_set] = {
                "class_type": "ConditioningSetMask",
                "inputs": {
                    "conditioning": [c_enc, 0],
                    "mask": [rmask, 0],
                    "strength": float(c.get("strength", 1.0)),
                    "set_cond_area": "default",  # Mandatory for Anima 5D latent
                },
            }
            c_tr = nid()
            g[c_tr] = {
                "class_type": "ConditioningSetTimestepRange",
                "inputs": {"conditioning": [c_set, 0], "start": 0.0, "end": end_ratio},
            }
            comb = nid()
            g[comb] = {"class_type": "ConditioningCombine", "inputs": {"conditioning_1": combined_ref, "conditioning_2": [c_tr, 0]}}
            combined_ref = [comb, 0]
        pos_ref = combined_ref
    else:
        pos_id = nid()
        g[pos_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": pos_text, "clip": clip_ref}}
        pos_ref = [pos_id, 0]

    # 6. Primary KSampler
    ks1_id = nid()
    g[ks1_id] = {
        "class_type": "KSampler",
        "inputs": {
            "model": model_ref,
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "positive": pos_ref,
            "negative": neg_ref,
            "latent_image": ["6", 0],
            "denoise": 1.0,
        },
    }
    final_latent_ref = [ks1_id, 0]
    out_w, out_h = width, height

    # 7. Optional Hires. fix (2nd pass)
    hires = payload.get("hires") or {}
    hires_enabled = bool(hires.get("enabled", False))
    if hires_enabled:
        final_latent_ref, out_w, out_h = _append_hires_nodes(
            g=g,
            next_id=next_id,
            model_ref=model_ref,
            vae_ref=vae_ref,
            pos_ref=pos_ref,
            neg_ref=neg_ref,
            latent_ref=final_latent_ref,
            width=width,
            height=height,
            seed=seed,
            cfg=cfg,
            sampler=sampler,
            scheduler=scheduler,
            hires=hires,
        )

    # 8. Decode & Save
    dec_id = nid()
    if hires_enabled and bool(hires.get("tiledVae", True)):
        g[dec_id] = {
            "class_type": "VAEDecodeTiled",
            "inputs": {
                "samples": final_latent_ref,
                "vae": vae_ref,
                "tile_size": 512,
                "overlap": 64,
                "temporal_size": 64,
                "temporal_overlap": 8,
            },
        }
    else:
        g[dec_id] = {"class_type": "VAEDecode", "inputs": {"samples": final_latent_ref, "vae": vae_ref}}

    save_id = nid()
    prefix = f"ForgePad/{workflow}"
    g[save_id] = {"class_type": "SaveImage", "inputs": {"images": [dec_id, 0], "filename_prefix": prefix}}

    return {
        "graph": g,
        "meta": {
            "workflow": workflow,
            "model": unet_name,
            "prompt": pos_text,
            "negative": neg_text,
            "width": width,
            "height": height,
            "outW": out_w,
            "outH": out_h,
            "steps": steps,
            "cfg": cfg,
            "sampler": sampler,
            "scheduler": scheduler,
            "seed": seed,
            "hiresEnabled": hires_enabled,
            "hiresScale": float(hires.get("scale", 1.5)) if hires_enabled else 1.0,
            "controlnet": cn_summary,
            "compositionRoute": "regional" if use_anima_regional else ("spatial" if comp.get("enabled") else "single"),
            "loras": loras,
        },
    }


def build_character_repaint_graph(payload: dict[str, Any], input_image_name: str) -> dict[str, Any]:
    """Repaint a single character box on an existing generated image.

    - Anima uses anima-lllite-inpainting-v2.safetensors (exact preservation outside mask,
      supports mounting an independent character LoRA).
    - MOSS uses VAEEncode + SetLatentNoiseMask with configurable denoise.
    """
    workflow = payload.get("workflow", "anima")
    width = align16(int(payload.get("width", 1152)), 512, 2560)
    height = align16(int(payload.get("height", 896)), 512, 2560)
    steps = max(4, min(60, int(payload.get("steps", 26 if workflow == "anima" else 22))))
    cfg = max(1.0, min(15.0, float(payload.get("cfg", 4.0 if workflow == "anima" else 2.5))))
    sampler = str(payload.get("sampler", "er_sde"))
    scheduler = str(payload.get("scheduler", "simple"))
    seed = resolve_seed(payload.get("seed", -1))
    denoise = max(0.25, min(1.0, float(payload.get("denoise", 1.0 if workflow == "anima" else 0.65))))

    prompt_text = str(payload.get("prompt", "")).strip()
    neg_text = str(payload.get("negative", "")).strip()
    loras = [l for l in (payload.get("loras") or []) if l.get("enabled", True) and float(l.get("weight", 0)) != 0]

    box = payload.get("box") or {"x": 0.0, "y": 0.0, "w": 0.52, "h": 1.0}
    rx = int(float(box.get("x", 0.0)) * width)
    ry = int(float(box.get("y", 0.0)) * height)
    rw = int(float(box.get("w", 0.52)) * width)
    rh = int(float(box.get("h", 1.0)) * height)
    feather = int(payload.get("feather", 48 if workflow == "anima" else 80))

    g: dict[str, Any] = {}
    next_id = [100]

    def nid() -> str:
        val = str(next_id[0])
        next_id[0] += 1
        return val

    if workflow == "moss":
        unet_name = "moss_image_base_int8_convrot.safetensors"
        g["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet_name, "weight_dtype": "default"}}
        g["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen3.5_9b_w4a8_gptq.safetensors", "type": "moss_image", "device": "default"}}
        g["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": "flux2-vae_small.safetensors"}}
    else:
        unet_name = str(payload.get("animaCheckpoint", "anima-base-v1.0.safetensors"))
        g["1"] = {"class_type": "UNETLoader", "inputs": {"unet_name": unet_name, "weight_dtype": "default"}}
        g["2"] = {"class_type": "CLIPLoader", "inputs": {"clip_name": "qwen_3_06b_base.safetensors", "type": "stable_diffusion", "device": "default"}}
        g["3"] = {"class_type": "VAELoader", "inputs": {"vae_name": "qwen_image_vae.safetensors"}}

    model_ref: list[Any] = ["1", 0]
    for l in loras:
        lfile = str(l.get("file", "")).strip()
        if not lfile:
            continue
        lid = nid()
        g[lid] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": model_ref, "lora_name": lfile, "strength_model": float(l.get("weight", 1.0))},
        }
        model_ref = [lid, 0]

    img_id = nid()
    g[img_id] = {"class_type": "LoadImage", "inputs": {"image": input_image_name}}
    mask_id = _add_rect_mask_nodes(g, next_id, width, height, rx, ry, rw, rh, feather=feather)

    pos_id = nid()
    g[pos_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": prompt_text, "clip": ["2", 0]}}
    neg_id = nid()
    g[neg_id] = {"class_type": "CLIPTextEncode", "inputs": {"text": neg_text, "clip": ["2", 0]}}

    if workflow == "anima":
        mp_id = nid()
        g[mp_id] = {"class_type": "ModelPatchLoader", "inputs": {"name": "anima-lllite-inpainting-v2.safetensors"}}
        app_id = nid()
        g[app_id] = {
            "class_type": "AnimaLLLiteApply",
            "inputs": {
                "model": model_ref,
                "model_patch": [mp_id, 0],
                "image": [img_id, 0],
                "mask": [mask_id, 0],
                "strength": 1.0,
                "start_percent": 0.0,
                "end_percent": 1.0,
            },
        }
        model_ref = [app_id, 0]
        lat_id = nid()
        g[lat_id] = {"class_type": "EmptyLatentImage", "inputs": {"width": width, "height": height, "batch_size": 1}}
        latent_ref = [lat_id, 0]
        ks_denoise = 1.0
    else:
        slg_id = nid()
        g[slg_id] = {
            "class_type": "SkipLayerGuidanceDiTSimple",
            "inputs": {"model": model_ref, "double_layers": "", "single_layers": "22", "start_percent": 0.0, "end_percent": 0.5},
        }
        model_ref = [slg_id, 0]
        enc_id = nid()
        g[enc_id] = {"class_type": "VAEEncode", "inputs": {"pixels": [img_id, 0], "vae": ["3", 0]}}
        nm_id = nid()
        g[nm_id] = {"class_type": "SetLatentNoiseMask", "inputs": {"samples": [enc_id, 0], "mask": [mask_id, 0]}}
        latent_ref = [nm_id, 0]
        ks_denoise = denoise

    ks_id = nid()
    g[ks_id] = {
        "class_type": "KSampler",
        "inputs": {
            "model": model_ref,
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "sampler_name": sampler,
            "scheduler": scheduler,
            "positive": [pos_id, 0],
            "negative": [neg_id, 0],
            "latent_image": latent_ref,
            "denoise": ks_denoise,
        },
    }
    dec_id = nid()
    g[dec_id] = {"class_type": "VAEDecode", "inputs": {"samples": [ks_id, 0], "vae": ["3", 0]}}
    save_id = nid()
    g[save_id] = {"class_type": "SaveImage", "inputs": {"images": [dec_id, 0], "filename_prefix": f"ForgePad/{workflow}_repaint"}}

    return {
        "graph": g,
        "meta": {
            "workflow": workflow,
            "model": unet_name,
            "prompt": prompt_text,
            "negative": neg_text,
            "width": width,
            "height": height,
            "outW": width,
            "outH": height,
            "steps": steps,
            "cfg": cfg,
            "sampler": sampler,
            "scheduler": scheduler,
            "seed": seed,
            "hiresEnabled": False,
            "hiresScale": 1.0,
            "controlnet": ["LLLite-Inpaint-v2"] if workflow == "anima" else [f"MaskRepaint({ks_denoise:.2f})"],
            "compositionRoute": "repaint",
            "loras": loras,
        },
    }


def build_preprocess_graph(image_name: str, preprocessor: str) -> dict[str, Any]:
    """Run a single controlnet_aux preprocessor and emit PreviewImage."""
    cls_name = PREPROCESSOR_CLASS_MAP.get(preprocessor)
    if not cls_name:
        raise ValueError(f"Unsupported preprocessor: {preprocessor}")
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": image_name}},
        "2": {"class_type": cls_name, "inputs": {"image": ["1", 0]}},
        "3": {"class_type": "PreviewImage", "inputs": {"images": ["2", 0]}},
    }
