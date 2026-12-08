(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const CLIENT_ID = "fp_" + Math.random().toString(36).slice(2, 10);

  function safeStorageGet(key, fallback = null) {
    try { return window.localStorage.getItem(key); } catch { return fallback; }
  }
  function safeStorageSet(key, val) {
    try { window.localStorage.setItem(key, val); } catch { /* ignore Safari private mode */ }
  }

  const ASPECT_PRESETS = [
    { id: "3:4", w: 896, h: 1152, rw: 16, rh: 22 },
    { id: "2:3", w: 832, h: 1216, rw: 14, rh: 22 },
    { id: "1:1", w: 1024, h: 1024, rw: 18, rh: 18 },
    { id: "4:3", w: 1152, h: 896, rw: 22, rh: 16 },
    { id: "16:9", w: 1280, h: 720, rw: 24, rh: 14 },
  ];

  const CHAR_COLORS = ["#6366f1", "#ec4899", "#10b981", "#f59e0b", "#06b6d4", "#a855f7", "#ef4444", "#84cc16"];
  const CHAR_LETTERS = "ABCDEFGHIJK";

  const COMP_PRESETS = [
    {
      id: "center_solo", label: "单人居中", workflows: ["anima", "moss"],
      chars: [{ x: 0.5, y: 0.5, w: 0.60, h: 1.0, scale: "medium" }],
    },
    {
      id: "left_third", label: "左三分壁纸", workflows: ["anima", "moss"],
      suggestRatio: [1280, 720],
      chars: [{ x: 0.28, y: 0.55, w: 0.45, h: 1.0, scale: "medium" }],
    },
    {
      id: "right_third", label: "右三分壁纸", workflows: ["anima", "moss"],
      suggestRatio: [1280, 720],
      chars: [{ x: 0.72, y: 0.55, w: 0.45, h: 1.0, scale: "medium" }],
    },
    {
      id: "wide_scenic", label: "远景大留白", workflows: ["anima", "moss"],
      suggestRatio: [1280, 720],
      chars: [{ x: 0.30, y: 0.72, w: 0.36, h: 0.72, scale: "far" }],
    },
    {
      id: "duo_side", label: "双人左右并肩", workflows: ["anima", "moss"],
      suggestRatio: [1152, 896],
      chars: [
        { x: 0.28, y: 0.52, w: 0.52, h: 1.0, scale: "medium" },
        { x: 0.72, y: 0.52, w: 0.52, h: 1.0, scale: "medium" },
      ],
    },
    {
      id: "duo_depth", label: "双人前近后远", workflows: ["anima", "moss"],
      suggestRatio: [1152, 896],
      chars: [
        { x: 0.68, y: 0.60, w: 0.52, h: 1.0, scale: "close" },
        { x: 0.28, y: 0.42, w: 0.42, h: 0.85, scale: "far" },
      ],
    },
    {
      id: "trio_line", label: "三人合影 (MOSS)", workflows: ["moss"],
      suggestRatio: [1280, 720],
      chars: [
        { x: 0.20, y: 0.52, w: 0.34, h: 1.0, scale: "medium" },
        { x: 0.50, y: 0.50, w: 0.34, h: 1.0, scale: "medium" },
        { x: 0.80, y: 0.52, w: 0.34, h: 1.0, scale: "medium" },
      ],
    },
    {
      id: "quad_line", label: "四人排排站 (MOSS)", workflows: ["moss"],
      suggestRatio: [1280, 720],
      chars: [
        { x: 0.14, y: 0.52, w: 0.25, h: 1.0, scale: "medium" },
        { x: 0.38, y: 0.52, w: 0.25, h: 1.0, scale: "medium" },
        { x: 0.62, y: 0.52, w: 0.25, h: 1.0, scale: "medium" },
        { x: 0.86, y: 0.52, w: 0.25, h: 1.0, scale: "medium" },
      ],
    },
  ];

  const PROMPT_SCHEMAS = {
    anima: {
      orderHint: "Anima 顺序：1 画质人数 → 2 角色外观 → 3 动作场景 → 4 画风补充（逗号分隔，无括号权重）",
      fields: [
        { key: "quality", num: 1, label: "画质与人数", placeholder: "masterpiece, best quality, 1girl, solo", rows: 1 },
        { key: "character", num: 2, label: "角色与外观", placeholder: "触发词、发色、瞳色、服装（如 silver hair, blue eyes, white beret, sailor uniform）", rows: 2 },
        { key: "scene", num: 3, label: "动作与场景", placeholder: "upper body, standing, sunlit rooftop, golden hour, wind in hair", rows: 2 },
        { key: "style", num: 4, label: "画风与补充", placeholder: "anime coloring, depth of field", rows: 1 },
      ],
    },
    moss: {
      orderHint: "MOSS 顺序（靠前权重大）：1 主体角色 → 2 动作姿势 → 3 场景光线 → 4 画风镜头（英文自然句）",
      fields: [
        { key: "subject", num: 1, label: "主体 / 角色外观", placeholder: "A silver-haired anime girl in a white sundress", rows: 2 },
        { key: "action", num: 2, label: "动作 / 姿势与表情", placeholder: "standing relaxed, gentle smile, wind moving her hair", rows: 1 },
        { key: "scene", num: 3, label: "场景与光线", placeholder: "in a sunlit classroom by the window, warm afternoon light", rows: 2, hasMossScenes: true },
        { key: "style", num: 4, label: "画风与镜头", placeholder: "cel shading anime key visual, clean lineart, upper body, 85mm lens", rows: 1 },
      ],
    },
  };

  const MOSS_PRESET_LABELS = {
    anime: ["纯动漫", "赛璐璐番剧感"],
    impasto: ["厚涂油画", "浓色笔触"],
    novel: ["轻小说", "薄涂水彩无字"],
    real: ["写实融合", "实景+动漫人"],
    manga_bw: ["黑白漫画", "纯黑白网点"],
    manga_color: ["淡彩漫画", "轻日常淡彩"],
  };

  const CN_MODELS = [
    { id: "pose", label: "姿势 Pose (anima-lllite-pose-1)", defaultPrep: "dwpose" },
    { id: "lineart", label: "线稿 Lineart (anima-lllite-lineart-1)", defaultPrep: "anime_lineart" },
    { id: "depth", label: "深度 Depth (anima-lllite-depth-1)", defaultPrep: "depth_anything_v2" },
  ];

  const CN_PREPROCESSORS = [
    { id: "dwpose", label: "DWPose 骨骼提取" },
    { id: "anime_lineart", label: "AnimeLineArt 动漫线稿" },
    { id: "depth_anything_v2", label: "DepthAnythingV2 深度图" },
    { id: "none", label: "跳过预处理 (已处理控制图)" },
  ];

  const state = {
    boot: null,
    ws: null,
    activeView: "studio", // 'studio' | 'shop'
    mobileTab: "create",
    workflow: "anima",
    promptMode: "structured",
    animaCheckpoint: "anima-base-v1.0.safetensors",
    mossPreset: "anime",
    mossTurbo: false,
    animaFields: {
      quality: "masterpiece, best quality, 1girl, solo",
      character: "silver hair, long hair, blue eyes, sailor uniform",
      scene: "upper body, standing by sunlit classroom window, gentle smile, warm afternoon light",
      style: "anime coloring, depth of field",
    },
    mossFields: {
      subject: "A silver-haired anime girl in a white sundress",
      action: "standing relaxed by the window, gentle smile, wind moving her hair",
      scene: "in a sunlit Japanese high school classroom by the window, warm afternoon light",
      style: "cel shading anime key visual, clean lineart, upper body, 85mm lens",
    },
    rawPrompt: "",
    neg: "worst quality, low quality, score_1, score_2, score_3, bad anatomy, extra fingers, blurry",
    negOpen: true,
    width: 896,
    height: 1152,
    steps: 26,
    cfg: 4.0,
    sampler: "er_sde",
    scheduler: "simple",
    seed: -1,
    lastSeed: null,
    loras: [],
    hires: {
      enabled: false,
      scale: 1.5,
      upscaler: "RealESRGAN_x4plus.pth",
      denoise: 0.38,
      steps: 12,
      tiledVae: true,
    },
    controlnet: {
      enabled: false,
      units: [
        {
          enabled: true,
          type: "pose",
          preprocessor: "dwpose",
          strength: 0.85,
          startPercent: 0.0,
          endPercent: 0.85,
          imageName: "",
          localPreviewUrl: "",
          preprocessedUrl: "",
        },
      ],
      uploadingUnitIdx: 0,
    },
    composition: {
      enabled: false,
      preset: "left_third",
      route: "spatial", // 'spatial' | 'regional' (Anima only)
      regionalEnd: 0.65,
      selectedCharIdx: 0,
      characters: [
        { x: 0.28, y: 0.55, w: 0.45, h: 1.0, scale: "medium", strength: 1.0, prompt: "" },
      ],
    },
    isGenerating: false,
    activePromptId: null,
    liveBlobUrl: null,
    history: [],
    activeHistoryId: null,
    presets: [],
    newPresetType: "full",
    // Anima Tag Storefront (paginated & collapsible subcats)
    tagCategories: [],
    tagLoaded: false,
    tagAisle: "c0",
    tagSubcat: "",
    tagShowAllSubcats: true,
    tagItems: [],
    tagItemsTotal: 0,
    tagHasMore: false,
    tagItemsOffset: 0,
    tagCurrentSubName: "",
    tagRouting: "auto",
    tagSearch: "",
    tagSearchHits: [],
    tagConvertSpaces: true,
    favoriteTags: [],
    // MOSS Character Storefront
    mossSummary: null,
    mossAisle: "all", // 'favorites' | 'all' | 'styles' | series name
    mossGender: "all",
    mossHair: "all",
    mossSearch: "",
    mossPage: 1,
    mossTotal: 0,
    mossItems: [],
    mossTarget: "add_comp", // 'raw_append' | 'subject' | 'add_comp' | 'replace_selected'
    mossDensity: safeStorageGet("forgepad_moss_density") || "light", // 'minimal' | 'light' | 'full'
    mossFavorites: [],
    mossSyncing: false,
    // Stage layout, color grading & history date archiving
    stageCompact: safeStorageGet("forgepad_stage_compact") === "1",
    historyDateFilter: "all", // 'all' | 'YYYY-MM-DD'
    gradeOpen: false,
    gradeComparing: false,
    gradeBusy: false,
    gradeParams: {
      highlights: 0,
      shadows: 0,
      brightness: 0,
      contrast: 0,
      warmth: 0,
      saturation: 0,
      vibrance: 0,
    },
    gradeSourceUrl: "",
    gradeSourceData: null,
    gradeCanvasW: 0,
    gradeCanvasH: 0,
    gradeRafId: 0,
    // Render caches to avoid unnecessary image/DOM churn
    lastStageUrl: "",
    lastHistRenderKey: "",
    // LoRA picker
    loraCat: "recommended",
    loraSearch: "",
    // Repaint modal
    repaintBoxKey: "left",
    repaintDenoise: 0.65,
    stripMetadata: safeStorageGet("forgepad_strip_meta") !== "0",
    wsConnected: false,
    lastErrorText: "",
  };

  function toast(msg) {
    const el = $("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.add("hidden"), 2400);
  }

  function autoGrowTextarea(el) {
    if (!el) return;
    el.style.height = "auto";
    const minH = Number(el.dataset.minHeight || 48);
    if (el.scrollHeight > 0) {
      el.style.height = `${Math.max(minH, el.scrollHeight + 2)}px`;
    }
  }

  function autoGrowAllPrompts() {
    document.querySelectorAll("textarea.auto-grow").forEach((el) => autoGrowTextarea(el));
  }

  function applyStageLayout() {
    const grid = $("studio-grid");
    if (grid) grid.classList.toggle("layout-wide-prompt", state.stageCompact);
    const btn = $("btn-toggle-stage-size");
    if (btn) {
      btn.textContent = state.stageCompact ? "恢复预览" : "缩小预览";
      btn.classList.toggle("btn-primary", state.stageCompact);
      btn.classList.toggle("btn-ghost", !state.stageCompact);
    }
    requestAnimationFrame(autoGrowAllPrompts);
  }

  const GRADE_DEFAULT = {
    highlights: 0,
    shadows: 0,
    brightness: 0,
    contrast: 0,
    warmth: 0,
    saturation: 0,
    vibrance: 0,
  };

  const GRADE_PRESETS = {
    anti_overexp: { highlights: -38, shadows: 8, brightness: -6, contrast: 4, warmth: 0, saturation: -10, vibrance: -8 },
    soft_desat: { highlights: -14, shadows: 6, brightness: 0, contrast: -4, warmth: 0, saturation: -22, vibrance: -16 },
    filmic_muted: { highlights: -20, shadows: -6, brightness: -4, contrast: 10, warmth: -8, saturation: -26, vibrance: -12 },
    bright_clear: { highlights: -8, shadows: 22, brightness: 8, contrast: 6, warmth: 4, saturation: 4, vibrance: 6 },
  };

  const GRADE_LABELS = {
    highlights: "高光",
    shadows: "阴影",
    saturation: "饱和度",
    vibrance: "自然饱和",
    brightness: "亮度",
    contrast: "对比度",
    warmth: "色温",
  };

  function hasActiveGrade(p = state.gradeParams) {
    return Object.values(p || {}).some((v) => Number(v) !== 0);
  }

  function formatGradeSummary(p) {
    if (!p || typeof p !== "object") return "";
    const parts = [];
    for (const [k, lbl] of Object.entries(GRADE_LABELS)) {
      const v = Number(p[k] || 0);
      if (v !== 0) parts.push(`${lbl} ${v > 0 ? "+" : ""}${v}`);
    }
    return parts.join(" · ");
  }

  function syncGradeSlidersUI() {
    document.querySelectorAll("[data-gkey]").forEach((sl) => {
      const k = sl.dataset.gkey;
      const v = Number(state.gradeParams[k] || 0);
      sl.value = v;
      const out = $(`gval-${k}`);
      if (out) out.textContent = v > 0 ? `+${v}` : String(v);
    });
    const toggleBtn = $("btn-toggle-grade");
    if (toggleBtn) {
      toggleBtn.classList.toggle("btn-primary", state.gradeOpen || hasActiveGrade());
      toggleBtn.classList.toggle("btn-secondary", !(state.gradeOpen || hasActiveGrade()));
    }
    const panel = $("grade-panel");
    if (panel) panel.classList.toggle("hidden", !state.gradeOpen);
  }

  function resetGradeState(closePanel = false) {
    state.gradeParams = { ...GRADE_DEFAULT };
    state.gradeComparing = false;
    if (closePanel) state.gradeOpen = false;
    syncGradeSlidersUI();
    updateStageGradeVisibility();
  }

  function updateStageGradeVisibility() {
    const img = $("stage-img");
    const canvas = $("stage-grade-canvas");
    if (!img || !canvas) return;
    const showCanvas = !state.isGenerating && state.gradeOpen && hasActiveGrade() && !state.gradeComparing && Boolean(state.gradeSourceData);
    canvas.classList.toggle("hidden", !showCanvas);
    if (!state.isGenerating && state.lastStageUrl) {
      img.classList.toggle("hidden", showCanvas);
    }
  }

  function loadGradeSourceBitmap(url) {
    if (!url) return Promise.resolve(false);
    if (state.gradeSourceUrl === url && state.gradeSourceData) {
      return Promise.resolve(true);
    }
    return new Promise((resolve) => {
      const loader = new Image();
      loader.crossOrigin = "anonymous";
      loader.onload = () => {
        const maxSide = 1100;
        let w = loader.naturalWidth || 1;
        let h = loader.naturalHeight || 1;
        const scale = Math.min(1, maxSide / Math.max(w, h));
        w = Math.max(1, Math.round(w * scale));
        h = Math.max(1, Math.round(h * scale));
        const off = document.createElement("canvas");
        off.width = w;
        off.height = h;
        const octx = off.getContext("2d", { willReadFrequently: true });
        octx.drawImage(loader, 0, 0, w, h);
        state.gradeSourceData = octx.getImageData(0, 0, w, h);
        state.gradeSourceUrl = url;
        state.gradeCanvasW = w;
        state.gradeCanvasH = h;
        resolve(true);
      };
      loader.onerror = () => resolve(false);
      loader.src = url;
    });
  }

  function renderGradeCanvasNow() {
    state.gradeRafId = 0;
    const canvas = $("stage-grade-canvas");
    const srcImg = state.gradeSourceData;
    if (!canvas || !srcImg || !hasActiveGrade()) {
      updateStageGradeVisibility();
      return;
    }
    if (canvas.width !== state.gradeCanvasW || canvas.height !== state.gradeCanvasH) {
      canvas.width = state.gradeCanvasW;
      canvas.height = state.gradeCanvasH;
    }
    const ctx = canvas.getContext("2d");
    const outImg = ctx.createImageData(state.gradeCanvasW, state.gradeCanvasH);
    const s = srcImg.data;
    const d = outImg.data;

    const highlights = Number(state.gradeParams.highlights || 0);
    const shadows = Number(state.gradeParams.shadows || 0);
    const brightness = Number(state.gradeParams.brightness || 0);
    const contrast = Number(state.gradeParams.contrast || 0);
    const warmth = Number(state.gradeParams.warmth || 0);
    const saturation = Number(state.gradeParams.saturation || 0);
    const vibrance = Number(state.gradeParams.vibrance || 0);

    const hasHS = highlights !== 0 || shadows !== 0;
    const hMul = (highlights / 100) * (highlights < 0 ? 0.48 : 0.42);
    const sMul = (shadows / 100) * (shadows > 0 ? 0.38 : 0.45);
    const expMul = brightness !== 0 ? Math.pow(2, brightness / 65) : 1;
    const cf = contrast !== 0 ? 1 + (contrast / 50) * 0.55 : 1;
    const wShift = warmth !== 0 ? (warmth / 100) * 0.24 : 0;
    const wR = 1 + wShift;
    const wG = 1 + wShift * 0.15;
    const wB = 1 - wShift;
    const sf = saturation !== 0 ? 1 + saturation / 100 : 1;
    const vNorm = vibrance / 100;

    for (let i = 0, len = s.length; i < len; i += 4) {
      let r = s[i] / 255;
      let g = s[i + 1] / 255;
      let b = s[i + 2] / 255;

      if (hasHS) {
        const lum = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        if (highlights !== 0) {
          let ht = (lum - 0.45) / 0.55;
          if (ht > 0) {
            if (ht > 1) ht = 1;
            const hm = ht * ht * (3 - 2 * ht);
            if (highlights < 0) {
              const f = 1 + hMul * hm;
              r *= f; g *= f; b *= f;
            } else {
              const f = hMul * hm;
              r += (1 - r) * f; g += (1 - g) * f; b += (1 - b) * f;
            }
          }
        }
        if (shadows !== 0) {
          let st = (0.55 - lum) / 0.55;
          if (st > 0) {
            if (st > 1) st = 1;
            const sm = st * st * (3 - 2 * st);
            if (shadows > 0) {
              const f = sMul * sm;
              r += (1 - r) * f; g += (1 - g) * f; b += (1 - b) * f;
            } else {
              const f = 1 + sMul * sm;
              r *= f; g *= f; b *= f;
            }
          }
        }
      }

      if (brightness !== 0) {
        r *= expMul; g *= expMul; b *= expMul;
      }
      if (contrast !== 0) {
        r = (r - 0.5) * cf + 0.5;
        g = (g - 0.5) * cf + 0.5;
        b = (b - 0.5) * cf + 0.5;
      }
      if (warmth !== 0) {
        r *= wR; g *= wG; b *= wB;
      }
      if (saturation !== 0) {
        const l1 = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        r = l1 + (r - l1) * sf;
        g = l1 + (g - l1) * sf;
        b = l1 + (b - l1) * sf;
      }
      if (vibrance !== 0) {
        const rc = r < 0 ? 0 : (r > 1 ? 1 : r);
        const gc = g < 0 ? 0 : (g > 1 ? 1 : g);
        const bc = b < 0 ? 0 : (b > 1 ? 1 : b);
        const mx = rc > gc ? (rc > bc ? rc : bc) : (gc > bc ? gc : bc);
        const mn = rc < gc ? (rc < bc ? rc : bc) : (gc < bc ? gc : bc);
        const sat = mx - mn;
        const l2 = 0.2126 * r + 0.7152 * g + 0.0722 * b;
        const vf = vibrance > 0
          ? 1 + vNorm * (1 - sat) * 0.85
          : 1 + vNorm * (0.35 + 0.65 * sat);
        r = l2 + (r - l2) * vf;
        g = l2 + (g - l2) * vf;
        b = l2 + (b - l2) * vf;
      }

      d[i] = r <= 0 ? 0 : (r >= 1 ? 255 : Math.round(r * 255));
      d[i + 1] = g <= 0 ? 0 : (g >= 1 ? 255 : Math.round(g * 255));
      d[i + 2] = b <= 0 ? 0 : (b >= 1 ? 255 : Math.round(b * 255));
      d[i + 3] = s[i + 3];
    }
    ctx.putImageData(outImg, 0, 0);
    updateStageGradeVisibility();
  }

  function scheduleGradeRender() {
    if (!state.gradeOpen) return;
    if (!state.gradeSourceData && state.lastStageUrl) {
      loadGradeSourceBitmap(state.lastStageUrl).then((ok) => {
        if (ok) scheduleGradeRender();
      });
      return;
    }
    if (!state.gradeRafId) {
      state.gradeRafId = requestAnimationFrame(renderGradeCanvasNow);
    }
  }

  async function runColorGradeExport(saveToHistory) {
    if (state.gradeBusy) return;
    const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
    if (!cur?.image?.filename) {
      toast("当前没有可调色的图片");
      return;
    }
    if (!hasActiveGrade()) {
      toast("尚未调整任何色彩参数");
      return;
    }
    state.gradeBusy = true;
    const dlBtn = $("btn-grade-download");
    const svBtn = $("btn-grade-save");
    if (dlBtn) dlBtn.disabled = true;
    if (svBtn) svBtn.disabled = true;
    toast(saveToHistory ? "正在按原始分辨率渲染并存入历史..." : "正在按原始分辨率渲染调色图...");
    try {
      const payload = {
        sourceHistoryId: cur.id,
        filename: cur.image.filename,
        subfolder: cur.image.subfolder || "",
        type: cur.image.type || "output",
        params: state.gradeParams,
        stripMetadata: state.stripMetadata,
        saveToHistory,
      };
      if (!saveToHistory) {
        const resp = await fetch("/api/color-grade", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        if (!resp.ok) {
          const errText = await resp.text();
          throw new Error(errText || `HTTP ${resp.status}`);
        }
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${cur.image.filename.replace(/\.png$/i, "")}_graded.png`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 4000);
        toast("调色图已开始下载");
      } else {
        const res = await api("/api/color-grade", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
          timeoutMs: 30000,
        });
        if (res.record) {
          state.history.unshift(res.record);
          state.activeHistoryId = res.record.id;
          state.historyDateFilter = "all";
          state.lastHistRenderKey = "";
          resetGradeState(false);
          renderStage();
          toast("已另存为新调色版本并加入历史记录");
        }
      }
    } catch (e) {
      toast(`调色处理失败：${e.message}`);
    } finally {
      state.gradeBusy = false;
      if (dlBtn) dlBtn.disabled = false;
      if (svBtn) svBtn.disabled = false;
    }
  }

  function openLightbox() {
    const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
    const canvas = $("stage-grade-canvas");
    const img = $("stage-img");
    let src = "";
    if (canvas && !canvas.classList.contains("hidden")) {
      src = canvas.toDataURL("image/png");
    } else if (img && !img.classList.contains("hidden") && img.src) {
      src = img.src;
    }
    if (!src) return;
    $("lightbox-img").src = src;
    $("lightbox-caption").textContent = cur
      ? `${cur.image?.filename || ""} · ${cur.outW || cur.width}×${cur.outH || cur.height}${hasActiveGrade() && state.gradeOpen ? " (实时调色预览)" : ""}`
      : "";
    $("lightbox-modal").classList.remove("hidden");
  }

  function formatLocalDateKey(tsSec) {
    if (!tsSec) return "未知日期";
    const d = new Date(Number(tsSec) * 1000);
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function formatDatePillLabel(dateKey) {
    const todayKey = formatLocalDateKey(Date.now() / 1000);
    const yestKey = formatLocalDateKey(Date.now() / 1000 - 86400);
    if (dateKey === todayKey) return "今天";
    if (dateKey === yestKey) return "昨天";
    return dateKey.length === 10 ? dateKey.slice(5) : dateKey;
  }

  function buildMossCharPrompt(it, density = state.mossDensity) {
    const base = it.copyright && it.copyright.toLowerCase() !== "original"
      ? `${it.name} from ${it.copyright}`
      : it.name;
    if (it.kind === "style") return it.copyPrompt || it.name;
    if (density === "minimal") return base;
    if (density === "full") return it.copyPrompt || base;

    // Light mode (default): character identity + 3-4 concise anchor traits without macro close-up bloat
    const anchors = [];
    const seen = new Set();
    const addAnchor = (raw) => {
      const t = String(raw || "").trim().replace(/\.$/, "");
      const low = t.toLowerCase();
      if (!t || seen.has(low)) return;
      seen.add(low);
      anchors.push(t);
    };

    const rawCopy = String(it.copyPrompt || "");
    const appMatch = rawCopy.match(/Appearance:\s*(.+)$/i);
    const appTokens = appMatch
      ? appMatch[1].split(",").map((x) => x.trim().replace(/\.$/, "")).filter(Boolean)
      : [];

    // Prefer clean hair & eye colors first
    for (const h of (it.hair || []).slice(0, 1)) {
      addAnchor(h.includes("hair") ? h : `${h} hair`);
    }
    for (const ey of (it.eyes || []).slice(0, 1)) {
      addAnchor(ey.includes("eye") ? ey : `${ey} eyes`);
    }

    const macroSkipRe = /\b(ear fluff|hair between eyes|eyelash|eyebrow|pupil|iris|blush|smile|mouth|looking at|looking away|viewer|female human|male human|character|animal ears|bangs|sidelocks|forehead|parted lips|hair ornament|hair over|long hair|short hair|medium hair|very long hair|hair gathered)\b/i;
    const priorityRe = /\b(cat ears|fox ears|rabbit ears|bunny ears|wolf ears|dog ears|elf ears|pointy ears|horns?|halo|wings?|tail|twintails|ponytail|braid|glasses|hairband|hat|beret|ribbon|bow|ahoge|heterochromia)\b/i;

    for (const tok of appTokens) {
      if (anchors.length >= 4) break;
      if (macroSkipRe.test(tok)) continue;
      if (priorityRe.test(tok)) addAnchor(tok);
    }
    if (anchors.length < 3) {
      for (const tok of appTokens) {
        if (anchors.length >= 4) break;
        if (macroSkipRe.test(tok)) continue;
        if (tok.split(/\s+/).length <= 3) addAnchor(tok);
      }
    }

    return anchors.length ? `${base} (${anchors.join(", ")})` : base;
  }

  async function api(url, opts = {}) {
    const controller = typeof AbortController !== "undefined" ? new AbortController() : null;
    const timeoutMs = opts.timeoutMs || 15000;
    const timer = controller ? setTimeout(() => controller.abort(), timeoutMs) : null;
    try {
      const fetchOpts = { ...opts };
      delete fetchOpts.timeoutMs;
      if (controller && !fetchOpts.signal) fetchOpts.signal = controller.signal;
      const resp = await fetch(url, fetchOpts);
      const text = await resp.text();
      let data = {};
      try { data = JSON.parse(text); } catch { data = { raw: text }; }
      if (!resp.ok) throw new Error(data.error || data.detail || `HTTP ${resp.status}`);
      return data;
    } finally {
      if (timer) clearTimeout(timer);
    }
  }

  function getFields() {
    return state.workflow === "anima" ? state.animaFields : state.mossFields;
  }

  function gridPosPhrase(x, y, scale) {
    const h = x < 0.28 ? "on the far left" : x < 0.44 ? "on the left" : x <= 0.56 ? "in the center" : x <= 0.72 ? "on the right" : "on the far right";
    const v = y < 0.32 ? "in the upper background" : y > 0.68 ? "in the lower foreground" : "";
    const s = scale === "close" ? "in the close foreground" : scale === "far" ? "further back in the distance" : "";
    return [h, v, s].filter(Boolean).join(", ");
  }

  function compilePromptPreview() {
    if (state.promptMode === "raw") return state.rawPrompt.trim();
    const f = getFields();
    const comp = state.composition;
    const validChars = comp.characters.filter((c) => (c.prompt || "").trim());

    if (!comp.enabled || !validChars.length) {
      const order = state.workflow === "anima" ? ["quality", "character", "scene", "style"] : ["subject", "action", "scene", "style"];
      return order.map((k) => (f[k] || "").trim()).filter(Boolean).join(", ");
    }

    const sorted = [...validChars].sort((a, b) => a.x - b.x);
    if (state.workflow === "moss") {
      const sents = [];
      if (sorted.length === 1) {
        const c = sorted[0];
        let lead = `${c.prompt.trim().replace(/\.$/, "")}, positioned ${gridPosPhrase(c.x, c.y, c.scale)}`;
        if (comp.preset === "left_third" || comp.preset === "right_third") {
          lead += `, rule of thirds with scenic negative space on the ${c.x < 0.5 ? "right" : "left"} side`;
        } else if (comp.preset === "wide_scenic") {
          lead += ", wide landscape vista with vast open sky";
        }
        if (f.action.trim()) lead += `, ${f.action.trim().replace(/\.$/, "")}`;
        sents.push(lead + ".");
        if (f.scene.trim()) sents.push(f.scene.trim().replace(/\.$/, "") + ".");
      } else {
        let head = `${sorted.length} characters together in a single unified scene`;
        if (f.scene.trim()) head += `, ${f.scene.trim().replace(/\.$/, "")}`;
        if (f.action.trim()) head += `, ${f.action.trim().replace(/\.$/, "")}`;
        sents.push(head + ".");
        sorted.forEach((c) => {
          const p = gridPosPhrase(c.x, c.y, c.scale);
          sents.push(`${p.charAt(0).toUpperCase() + p.slice(1)}, ${c.prompt.trim().replace(/\.$/, "")}.`);
        });
      }
      if (f.style.trim()) sents.push(f.style.trim().replace(/\.$/, "") + ".");
      return sents.join(" ");
    }

    // Anima preview
    if (sorted.length === 1) {
      const c = sorted[0];
      const pos = gridPosPhrase(c.x, c.y, c.scale);
      const extra = (comp.preset === "left_third" || comp.preset === "right_third")
        ? `rule of thirds, character positioned ${pos}, wide scenic negative space on the ${c.x < 0.5 ? "right" : "left"}`
        : `character positioned ${pos}`;
      return [f.quality, c.prompt, extra, f.scene, f.style].map((x) => (x || "").trim()).filter(Boolean).join(", ");
    }
    const modeTag = comp.route === "regional" ? "[区域条件强隔离 0→65%] " : "";
    const parts = sorted.slice(0, 2).map((c) => `The character ${gridPosPhrase(c.x, c.y, c.scale)}: ${c.prompt.trim()}`);
    return modeTag + [f.quality, "standing together in a single unified scene", f.scene].filter(Boolean).join(", ") + ". " + parts.join(". ") + (f.style.trim() ? `. ${f.style.trim()}` : "");
  }

  // -------------------- WebSocket Live Progress & Preview --------------------
  function connectWS() {
    const proto = location.protocol === "https:" ? "wss:" : "ws:";
    const ws = new WebSocket(`${proto}//${location.host}/ws/${CLIENT_ID}`);
    ws.binaryType = "arraybuffer";
    state.ws = ws;

    ws.onopen = () => {
      state.wsConnected = true;
      if (state.boot?.comfyOnline) updateStatus("connected");
      else updateStatus("booting");
    };
    ws.onerror = () => {
      state.wsConnected = false;
      if (state.boot?.comfyOnline) updateStatus("http_only");
    };
    ws.onclose = () => {
      state.wsConnected = false;
      if (state.boot?.comfyOnline) updateStatus("http_only");
      else updateStatus("disconnected");
      setTimeout(connectWS, 3000);
    };
    ws.onmessage = async (ev) => {
      if (typeof ev.data === "string") {
        let msg;
        try { msg = JSON.parse(ev.data); } catch { return; }
        if (msg.type === "forgepad_error") {
          if (state.boot) state.boot.comfyOnline = false;
          updateStatus("offline");
          startOfflineRecoveryPoll();
          return;
        }
        if (msg.type === "forgepad_comfy_online" || msg.type === "status") {
          if (!state.boot?.comfyOnline) {
            await refreshBootstrapFromComfy();
          } else {
            updateStatus("connected");
          }
        }
        handleWsJson(msg);
      } else {
        // Binary live preview frame: byte 0 = format (1=jpeg, 2=png), rest = image bytes
        const buf = new Uint8Array(ev.data);
        if (buf.length < 10) return;
        const mime = buf[0] === 2 ? "image/png" : "image/jpeg";
        const blob = new Blob([buf.subarray(1)], { type: mime });
        if (state.liveBlobUrl) URL.revokeObjectURL(state.liveBlobUrl);
        state.liveBlobUrl = URL.createObjectURL(blob);
        const img = $("stage-img");
        img.src = state.liveBlobUrl;
        img.classList.remove("hidden");
        $("stage-placeholder").classList.add("hidden");
        $("live-badge").classList.remove("hidden");
        $("stage-mode-badge").textContent = "实时采样预览";
      }
    };
  }

  async function handleWsJson(msg) {
    const t = msg.type;
    const d = msg.data || {};
    if (t === "progress") {
      const val = Number(d.value || 0);
      const max = Number(d.max || 1);
      const pct = Math.min(100, Math.round((val / max) * 100));
      $("progress-bar").style.width = `${pct}%`;
      $("progress-step-text").textContent = `Step ${val} / ${max} (${pct}%)`;
      $("live-badge-text").textContent = `LIVE · Step ${val}/${max}`;
    } else if (t === "executing") {
      if (d.node) {
        $("progress-phase").textContent = `执行节点 #${d.node}...`;
      } else if (d.prompt_id && d.prompt_id === state.activePromptId) {
        await finalizePrompt(d.prompt_id);
      }
    } else if (t === "executed" && d.prompt_id === state.activePromptId) {
      await finalizePrompt(d.prompt_id);
    } else if (t === "execution_error" && d.prompt_id === state.activePromptId) {
      setGenerating(false);
      toast(`生成报错：${d.exception_message || "请检查 ComfyUI 日志"}`);
    }
  }

  async function finalizePrompt(pid) {
    if (!state.activePromptId || state.activePromptId !== pid) return;
    try {
      const res = await api(`/api/history/${pid}`);
      if (!res.ready) return;
      state.activePromptId = null;
      setGenerating(false);
      if (res.error) {
        toast("ComfyUI 执行出错，请查看控制台详情");
        return;
      }
      if (res.record) {
        state.lastSeed = res.record.seed;
        state.history = [res.record, ...state.history.filter((h) => h.id !== res.record.id)].slice(0, 50);
        state.activeHistoryId = res.record.id;
        renderSampling();
        renderStage();
        toast(`出图完成 · ${res.record.outW}×${res.record.outH} · 耗时 ${res.record.elapsed}`);
      }
    } catch (e) {
      console.error(e);
    }
  }

  let offlinePollTimer = null;

  function startOfflineRecoveryPoll() {
    if (offlinePollTimer) return;
    offlinePollTimer = setInterval(async () => {
      if (state.boot?.comfyOnline) {
        clearInterval(offlinePollTimer);
        offlinePollTimer = null;
        return;
      }
      await refreshBootstrapFromComfy();
    }, 3000);
  }

  async function refreshBootstrapFromComfy() {
    try {
      const boot = await api("/api/bootstrap");
      if (!boot.comfyOnline) {
        updateStatus("offline");
        startOfflineRecoveryPoll();
        return false;
      }
      const wasOffline = !state.boot?.comfyOnline;
      state.boot = boot;
      populateDropdownsFromBoot(boot);
      if (offlinePollTimer) {
        clearInterval(offlinePollTimer);
        offlinePollTimer = null;
      }
      updateStatus("connected");
      if (wasOffline) {
        syncAll();
        toast("已自动连接至 ComfyUI 后端");
      }
      return true;
    } catch {
      updateStatus("offline");
      return false;
    }
  }

  function updateStatus(mode) {
    const dot = $("status-dot");
    const txt = $("status-text");
    if (state.isGenerating) {
      dot.className = "status-dot warn";
      txt.textContent = "ComfyUI 推理中 · 1 张任务运行";
    } else if (mode === "connected" && state.boot?.comfyOnline) {
      dot.className = "status-dot";
      const gpu = state.boot.systemStats?.devices?.[0]?.name?.split(":")[0] || "GPU 就绪";
      txt.textContent = `ComfyUI 已连接 · ${gpu}`;
    } else if (mode === "http_only" && state.boot?.comfyOnline) {
      dot.className = "status-dot";
      txt.textContent = "ComfyUI 已连接 (HTTP 兼容模式 · 可正常出图，若开代理请绕过局域网)";
    } else if (mode === "booting") {
      dot.className = "status-dot warn";
      txt.textContent = "等待 ComfyUI 启动完成（自动重连中）...";
    } else if (mode === "disconnected") {
      dot.className = "status-dot warn";
      txt.textContent = "连接断开，点击此处重连...";
    } else if (mode === "error") {
      dot.className = "status-dot err";
      txt.textContent = `连接异常：${state.lastErrorText || "未知错误"}（点此重试）`;
    } else {
      dot.className = "status-dot err";
      txt.textContent = "等待 ComfyUI 上线 (点此立即重连)";
    }
  }

  // -------------------- Rendering Core Views --------------------
  function renderViewSwitch() {
    const isShop = state.activeView === "shop";
    $("view-studio").classList.toggle("hidden", isShop);
    $("view-anima-shop").classList.toggle("hidden", !(isShop && state.workflow === "anima"));
    $("view-moss-shop").classList.toggle("hidden", !(isShop && state.workflow === "moss"));

    $("view-btn-studio").classList.toggle("active", !isShop);
    $("view-btn-shop").classList.toggle("active", isShop);
    $("shop-tab-label").textContent = state.workflow === "anima" ? "标签超市 (11类)" : "MOSS 角色商店 (3.4w)";
    $("btn-go-shop").textContent = state.workflow === "anima" ? "逛标签超市 →" : "逛 MOSS 角色商店 →";
    $("btn-shop-sticky").textContent = state.workflow === "anima" ? "标签超市" : "角色商店";
  }

  function renderWorkflowHeader() {
    const isAnima = state.workflow === "anima";
    $("wf-btn-anima").classList.toggle("active", isAnima);
    $("wf-btn-moss").classList.toggle("active", !isAnima);

    $("anima-model-panel").classList.toggle("hidden", !isAnima);
    $("moss-preset-panel").classList.toggle("hidden", isAnima);
    $("controlnet-card").classList.toggle("hidden", !isAnima);

    $("model-section-label").textContent = isAnima ? "Anima 底模选择" : "MOSS 底模与画风预设";
    $("workflow-arch-badge").textContent = isAnima ? "Qwen3-0.6B · Qwen-Image VAE" : "Qwen3.5-9B · Flux2 VAE";
    $("slg-pill").textContent = isAnima ? "Cosmos-Predict2 DiT" : "SLG 层 22 · 自动启用";
    $("preset-count-pill").textContent = state.presets.length;

    if (isAnima) {
      $("anima-checkpoint").value = state.animaCheckpoint;
    } else {
      $("moss-turbo-toggle").checked = state.mossTurbo;
      const presets = state.boot?.mossLibrary?.presets || {};
      $("moss-preset-chips").innerHTML = Object.keys(MOSS_PRESET_LABELS)
        .filter((k) => presets[k] || true)
        .map((k) => {
          const [name, desc] = MOSS_PRESET_LABELS[k];
          return `<button type="button" data-mp="${k}" class="chip-card ${state.mossPreset === k ? "active" : ""}">
            <span style="font-size:12px;font-weight:700;">${name}</span>
            <span class="text-xs" style="opacity:0.78;">${desc}</span>
          </button>`;
        }).join("");
      document.querySelectorAll("[data-mp]").forEach((btn) => {
        btn.onclick = () => applyMossPreset(btn.dataset.mp);
      });
    }
    renderViewSwitch();
  }

  function renderPromptComposer() {
    const schema = PROMPT_SCHEMAS[state.workflow];
    const f = getFields();
    const isStruct = state.promptMode === "structured";

    $("pmode-structured").classList.toggle("active", isStruct);
    $("pmode-raw").classList.toggle("active", !isStruct);
    $("prompt-order-banner").textContent = schema.orderHint;
    $("structured-fields").classList.toggle("hidden", !isStruct);
    $("raw-prompt-wrap").classList.toggle("hidden", isStruct);

    if (isStruct) {
      const scenes = state.boot?.mossLibrary?.scene_library || {};
      $("structured-fields").innerHTML = schema.fields.map((fd) => {
        const val = f[fd.key] || "";
        const disabledByComp = state.composition.enabled && ((state.workflow === "anima" && fd.key === "character") || (state.workflow === "moss" && fd.key === "subject"));
        const sceneBar = fd.hasMossScenes && Object.keys(scenes).length ? `
          <div class="h-scroll" style="margin-top:4px;">
            <span class="text-xs muted" style="flex-shrink:0;align-self:center;">场景库：</span>
            ${Object.keys(scenes).map((sk) => `<button type="button" data-mscene="${sk}" class="btn btn-sm btn-ghost" style="flex-shrink:0;">${sk}</button>`).join("")}
          </div>` : "";
        const shopQuick = state.workflow === "anima"
          ? `<button type="button" data-slot-shop="${fd.key}" class="btn btn-sm btn-ghost" style="color:var(--link);">+ 挑标签</button>`
          : (fd.key === "subject" ? `<button type="button" id="btn-moss-subject-shop" class="btn btn-sm btn-ghost" style="color:var(--link);">+ 选已知角色</button>` : "");

        return `<div class="sub-box" style="${disabledByComp ? "opacity:0.55;" : ""}">
          <div class="row-between">
            <span class="row" style="font-size:12px;font-weight:700;">
              <span class="field-num">${fd.num}</span>
              <span>${fd.label}</span>
              ${disabledByComp ? `<span class="pill">已由下方构图角色栏接管</span>` : ""}
            </span>
            <div class="row" style="gap:4px;">
              ${shopQuick}
              ${val ? `<button type="button" data-clear-fd="${fd.key}" class="btn btn-sm btn-ghost muted">清空</button>` : ""}
            </div>
          </div>
          <textarea data-fd="${fd.key}" class="auto-grow" rows="${fd.rows}" placeholder="${fd.placeholder}">${escapeHtml(val)}</textarea>
          ${sceneBar}
        </div>`;
      }).join("");

      document.querySelectorAll("[data-fd]").forEach((ta) => {
        ta.oninput = () => { f[ta.dataset.fd] = ta.value; autoGrowTextarea(ta); renderCompiledPreview(); };
      });
      document.querySelectorAll("[data-clear-fd]").forEach((btn) => {
        btn.onclick = () => { f[btn.dataset.clearFd] = ""; renderPromptComposer(); };
      });
      document.querySelectorAll("[data-slot-shop]").forEach((btn) => {
        btn.onclick = () => {
          state.tagRouting = btn.dataset.slotShop;
          openStorefront();
        };
      });
      const mossSubShop = $("btn-moss-subject-shop");
      if (mossSubShop) {
        mossSubShop.onclick = () => { state.mossTarget = "subject"; openStorefront(); };
      }
      document.querySelectorAll("[data-mscene]").forEach((btn) => {
        btn.onclick = () => {
          state.mossFields.scene = scenes[btn.dataset.mscene] || "";
          renderPromptComposer();
          toast(`已填入 MOSS 场景：${btn.dataset.mscene}`);
        };
      });
    } else {
      $("raw-prompt-input").value = state.rawPrompt;
    }

    renderCompiledPreview();
    renderNegative();
    requestAnimationFrame(autoGrowAllPrompts);
  }

  function renderCompiledPreview() {
    const txt = compilePromptPreview();
    $("compiled-preview").textContent = txt || "（尚未输入正向提示词）";
    $("compiled-len").textContent = `${txt.length} 字符`;
  }

  function renderNegative() {
    $("neg-input").value = state.neg;
    $("neg-wrapper").classList.toggle("hidden", !state.negOpen);
    $("neg-chevron").textContent = state.negOpen ? "▴" : "▾";
    $("neg-status-pill").textContent = state.neg.trim() ? "已填" : "留空";

    const chips = state.workflow === "anima"
      ? [
          ["+通用画质负向", "worst quality, low quality, score_1, score_2, score_3, bad anatomy, extra fingers"],
          ["+防分屏白线", "split screen, vertical split, white border, divider line, comic panel, 2koma"],
          ["+去水印文字", "watermark, text, signature, username, logo, blurry"],
        ]
      : [
          ["+去标题文字", "text, title, logo, letters, caption"],
          ["+去漫画气泡", "speech bubble, dialogue bubble, sound effect"],
          ["+纯黑白去色", "color, colored eyes, blush, pink, saturated colors, gradient"],
        ];
    $("neg-quick-chips").innerHTML = chips
      .map(([lbl, val]) => `<button type="button" data-neg-add="${escapeAttr(val)}" class="btn btn-sm btn-ghost">${lbl}</button>`)
      .join("");
    document.querySelectorAll("[data-neg-add]").forEach((btn) => {
      btn.onclick = () => {
        const v = btn.dataset.negAdd;
        state.neg = state.neg.trim() ? `${state.neg.trim()}, ${v}` : v;
        renderNegative();
      };
    });
  }

  // -------------------- Composition & Positioning (Single + Multi) --------------------
  function renderComposition() {
    const comp = state.composition;
    const isAnima = state.workflow === "anima";
    const maxChars = isAnima ? 2 : 11;

    if (isAnima && comp.characters.length > 2) {
      comp.characters = comp.characters.slice(0, 2);
      comp.selectedCharIdx = Math.min(comp.selectedCharIdx, comp.characters.length - 1);
    }

    $("comp-toggle").checked = comp.enabled;
    $("comp-body").classList.toggle("hidden", !comp.enabled);
    $("comp-badge").textContent = comp.enabled ? `${comp.characters.length} 人 · ${comp.route === "regional" && isAnima ? "区域隔离" : "空间句"}` : "未开启";
    $("comp-badge").className = comp.enabled ? "pill pill-accent" : "pill";
    if (!comp.enabled) return;

    // Presets
    const availPresets = COMP_PRESETS.filter((p) => p.workflows.includes(state.workflow));
    $("comp-preset-chips").innerHTML = availPresets.map((p) => `
      <button type="button" data-cpreset="${p.id}" class="btn btn-sm ${comp.preset === p.id ? "btn-primary" : "btn-ghost"}">${p.label}</button>
    `).join("");
    document.querySelectorAll("[data-cpreset]").forEach((btn) => {
      btn.onclick = () => applyCompPreset(btn.dataset.cpreset);
    });

    // 5x5 Interactive Grid
    const gridEl = $("comp-grid");
    gridEl.style.aspectRatio = `${state.width} / ${state.height}`;
    let cellsHtml = "";
    for (let r = 0; r < 5; r++) {
      for (let c = 0; c < 5; c++) {
        cellsHtml += `<button type="button" class="comp-cell" data-gc="${c}" data-gr="${r}"></button>`;
      }
    }
    const overlays = comp.characters.map((ch, i) => {
      const col = CHAR_COLORS[i % CHAR_COLORS.length];
      const letter = CHAR_LETTERS[i] || String(i + 1);
      const selected = i === comp.selectedCharIdx;
      const bw = (ch.w || 0.45) * 100;
      const bh = (ch.h || 1.0) * 100;
      const left = Math.max(0, Math.min(100 - bw, ch.x * 100 - bw / 2));
      const top = Math.max(0, Math.min(100 - bh, ch.y * 100 - bh / 2));
      return `
        <div class="comp-region-box" style="left:${left}%;top:${top}%;width:${bw}%;height:${bh}%;background:${col};border-color:${col};"></div>
        <div class="comp-marker" style="left:${ch.x * 100}%;top:${ch.y * 100}%;background:${col};${selected ? "outline:2px solid #fff;" : ""}">
          角色 ${letter}
        </div>`;
    }).join("");
    gridEl.innerHTML = cellsHtml + overlays;

    gridEl.querySelectorAll(".comp-cell").forEach((cell) => {
      cell.onclick = () => {
        const c = Number(cell.dataset.gc);
        const r = Number(cell.dataset.gr);
        const ch = comp.characters[comp.selectedCharIdx];
        if (!ch) return;
        ch.x = +((c + 0.5) / 5).toFixed(2);
        ch.y = +((r + 0.5) / 5).toFixed(2);
        renderComposition();
        renderCompiledPreview();
      };
    });

    const addBtn = $("btn-add-comp-char");
    addBtn.disabled = comp.characters.length >= maxChars;
    addBtn.textContent = isAnima
      ? (comp.characters.length >= 2 ? "Anima 上限 2 人" : "+ 添加第 2 人")
      : `+ 添加角色 (${comp.characters.length}/11)`;

    // Character cards
    $("comp-char-list").innerHTML = comp.characters.map((ch, idx) => {
      const col = CHAR_COLORS[idx % CHAR_COLORS.length];
      const letter = CHAR_LETTERS[idx] || String(idx + 1);
      const selected = idx === comp.selectedCharIdx;
      return `
        <div class="sub-box" style="${selected ? `border-color:${col};` : ""}">
          <div class="row-between">
            <button type="button" data-sel-char="${idx}" class="row" style="font-size:12px;font-weight:700;">
              <span style="width:12px;height:12px;border-radius:99px;background:${col};display:inline-block;"></span>
              <span>角色 ${letter}</span>
              <span class="pill mono">${gridPosPhrase(ch.x, ch.y, ch.scale)}</span>
            </button>
            <div class="row" style="gap:4px;">
              <select data-cscale="${idx}" style="width:auto;padding:4px 8px;font-size:12px;">
                <option value="close" ${ch.scale === "close" ? "selected" : ""}>前景</option>
                <option value="medium" ${ch.scale === "medium" ? "selected" : ""}>中景</option>
                <option value="far" ${ch.scale === "far" ? "selected" : ""}>远景</option>
              </select>
              <button type="button" data-cshop="${idx}" class="btn btn-sm btn-ghost" style="color:var(--link);">
                ${isAnima ? "+ 挑标签" : "+ 选角色"}
              </button>
              ${comp.characters.length > 1 ? `<button type="button" data-cdel="${idx}" class="btn btn-sm btn-ghost">✕</button>` : ""}
            </div>
          </div>
          <textarea data-cprompt="${idx}" class="auto-grow" rows="2" placeholder="${isAnima ? "该角色的专属外观/服装/动作 tag（如 red hair, twintails, maid dress）" : "该角色的英文外观或从 MOSS 角色商店点选（如 hatsune miku from vocaloid...）"}">${escapeHtml(ch.prompt || "")}</textarea>
        </div>`;
    }).join("");

    document.querySelectorAll("[data-sel-char]").forEach((btn) => {
      btn.onclick = () => { comp.selectedCharIdx = Number(btn.dataset.selChar); renderComposition(); };
    });
    document.querySelectorAll("[data-cscale]").forEach((sel) => {
      sel.onchange = () => { comp.characters[Number(sel.dataset.cscale)].scale = sel.value; renderComposition(); renderCompiledPreview(); };
    });
    document.querySelectorAll("[data-cprompt]").forEach((ta) => {
      ta.onfocus = () => { comp.selectedCharIdx = Number(ta.dataset.cprompt); };
      ta.oninput = () => { comp.characters[Number(ta.dataset.cprompt)].prompt = ta.value; autoGrowTextarea(ta); renderCompiledPreview(); };
    });
    requestAnimationFrame(autoGrowAllPrompts);
    document.querySelectorAll("[data-cdel]").forEach((btn) => {
      btn.onclick = () => {
        comp.characters.splice(Number(btn.dataset.cdel), 1);
        comp.selectedCharIdx = Math.max(0, Math.min(comp.selectedCharIdx, comp.characters.length - 1));
        renderComposition();
        renderCompiledPreview();
      };
    });
    document.querySelectorAll("[data-cshop]").forEach((btn) => {
      btn.onclick = () => {
        const i = Number(btn.dataset.cshop);
        comp.selectedCharIdx = i;
        if (isAnima) {
          state.tagRouting = `char_${i}`;
        } else {
          state.mossTarget = "replace_selected";
        }
        openStorefront();
      };
    });

    // Route selector with empirical pros/cons
    if (isAnima) {
      $("comp-route-heading").textContent = "Anima 构图/双人生成路线（实测推荐说明）：";
      $("comp-route-options").innerHTML = `
        <button type="button" data-croute="spatial" class="route-opt ${comp.route === "spatial" ? "active" : ""}">
          <div class="row-between">
            <span style="font-size:12px;font-weight:700;">① 空间句直出 + 自动防分屏（默认推荐）</span>
            <span class="pill">1× 速度 (~50s)</span>
          </div>
          <span class="text-xs muted">优点：速度快、互动自然、零串色；局限：单次出图不能给左右两人挂不同角色 LoRA（可在成图后点「单人局部重绘」补挂）。</span>
        </button>
        <button type="button" data-croute="regional" class="route-opt ${comp.route === "regional" ? "active" : ""}">
          <div class="row-between">
            <span style="font-size:12px;font-weight:700;">② 区域条件强隔离（进阶可选）</span>
            <span class="pill">1.6× 耗时 (~80s)</span>
          </div>
          <span class="text-xs muted">优点：前 65% 步数按左右区域强隔离防串色（已锁 default 规避 5D 报错）；局限：耗时增加且偶发前后遮挡。</span>
        </button>
        <div class="sub-box text-xs muted">
          <strong>提示：</strong>如需给左右角色各自挂载不同角色 LoRA，推荐先用路线 ① 出构图，再点右侧成图下方的 <strong>「单人局部重绘」</strong>（自动调用 <span class="mono">anima-lllite-inpainting-v2</span>，另一侧 100% 不动）。
        </div>`;
      document.querySelectorAll("[data-croute]").forEach((btn) => {
        btn.onclick = () => { comp.route = btn.dataset.croute; renderComposition(); renderCompiledPreview(); };
      });
    } else {
      comp.route = "spatial";
      $("comp-route-heading").textContent = "MOSS 构图/多人路线（已按实测自动优化）：";
      $("comp-route-options").innerHTML = `
        <div class="route-opt active">
          <div class="row-between">
            <span style="font-size:12px;font-weight:700;">空间句精准编排（MOSS 专属最优路线）</span>
            <span class="pill">1× 速度 · 支持 1~11 人</span>
          </div>
          <span class="text-xs muted">实测 Qwen3.5-9B 空间句单路直出 10/10 零串色；已自动禁用会导致人物拼合畸形的区域混合模式。成图后同样支持「单人局部重绘」微调。</span>
        </div>`;
    }
  }

  function applyCompPreset(id) {
    const p = COMP_PRESETS.find((x) => x.id === id);
    if (!p) return;
    const comp = state.composition;
    comp.preset = p.id;
    const existingPrompts = comp.characters.map((c) => c.prompt || "");
    if (!existingPrompts[0]) {
      existingPrompts[0] = state.workflow === "anima" ? state.animaFields.character : state.mossFields.subject;
    }
    comp.characters = p.chars.map((template, i) => ({
      ...template,
      strength: 1.0,
      prompt: existingPrompts[i] || "",
    }));
    comp.selectedCharIdx = 0;
    if (p.suggestRatio) {
      state.width = p.suggestRatio[0];
      state.height = p.suggestRatio[1];
      renderResolutionAndHires();
    }
    renderComposition();
    renderPromptComposer();
    toast(`已套用构图预设：${p.label}`);
  }

  // -------------------- Anima ControlNet (LLLite) --------------------
  function renderControlNet() {
    const cn = state.controlnet;
    $("cn-toggle").checked = cn.enabled;
    $("cn-body").classList.toggle("hidden", !cn.enabled);
    $("btn-add-cn-unit").classList.toggle("hidden", !cn.enabled || cn.units.length >= 2);

    const active = cn.enabled ? cn.units.filter((u) => u.enabled && u.imageName) : [];
    $("cn-status-badge").textContent = active.length ? active.map((u) => `${u.type.toUpperCase()} ${u.strength.toFixed(2)}`).join(" + ") : (cn.enabled ? "待选参考图" : "未开启");
    $("cn-status-badge").className = active.length ? "pill pill-accent mono" : "pill";
    if (!cn.enabled) return;

    $("cn-units-list").innerHTML = cn.units.map((u, idx) => `
      <div class="sub-box" style="${u.enabled ? "" : "opacity:0.55;"}">
        <div class="row-between">
          <label class="row" style="font-size:12px;font-weight:700;cursor:pointer;">
            <input type="checkbox" data-cn-en="${idx}" ${u.enabled ? "checked" : ""} style="width:15px;height:15px;" />
            <span>控制单元 #${idx + 1}</span>
          </label>
          <div class="row">
            <button type="button" data-cn-pick="${idx}" class="btn btn-sm btn-secondary">上传参考图</button>
            ${cn.units.length > 1 ? `<button type="button" data-cn-rm="${idx}" class="btn btn-sm btn-ghost">✕</button>` : ""}
          </div>
        </div>
        ${u.imageName ? `
          <div class="row" style="align-items:center;gap:10px;">
            <img src="${u.localPreviewUrl}" style="width:68px;height:86px;object-fit:cover;border-radius:8px;border:1px solid var(--border);" />
            ${u.preprocessedUrl ? `<span class="muted">→</span><img src="${u.preprocessedUrl}" style="width:68px;height:86px;object-fit:cover;border-radius:8px;border:1px solid var(--border);" />` : ""}
            <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:5px;">
              <div class="text-xs mono truncate">${escapeHtml(u.imageName)}</div>
              <button type="button" data-cn-prep-run="${idx}" class="btn btn-sm btn-ghost" ${u.preprocessor === "none" ? "disabled" : ""}>预览预处理图</button>
            </div>
          </div>
        ` : `<div class="text-xs muted" style="padding:8px;border:1px dashed var(--border);border-radius:8px;text-align:center;">点击右上角「上传参考图」从 iPad 相册选图</div>`}
        <div class="grid-2">
          <select data-cn-type="${idx}" style="font-size:12px;padding:7px;">
            ${CN_MODELS.map((m) => `<option value="${m.id}" ${u.type === m.id ? "selected" : ""}>${m.label}</option>`).join("")}
          </select>
          <select data-cn-prep="${idx}" style="font-size:12px;padding:7px;">
            ${CN_PREPROCESSORS.map((p) => `<option value="${p.id}" ${u.preprocessor === p.id ? "selected" : ""}>${p.label}</option>`).join("")}
          </select>
        </div>
        <div class="row text-xs">
          <span class="muted" style="width:52px;flex-shrink:0;">强度</span>
          <input type="range" data-cn-str="${idx}" min="0" max="1.5" step="0.05" value="${u.strength}" />
          <span class="mono" style="width:36px;text-align:right;">${u.strength.toFixed(2)}</span>
        </div>
        <div class="grid-2 text-xs">
          <div class="row">
            <span class="muted" style="flex-shrink:0;">介入</span>
            <input type="range" data-cn-start="${idx}" min="0" max="0.9" step="0.05" value="${u.startPercent}" />
            <span class="mono">${Math.round(u.startPercent * 100)}%</span>
          </div>
          <div class="row">
            <span class="muted" style="flex-shrink:0;">终止</span>
            <input type="range" data-cn-end="${idx}" min="0.1" max="1.0" step="0.05" value="${u.endPercent}" />
            <span class="mono">${Math.round(u.endPercent * 100)}%</span>
          </div>
        </div>
      </div>`).join("");

    document.querySelectorAll("[data-cn-en]").forEach((el) => { el.onchange = () => { cn.units[Number(el.dataset.cnEn)].enabled = el.checked; renderControlNet(); }; });
    document.querySelectorAll("[data-cn-rm]").forEach((el) => { el.onclick = () => { cn.units.splice(Number(el.dataset.cnRm), 1); renderControlNet(); }; });
    document.querySelectorAll("[data-cn-pick]").forEach((el) => {
      el.onclick = () => { cn.uploadingUnitIdx = Number(el.dataset.cnPick); $("cn-file-input").click(); };
    });
    document.querySelectorAll("[data-cn-type]").forEach((el) => {
      el.onchange = () => {
        const u = cn.units[Number(el.dataset.cnType)];
        u.type = el.value;
        const m = CN_MODELS.find((x) => x.id === el.value);
        if (m) u.preprocessor = m.defaultPrep;
        u.preprocessedUrl = "";
        renderControlNet();
      };
    });
    document.querySelectorAll("[data-cn-prep]").forEach((el) => {
      el.onchange = () => { cn.units[Number(el.dataset.cnPrep)].preprocessor = el.value; renderControlNet(); };
    });
    document.querySelectorAll("[data-cn-str]").forEach((el) => {
      el.oninput = () => {
        const val = Number(el.value);
        cn.units[Number(el.dataset.cnStr)].strength = val;
        if (el.nextElementSibling) el.nextElementSibling.textContent = val.toFixed(2);
      };
    });
    document.querySelectorAll("[data-cn-start]").forEach((el) => {
      el.oninput = () => {
        const val = Number(el.value);
        cn.units[Number(el.dataset.cnStart)].startPercent = val;
        if (el.nextElementSibling) el.nextElementSibling.textContent = `${Math.round(val * 100)}%`;
      };
    });
    document.querySelectorAll("[data-cn-end]").forEach((el) => {
      el.oninput = () => {
        const val = Number(el.value);
        cn.units[Number(el.dataset.cnEnd)].endPercent = val;
        if (el.nextElementSibling) el.nextElementSibling.textContent = `${Math.round(val * 100)}%`;
      };
    });
    document.querySelectorAll("[data-cn-prep-run]").forEach((el) => {
      el.onclick = async () => {
        const u = cn.units[Number(el.dataset.cnPrepRun)];
        if (!u.imageName || u.preprocessor === "none") return;
        toast("正在调用 ComfyUI 预处理器提取控制图...");
        try {
          const res = await api("/api/preprocess", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ imageName: u.imageName, preprocessor: u.preprocessor }),
          });
          u.preprocessedUrl = res.previewUrl;
          renderControlNet();
          toast("预处理预览图已生成");
        } catch (e) {
          toast(`预处理失败：${e.message}`);
        }
      };
    });
  }

  // -------------------- Resolution, Hires, Sampling, LoRA --------------------
  function renderResolutionAndHires() {
    $("width-slider").value = state.width;
    $("height-slider").value = state.height;
    $("width-val").textContent = state.width;
    $("height-val").textContent = state.height;
    $("mp-badge").textContent = `${state.width} × ${state.height} · ${((state.width * state.height) / 1e6).toFixed(2)} MP`;

    $("ratio-presets").innerHTML = ASPECT_PRESETS.map((p) => {
      const active = state.width === p.w && state.height === p.h;
      return `<button type="button" data-rw="${p.w}" data-rh="${p.h}" class="ratio-card ${active ? "active" : ""}">
        <span class="ratio-rect" style="width:${p.rw}px;height:${p.rh}px;"></span>
        <span>${p.id}</span>
      </button>`;
    }).join("");
    document.querySelectorAll("[data-rw]").forEach((btn) => {
      btn.onclick = () => {
        state.width = Number(btn.dataset.rw);
        state.height = Number(btn.dataset.rh);
        renderResolutionAndHires();
        if (state.composition.enabled) renderComposition();
      };
    });

    const h = state.hires;
    $("hires-toggle").checked = h.enabled;
    $("hires-body").classList.toggle("hidden", !h.enabled);
    const outW = Math.round((state.width * h.scale) / 16) * 16;
    const outH = Math.round((state.height * h.scale) / 16) * 16;
    const outMp = ((outW * outH) / 1e6).toFixed(2);
    $("hires-target-badge").textContent = h.enabled ? `→ ${outW} × ${outH} (${h.scale}×)` : "未开启";
    $("hires-target-badge").className = h.enabled ? "pill pill-accent mono" : "pill mono";
    document.querySelectorAll(".hscale-btn").forEach((btn) => {
      const act = Number(btn.dataset.hscale) === h.scale;
      btn.className = `btn btn-sm hscale-btn mono ${act ? "btn-primary" : "btn-ghost"}`;
    });
    $("hires-upscaler").value = h.upscaler;
    $("hires-denoise-slider").value = h.denoise;
    $("hires-denoise-val").textContent = h.denoise.toFixed(2);
    $("hires-steps-slider").value = h.steps;
    $("hires-steps-val").textContent = h.steps;
    $("hires-tiled-vae").checked = h.tiledVae;
    $("hires-vram-warn").textContent = Number(outMp) > 2.6 ? `${outMp} MP · 显存偏高` : `${outMp} MP · 安全`;
    $("hires-vram-warn").style.color = Number(outMp) > 2.6 ? "var(--warning)" : "var(--muted)";
  }

  function renderSampling() {
    $("steps-slider").value = state.steps;
    $("steps-val").textContent = state.steps;
    $("cfg-slider").value = state.cfg;
    $("cfg-val").textContent = Number(state.cfg).toFixed(1);
    $("sampler-select").value = state.sampler;
    $("scheduler-select").value = state.scheduler;
    $("seed-input").value = state.seed;
    $("last-seed-hint").textContent = `上次: ${state.lastSeed ?? "-"}`;
  }

  function findLoraMeta(file) {
    return (state.boot?.loras || []).find((l) => l.file === file) || { file, title: file, min: -2, max: 2, defaultWeight: 0.75 };
  }

  function renderLoraStack() {
    const enabledCount = state.loras.filter((l) => l.enabled && Number(l.weight) !== 0).length;
    $("lora-count-badge").textContent = `${enabledCount} 已启用`;
    $("sticky-lora-count").textContent = enabledCount;
    const el = $("lora-stack-list");
    if (!state.loras.length) {
      el.innerHTML = `<div class="sub-box text-xs muted" style="text-align:center;">未挂载 LoRA，点右上角「+ 添加 LoRA」选用本机权重</div>`;
      return;
    }
    el.innerHTML = state.loras.map((l, idx) => {
      const m = findLoraMeta(l.file);
      const wStr = (l.weight > 0 ? "+" : "") + Number(l.weight).toFixed(2);
      return `<div class="sub-box" style="${l.enabled ? "" : "opacity:0.5;"}">
        <div class="row-between">
          <label class="row" style="min-width:0;cursor:pointer;">
            <input type="checkbox" data-ltog="${idx}" ${l.enabled ? "checked" : ""} style="width:16px;height:16px;flex-shrink:0;" />
            <div style="min-width:0;">
              <div class="text-xs truncate" style="font-weight:700;">${escapeHtml(m.title)}</div>
              <div class="text-xs mono muted truncate">${escapeHtml(l.file)}</div>
            </div>
          </label>
          <button type="button" data-lrm="${idx}" class="btn btn-sm btn-ghost">✕</button>
        </div>
        <div class="row">
          <button type="button" data-lnudge="${idx}" data-d="-0.05" class="btn btn-sm btn-secondary">−</button>
          <input type="range" data-lsl="${idx}" min="${m.min}" max="${m.max}" step="0.05" value="${l.weight}" />
          <button type="button" data-lnudge="${idx}" data-d="0.05" class="btn btn-sm btn-secondary">+</button>
          <span class="mono text-xs" style="min-width:46px;text-align:right;font-weight:700;${l.weight < 0 ? "color:var(--warning);" : ""}">${wStr}</span>
        </div>
      </div>`;
    }).join("");

    document.querySelectorAll("[data-ltog]").forEach((cb) => {
      cb.onchange = () => { state.loras[Number(cb.dataset.ltog)].enabled = cb.checked; renderLoraStack(); };
    });
    document.querySelectorAll("[data-lrm]").forEach((btn) => {
      btn.onclick = () => { state.loras.splice(Number(btn.dataset.lrm), 1); renderLoraStack(); };
    });
    document.querySelectorAll("[data-lsl]").forEach((sl) => {
      sl.oninput = () => {
        const val = Number(sl.value);
        state.loras[Number(sl.dataset.lsl)].weight = val;
        const readout = sl.parentElement?.querySelector("span.mono");
        if (readout) {
          readout.textContent = (val > 0 ? "+" : "") + val.toFixed(2);
          readout.style.color = val < 0 ? "var(--warning)" : "";
        }
      };
    });
    document.querySelectorAll("[data-lnudge]").forEach((btn) => {
      btn.onclick = () => {
        const i = Number(btn.dataset.lnudge);
        const m = findLoraMeta(state.loras[i].file);
        state.loras[i].weight = Math.max(m.min, Math.min(m.max, +(Number(state.loras[i].weight) + Number(btn.dataset.d)).toFixed(2)));
        renderLoraStack();
      };
    });
  }

  // -------------------- Output Stage & History --------------------
  function renderStage() {
    $("mtab-count").textContent = state.history.length;

    const dateGroups = new Map();
    let favCount = 0;
    for (const h of state.history) {
      if (h.favorite) favCount += 1;
      const dk = formatLocalDateKey(h.createdAt);
      dateGroups.set(dk, (dateGroups.get(dk) || 0) + 1);
    }
    if (
      state.historyDateFilter !== "all" &&
      state.historyDateFilter !== "favorites" &&
      !dateGroups.has(state.historyDateFilter)
    ) {
      state.historyDateFilter = "all";
    }
    const filteredHistory = state.historyDateFilter === "all"
      ? state.history
      : state.historyDateFilter === "favorites"
        ? state.history.filter((h) => Boolean(h.favorite))
        : state.history.filter((h) => formatLocalDateKey(h.createdAt) === state.historyDateFilter);

    $("history-count-label").textContent = state.historyDateFilter === "all"
      ? `${state.history.length} 张${favCount ? ` · 收藏 ${favCount}` : ""}`
      : state.historyDateFilter === "favorites"
        ? `成图收藏 ${filteredHistory.length} 张（永久保留）`
        : `${filteredHistory.length} / ${state.history.length} 张`;

    const cur = state.history.find((h) => h.id === state.activeHistoryId) || filteredHistory[0] || state.history[0];
    if (!cur) {
      $("meta-panel").classList.add("hidden");
      $("btn-download-img").classList.add("hidden");
      $("btn-open-lightbox")?.classList.add("hidden");
      $("history-date-bar").innerHTML = "";
      $("history-strip").innerHTML = `<div class="text-xs muted">暂无出图记录</div>`;
      return;
    }

    const favBtn = $("btn-toggle-hist-fav");
    if (favBtn) {
      const isFav = Boolean(cur.favorite);
      favBtn.textContent = isFav ? "★ 已收藏成图" : "☆ 收藏成图";
      favBtn.classList.toggle("btn-primary", isFav);
      favBtn.classList.toggle("btn-secondary", !isFav);
    }

    if (!state.isGenerating && cur.image?.url) {
      $("live-badge").classList.add("hidden");
      const modePrefix = cur.colorGrade ? "调色成图" : "成图预览";
      $("stage-mode-badge").textContent = state.stripMetadata || cur.metadataStripped ? `${modePrefix} · 已抹除元数据` : modePrefix;
      const baseUrl = cur.image.url.replace(/([&?])strip=1/g, "");
      const sep = baseUrl.includes("?") ? "&" : "?";
      const viewUrl = state.stripMetadata ? `${baseUrl}${sep}strip=1` : baseUrl;
      if (state.lastStageUrl !== viewUrl) {
        $("stage-img").src = viewUrl;
        state.lastStageUrl = viewUrl;
        state.gradeSourceUrl = "";
        state.gradeSourceData = null;
        if (hasActiveGrade()) {
          resetGradeState(false);
        } else if (state.gradeOpen) {
          loadGradeSourceBitmap(viewUrl);
        }
      }
      $("stage-img").classList.remove("hidden");
      $("stage-placeholder").classList.add("hidden");
      $("btn-open-lightbox")?.classList.remove("hidden");
      updateStageGradeVisibility();
      const dl = $("btn-download-img");
      dl.href = `${viewUrl}&download=1`;
      dl.download = cur.image.filename || "forgepad.png";
      dl.classList.remove("hidden");
    }

    $("stage-dim-badge").textContent = `${cur.outW} × ${cur.outH}${cur.hiresEnabled ? ` (Hires ${cur.hiresScale}×)` : ""}`;
    $("stage-time-badge").textContent = cur.elapsed ? (cur.colorGrade ? `后期 · ${cur.elapsed}` : `耗时 ${cur.elapsed}`) : "";

    $("meta-panel").classList.remove("hidden");
    const badges = [
      (cur.workflow || "moss").toUpperCase(),
      (cur.model || "").replace(".safetensors", ""),
      `${cur.width}×${cur.height}${cur.hiresEnabled ? `→${cur.outW}×${cur.outH}` : ""}`,
      `Steps ${cur.steps}`,
      `CFG ${Number(cur.cfg).toFixed(1)}`,
      `${cur.sampler}/${cur.scheduler}`,
      `Seed ${cur.seed}`,
    ];
    if (cur.controlnet?.length) badges.push(`CN: ${cur.controlnet.join("+")}`);
    if (cur.colorGrade) badges.push("已调色");
    if (cur.favorite) badges.push("★ 成图收藏");
    $("meta-badges").innerHTML = badges.filter(Boolean).map((b) => `<span class="pill">${escapeHtml(b)}</span>`).join("");

    const gradeEl = $("meta-grade");
    if (gradeEl) {
      const gSummary = formatGradeSummary(cur.colorGrade);
      if (gSummary) {
        gradeEl.textContent = `调色参数：${gSummary}${cur.gradedFrom ? `（源图 ${cur.gradedFrom}）` : ""}`;
        gradeEl.classList.remove("hidden");
      } else {
        gradeEl.textContent = "";
        gradeEl.classList.add("hidden");
      }
    }

    $("meta-prompt").textContent = `Prompt: ${cur.prompt}`;
    const lStr = (cur.loras || []).map((l) => `${l.file.replace(".safetensors", "")}(${Number(l.weight).toFixed(2)})`).join(" · ");
    $("meta-loras").textContent = `LoRAs: ${lStr || "无"}`;

    const histKey = `${state.historyDateFilter}|${cur.id}|${favCount}|` + filteredHistory.map((h) => `${h.id}:${h.favorite ? 1 : 0}`).join(",");
    if (state.lastHistRenderKey !== histKey) {
      state.lastHistRenderKey = histKey;
      const dateEntries = Array.from(dateGroups.entries()).sort((a, b) => b[0].localeCompare(a[0]));
      const dateBar = $("history-date-bar");
      if (dateBar) {
        const pills = [
          `<button type="button" data-hdate="all" class="date-pill ${state.historyDateFilter === "all" ? "active" : ""}">全部 (${state.history.length})</button>`,
          `<button type="button" data-hdate="favorites" class="date-pill ${state.historyDateFilter === "favorites" ? "active" : ""}">★ 成图收藏 (${favCount})</button>`,
          ...dateEntries.map(([dk, cnt]) => `<button type="button" data-hdate="${escapeAttr(dk)}" class="date-pill ${state.historyDateFilter === dk ? "active" : ""}">${escapeHtml(formatDatePillLabel(dk))} (${cnt})</button>`),
        ];
        dateBar.innerHTML = pills.join("");
        dateBar.querySelectorAll("[data-hdate]").forEach((btn) => {
          btn.onclick = () => {
            state.historyDateFilter = btn.dataset.hdate;
            state.lastHistRenderKey = "";
            renderStage();
          };
        });
      }

      $("history-strip").innerHTML = filteredHistory.map((h) => {
        const rawUrl = (h.image?.url || "").replace(/([&?])strip=1/g, "");
        const thumbUrl = rawUrl ? `${rawUrl}${rawUrl.includes("?") ? "&" : "?"}thumb=220` : "";
        const tagSuffix = h.colorGrade ? "·调色" : (h.hiresEnabled ? "·HD" : "");
        return `<button type="button" data-hid="${h.id}" class="hist-thumb ${h.id === cur.id ? "active" : ""}">
          ${h.favorite ? `<span class="hist-fav-badge">★</span>` : ""}
          <img src="${thumbUrl}" loading="lazy" decoding="async" alt="" />
          <div class="text-xs mono truncate" style="margin-top:4px;">${(h.workflow || "moss").toUpperCase()}${tagSuffix}</div>
          <div class="text-xs mono muted truncate">#${String(h.seed).slice(-5)}</div>
        </button>`;
      }).join("") || `<div class="text-xs muted">${state.historyDateFilter === "favorites" ? "暂无收藏的成图，点预览下方「☆ 收藏成图」即可永久保存" : "该日期下暂无记录"}</div>`;
      document.querySelectorAll("[data-hid]").forEach((btn) => {
        btn.onclick = () => { state.activeHistoryId = btn.dataset.hid; renderStage(); };
      });
    }
  }

  function setGenerating(flag) {
    state.isGenerating = flag;
    $("btn-generate").disabled = flag;
    $("btn-generate").textContent = flag ? "抽卡推理中..." : "生成 1 张图像";
    $("btn-generate-sticky").disabled = flag;
    $("btn-generate-sticky").textContent = flag ? "推理中..." : "生成 1 张图像";
    $("btn-interrupt").classList.toggle("hidden", !flag);
    $("progress-box").classList.toggle("hidden", !flag);
    if (!flag) {
      $("progress-bar").style.width = "0%";
      $("live-badge").classList.add("hidden");
    } else {
      $("stage-grade-canvas")?.classList.add("hidden");
    }
    updateStatus("connected");
  }

  async function runGenerate() {
    if (state.isGenerating) return;
    if (window.innerWidth <= 600) switchMobileTab("result");

    const payload = {
      clientId: CLIENT_ID,
      workflow: state.workflow,
      promptMode: state.promptMode,
      animaCheckpoint: state.animaCheckpoint,
      mossTurbo: state.mossTurbo,
      fields: getFields(),
      rawPrompt: state.rawPrompt,
      negative: state.neg,
      width: state.width,
      height: state.height,
      steps: state.steps,
      cfg: state.cfg,
      sampler: state.sampler,
      scheduler: state.scheduler,
      seed: state.seed,
      loras: state.loras,
      hires: state.hires,
      controlnet: state.controlnet,
      composition: state.composition,
      stripMetadata: state.stripMetadata,
    };

    setGenerating(true);
    $("progress-phase").textContent = "已提交至 ComfyUI，等待采样...";
    $("progress-step-text").textContent = "0%";
    try {
      const res = await api("/api/generate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      state.activePromptId = res.promptId;
      state.lastSeed = res.meta.seed;
      renderSampling();
      // Fallback poller in case WebSocket drops briefly on iPad Safari backgrounding
      pollCompletionFallback(res.promptId);
    } catch (e) {
      setGenerating(false);
      toast(`提交失败：${e.message}`);
    }
  }

  function pollCompletionFallback(pid) {
    const iv = setInterval(async () => {
      if (state.activePromptId !== pid) { clearInterval(iv); return; }
      try {
        const res = await api(`/api/history/${pid}`);
        if (res.ready) {
          clearInterval(iv);
          await finalizePrompt(pid);
        }
      } catch { /* ignore */ }
    }, 3000);
  }

  // -------------------- Storefront A: Anima Tag Market (Fast Paginated & Collapsible) --------------------
  async function openStorefront() {
    state.activeView = "shop";
    renderViewSwitch();
    if (state.workflow === "anima") {
      if (!state.tagLoaded) {
        try {
          const data = await api("/api/tags/categories?lite=1");
          state.tagCategories = data.categories || [];
          state.tagStats = data.stats || null;
          state.tagLoaded = true;
          updateAnimaTagStatsBadge();
          if (state.tagCategories.length) {
            state.tagAisle = state.tagCategories[0].id;
            state.tagSubcat = state.tagCategories[0].subcats?.[0]?.id || "all";
          }
        } catch (e) {
          toast(`加载标签库失败：${e.message}`);
          return;
        }
      }
      renderAnimaTagChrome();
      await loadAnimaTagPage(false);
    } else {
      if (state.promptMode === "raw" && !state.composition.enabled) {
        state.mossTarget = "raw_append";
      }
      await loadMossCatalogIfNeeded();
    }
  }

  function getAnimaTagTargetList(slotKey) {
    if (slotKey === "neg") return state.neg;
    if (slotKey.startsWith("char_")) {
      const idx = Number(slotKey.split("_")[1]);
      return state.composition.characters[idx]?.prompt || "";
    }
    return state.animaFields[slotKey] || "";
  }

  function setAnimaTagTargetList(slotKey, val) {
    if (slotKey === "neg") {
      state.neg = val;
      state.negOpen = true;
    } else if (slotKey.startsWith("char_")) {
      const idx = Number(slotKey.split("_")[1]);
      if (state.composition.characters[idx]) {
        state.composition.characters[idx].prompt = val;
      }
    } else {
      state.animaFields[slotKey] = val;
      state.promptMode = "structured";
    }
    renderPromptComposer();
    if (state.composition.enabled) renderComposition();
  }

  function formatAnimaTag(en) {
    return state.tagConvertSpaces ? en.replace(/_/g, " ") : en;
  }

  function getAllSelectedAnimaTagsSet() {
    const s = new Set();
    Object.values(state.animaFields).forEach((v) => v.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean).forEach((x) => s.add(x)));
    state.neg.split(",").map((x) => x.trim().toLowerCase()).filter(Boolean).forEach((x) => s.add(x));
    state.composition.characters.forEach((c) => (c.prompt || "").split(",").map((x) => x.trim().toLowerCase()).filter(Boolean).forEach((x) => s.add(x)));
    return s;
  }

  function toggleAnimaShopTag(en, routeFallback, cardEl = null) {
    const slot = state.tagRouting === "auto" ? (routeFallback || "character") : state.tagRouting;
    const tag = formatAnimaTag(en);
    const cur = getAnimaTagTargetList(slot);
    const arr = cur.split(",").map((x) => x.trim()).filter(Boolean);
    const idx = arr.findIndex((x) => x.toLowerCase() === tag.toLowerCase());
    let nowPicked = false;
    if (idx >= 0) {
      arr.splice(idx, 1);
      toast(`已移除：${tag}`);
    } else {
      arr.push(tag);
      nowPicked = true;
      toast(`已加入：${tag}`);
    }
    setAnimaTagTargetList(slot, arr.join(", "));
    // In-place 0ms visual toggle — zero full grid re-render!
    if (cardEl) {
      cardEl.classList.toggle("picked", nowPicked);
      const stSpan = cardEl.querySelector(".tag-state-lbl");
      if (stSpan) stSpan.textContent = nowPicked ? "✓ 已选" : "+ 加入";
    }
    renderAnimaTagCart();
  }

  function renderAnimaRoutingPills() {
    const slotOptions = [
      ["auto", "智能归栏"],
      ["quality", "1. 画质人数"],
      ["character", "2. 角色外观"],
      ["scene", "3. 动作场景"],
      ["style", "4. 画风补充"],
      ...(state.composition.enabled ? state.composition.characters.map((_, i) => [`char_${i}`, `角色 ${CHAR_LETTERS[i]}`]) : []),
      ["neg", "负向词"],
    ];
    $("tag-routing-pills").innerHTML = slotOptions.map(([k, lbl]) => `
      <button type="button" data-troute="${k}" class="btn btn-sm ${state.tagRouting === k ? "btn-primary" : "btn-ghost"}">${lbl}</button>
    `).join("");
    document.querySelectorAll("[data-troute]").forEach((btn) => {
      btn.onclick = () => {
        state.tagRouting = btn.dataset.troute;
        renderAnimaRoutingPills();
        const cat = state.tagCategories.find((c) => c.id === state.tagAisle);
        $("tag-aisle-route-badge").textContent = state.tagRouting === "auto" ? `智能归栏 → ${cat?.route || "character"}` : `写入 → ${state.tagRouting}`;
      };
    });
  }

  function renderAnimaSubcats() {
    const subWrap = $("tag-subcat-pills");
    if (state.tagSearch.trim() || state.tagAisle === "favorites") {
      subWrap.classList.add("hidden");
      subWrap.innerHTML = "";
      return;
    }
    const cat = state.tagCategories.find((c) => c.id === state.tagAisle) || state.tagCategories[0];
    if (!cat || !cat.subcats?.length) {
      subWrap.classList.add("hidden");
      return;
    }
    subWrap.classList.remove("hidden");

    const COLLAPSE_LIMIT = 8;
    const allSubs = cat.subcats;
    let visibleSubs = state.tagShowAllSubcats ? allSubs : allSubs.slice(0, COLLAPSE_LIMIT);
    // Keep currently active subcategory visible even when collapsed
    if (!state.tagShowAllSubcats && state.tagSubcat && state.tagSubcat !== "all") {
      if (!visibleSubs.some((s) => s.id === state.tagSubcat)) {
        const activeSub = allSubs.find((s) => s.id === state.tagSubcat);
        if (activeSub) visibleSubs = [...visibleSubs, activeSub];
      }
    }

    const needToggle = allSubs.length > COLLAPSE_LIMIT;
    const chipsHtml = visibleSubs.map((s) => `
      <button type="button" data-tsub="${s.id}" class="subcat-chip ${state.tagSubcat === s.id ? "active" : ""}">
        <span>${escapeHtml(s.name)}</span>
        <span class="mono" style="opacity:0.7;">${s.count}</span>
      </button>
    `).join("");

    const allPill = `<button type="button" data-tsub="all" class="subcat-chip ${state.tagSubcat === "all" ? "active" : ""}">全部 (${cat.totalTags})</button>`;
    const toggleBtn = needToggle
      ? `<button type="button" id="btn-toggle-subcats" class="subcat-chip subcat-toggle">${state.tagShowAllSubcats ? "收起二级分类 ▴" : `展开全部 ${allSubs.length} 个二级分类 ▾`}</button>`
      : "";

    subWrap.innerHTML = chipsHtml + allPill + toggleBtn;

    subWrap.querySelectorAll("[data-tsub]").forEach((btn) => {
      btn.onclick = () => {
        state.tagSubcat = btn.dataset.tsub;
        renderAnimaSubcats();
        loadAnimaTagPage(false);
      };
    });
    const tBtn = $("btn-toggle-subcats");
    if (tBtn) {
      tBtn.onclick = () => {
        state.tagShowAllSubcats = !state.tagShowAllSubcats;
        renderAnimaSubcats();
      };
    }
  }

  function renderAnimaTagChrome() {
    renderAnimaRoutingPills();
    const sideItems = [
      { id: "favorites", name: "★ 我的收藏", totalTags: state.favoriteTags.length },
      ...state.tagCategories,
    ];
    $("tag-shop-sidebar").innerHTML = sideItems.map((c) => `
      <button type="button" data-taisle="${c.id}" class="aisle-btn ${!state.tagSearch && state.tagAisle === c.id ? "active" : ""}">
        <span class="truncate">${escapeHtml(c.name)}</span>
        <span class="mono" style="opacity:0.75;">${c.totalTags}</span>
      </button>`).join("");
    document.querySelectorAll("[data-taisle]").forEach((btn) => {
      btn.onclick = () => {
        state.tagAisle = btn.dataset.taisle;
        const cat = state.tagCategories.find((c) => c.id === state.tagAisle);
        state.tagSubcat = cat?.subcats?.[0]?.id || "all";
        state.tagSearch = "";
        $("tag-search-input").value = "";
        renderAnimaTagChrome();
        loadAnimaTagPage(false);
      };
    });
    renderAnimaSubcats();
    renderAnimaTagCart();
  }

  function updateAnimaTagStatsBadge() {
    const badge = $("tag-db-stats-badge");
    if (!badge) return;
    const s = state.tagStats;
    if (!s) {
      badge.textContent = "本地词库";
      return;
    }
    const label = s.supermarketLoaded ? "全量词库" : "基础词库";
    badge.textContent = `${label} · ${s.categoriesCount} 类 · ${(s.uniqueZhTags || 0).toLocaleString()} 中文词条`;
  }

  async function syncAnimaTagDb() {
    if (state.tagSyncing) return;
    state.tagSyncing = true;
    const btn = $("btn-sync-tag-db");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "同步中(约20-35s)...";
    }
    toast("正在拉取并编译全量 Danbooru 中文词库（10万+ 词条），请稍候...");
    try {
      const res = await api("/api/tags/sync", { method: "POST", timeoutMs: 120000 });
      state.tagCategories = res.categories || [];
      state.tagStats = res.stats || null;
      state.tagLoaded = true;
      updateAnimaTagStatsBadge();
      if (state.tagCategories.length) {
        state.tagAisle = state.tagCategories[0].id;
        state.tagSubcat = state.tagCategories[0].subcats?.[0]?.id || "all";
      }
      renderAnimaTagChrome();
      await loadAnimaTagPage(false);
      toast(`全量词库已更新：${(res.stats?.uniqueZhTags || 0).toLocaleString()} 中文词条 / ${res.stats?.categoriesCount || 0} 大类`);
    } catch (e) {
      toast(`词库同步失败：${e.message}`);
    } finally {
      state.tagSyncing = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = "拉取 / 更新全量词库";
      }
    }
  }

  function makeTagCardHtml(t, selectedSet, favSet) {
    const disp = formatAnimaTag(t.en);
    const picked = selectedSet.has(disp.toLowerCase());
    const starred = favSet.has(t.en);
    const noteHtml = t.note
      ? `<div class="text-xs muted truncate" style="margin-top:2px;font-size:11px;" title="${escapeAttr(t.note)}">${escapeHtml(t.note)}</div>`
      : "";
    const metaParts = [t.source || t.subName || "", t.count || ""].filter(Boolean);
    return `<div class="tag-card ${picked ? "picked" : ""}" data-card-en="${escapeAttr(t.en)}"${t.note ? ` title="${escapeAttr(t.note)}"` : ""}>
      <button type="button" data-tpick="${escapeAttr(t.en)}" data-tfb="${t.route || "character"}" style="text-align:left;padding-right:24px;">
        <div class="text-xs truncate" style="font-weight:700;">${escapeHtml(t.zh)}</div>
        <div class="text-xs mono truncate" style="opacity:0.82;margin-top:2px;">${escapeHtml(disp)}</div>
        ${noteHtml}
      </button>
      <button type="button" data-tstar="${escapeAttr(t.en)}" class="star-btn ${starred ? "starred" : ""}">${starred ? "★" : "☆"}</button>
      <div class="row-between text-xs" style="opacity:0.72;">
        <span class="mono truncate">${escapeHtml(metaParts.join(" · "))}</span>
        <span class="tag-state-lbl">${picked ? "✓ 已选" : "+ 加入"}</span>
      </div>
    </div>`;
  }

  async function loadAnimaTagPage(append = false) {
    if (state.tagSearch.trim()) {
      renderAnimaTagGrid(state.tagSearchHits, `检索结果 (${state.tagSearchHits.length})`, false, false);
      $("tag-aisle-title").textContent = `全库检索：“${state.tagSearch.trim()}”`;
      const s = state.tagStats;
      const scopeDesc = s
        ? `${(s.uniqueZhTags || 0).toLocaleString()} 条精校中文词条 + ${(s.danbooruCount || 0).toLocaleString()} 条 Danbooru 索引`
        : "全量中英词库";
      $("tag-aisle-sub").textContent = `已从 ${scopeDesc} 匹配 ${state.tagSearchHits.length} 项（支持中文俗称与别名）`;
      return;
    }

    const offset = append ? state.tagItemsOffset : 0;
    const qs = new URLSearchParams({
      cat: state.tagAisle,
      subcat: state.tagSubcat || "all",
      offset: String(offset),
      limit: "60",
    });
    try {
      const res = await api(`/api/tags/items?${qs.toString()}`);
      const items = res.items || [];
      state.tagItems = append ? [...state.tagItems, ...items] : items;
      state.tagItemsTotal = res.total || state.tagItems.length;
      state.tagItemsOffset = offset + items.length;
      state.tagHasMore = Boolean(res.hasMore);
      state.tagCurrentSubName = res.subName || "";

      if (state.tagAisle === "favorites") {
        $("tag-aisle-title").textContent = "★ 我的常逛收藏夹";
        $("tag-aisle-sub").textContent = `共 ${state.tagItemsTotal} 个已收藏标签`;
        $("tag-aisle-route-badge").textContent = `写入 → ${state.tagRouting}`;
      } else {
        const cat = state.tagCategories.find((c) => c.id === state.tagAisle);
        $("tag-aisle-title").textContent = `${res.catName || cat?.name || ""} · ${res.subName || ""}`;
        $("tag-aisle-sub").textContent = `当前货架 ${state.tagItems.length} / ${state.tagItemsTotal} 项（按需分页加载，零卡顿）`;
        $("tag-aisle-route-badge").textContent = state.tagRouting === "auto" ? `智能归栏 → ${res.route || cat?.route || "character"}` : `写入 → ${state.tagRouting}`;
      }

      renderAnimaTagGrid(items, res.subName || "标签列表", append, state.tagHasMore);
    } catch (e) {
      toast(`加载标签失败：${e.message}`);
    }
  }

  function renderAnimaTagGrid(items, headerName, append, hasMore) {
    const selectedSet = getAllSelectedAnimaTagsSet();
    const favSet = new Set(state.favoriteTags);
    const cardsHtml = items.map((t) => makeTagCardHtml(t, selectedSet, favSet)).join("");
    const shelvesEl = $("tag-shelves");

    if (append) {
      const grid = shelvesEl.querySelector(".tag-grid");
      if (grid) {
        grid.insertAdjacentHTML("beforeend", cardsHtml);
      }
    } else {
      shelvesEl.innerHTML = items.length
        ? `<div class="tag-grid">${cardsHtml}</div>`
        : `<div class="muted text-sm" style="text-align:center;padding:32px;">当前分类下暂无标签</div>`;
    }

    const moreWrap = $("tag-load-more-wrap");
    const moreBtn = $("btn-tag-load-more");
    if (hasMore) {
      moreWrap.classList.remove("hidden");
      moreBtn.textContent = `加载更多（已显示 ${state.tagItems.length} / ${state.tagItemsTotal}）`;
    } else {
      moreWrap.classList.add("hidden");
    }
  }

  function renderAnimaTagCart() {
    const allChips = [];
    ["quality", "character", "scene", "style"].forEach((k) => {
      (state.animaFields[k] || "").split(",").map((x) => x.trim()).filter(Boolean).forEach((t) => allChips.push([k, t]));
    });
    $("tag-cart-summary").textContent = `正向已选 ${allChips.length} 个标签 · 负向 ${state.neg.split(",").filter((x) => x.trim()).length} 个`;
    $("tag-cart-chips").innerHTML = allChips.map(([slot, t]) => `
      <button type="button" data-crm-slot="${slot}" data-crm-tag="${escapeAttr(t)}" class="btn btn-sm btn-ghost mono" style="flex-shrink:0;">
        ${escapeHtml(t)} ×
      </button>`).join("");
  }

  function renderAnimaTagShop() {
    renderAnimaTagChrome();
    loadAnimaTagPage(false);
  }

  // -------------------- Storefront B: MOSS Character Catalog (34,249 · Fast 24/page) --------------------
  function applyMossSummaryUI(summary) {
    state.mossSummary = summary;
    $("moss-char-gender").innerHTML = `<option value="all">全部性别</option>` + (summary.genders || []).map((g) => `<option value="${escapeAttr(g)}">${escapeHtml(g)}</option>`).join("");
    $("moss-char-hair").innerHTML = `<option value="all">全部发色</option>` + (summary.hairColors || []).map((h) => `<option value="${escapeAttr(h)}">${escapeHtml(h)}</option>`).join("");
    $("moss-catalog-total-badge").textContent = summary.available
      ? `角色 ${summary.totalCharacters.toLocaleString()} · 画风 ${summary.totalStyles}`
      : "尚未拉取本地角色库";
  }

  async function syncMossCatalog(isAuto = false) {
    if (state.mossSyncing) return;
    state.mossSyncing = true;
    const btn = $("btn-sync-moss-catalog");
    if (btn) {
      btn.disabled = true;
      btn.textContent = "拉取中...";
    }
    if (isAuto) {
      $("moss-aisle-title").textContent = "正在首次自动拉取 MOSS 角色库...";
      $("moss-char-grid").innerHTML = `<div class="muted text-sm" style="grid-column:1/-1;text-align:center;padding:42px;">正在从 Hugging Face / 国内镜像自动下载约 7 MB 角色索引并建库，预计耗时 5–15 秒，请稍候...</div>`;
    } else {
      toast("正在拉取最新 MOSS 角色库（约 7 MB）...");
    }
    try {
      const res = await api("/api/moss-catalog/sync", { method: "POST" });
      applyMossSummaryUI(res.summary);
      state.mossPage = 1;
      await fetchMossBrowsePage();
      toast(`角色库已更新：${res.summary.totalCharacters.toLocaleString()} 角色（来源 ${res.source}）`);
    } catch (e) {
      toast(`自动拉取失败：${e.message}`);
      if (!state.mossSummary?.available) {
        $("moss-aisle-title").textContent = "角色库拉取失败";
        $("moss-char-grid").innerHTML = `<div class="muted text-sm" style="grid-column:1/-1;text-align:center;padding:36px;">拉取失败：${escapeHtml(e.message)}。请检查网络后点击右上角「拉取 / 更新角色库」重试。</div>`;
      }
    } finally {
      state.mossSyncing = false;
      if (btn) {
        btn.disabled = false;
        btn.textContent = "拉取 / 更新角色库";
      }
    }
  }

  async function loadMossCatalogIfNeeded() {
    if (!state.mossSummary || !state.mossSummary.available) {
      try {
        const sum = await api("/api/moss-catalog/summary");
        applyMossSummaryUI(sum);
        if (!sum.available) {
          await syncMossCatalog(true);
          return;
        }
      } catch (e) {
        toast(`加载 MOSS 角色库失败：${e.message}`);
        return;
      }
    }
    await fetchMossBrowsePage();
  }

  async function fetchMossBrowsePage() {
    const qs = new URLSearchParams({
      page: String(state.mossPage),
      limit: "24",
      q: state.mossSearch.trim(),
      gender: state.mossGender,
      hair: state.mossHair,
      kind: state.mossAisle === "styles" ? "style" : (state.mossAisle === "favorites" ? "all" : "character"),
      copyright: (state.mossAisle !== "all" && state.mossAisle !== "favorites" && state.mossAisle !== "styles") ? state.mossAisle : "all",
      favoritesOnly: state.mossAisle === "favorites" ? "1" : "0",
    });
    try {
      const res = await api(`/api/moss-catalog/browse?${qs.toString()}`);
      state.mossTotal = res.total || 0;
      state.mossItems = res.items || [];
      renderMossCharShop();
    } catch (e) {
      toast(`检索失败：${e.message}`);
    }
  }

  function renderMossTargetPills() {
    const targetOpts = [
      ["raw_append", "追加到合并文本"],
      ["add_comp", "新增多人构图角色"],
      ["subject", "替换单人主体栏"],
      ["replace_selected", `替换当前构图角色 ${CHAR_LETTERS[state.composition.selectedCharIdx] || "A"}`],
    ];
    $("moss-target-pills").innerHTML = targetOpts.map(([k, lbl]) => `
      <button type="button" data-mtgt="${k}" class="btn btn-sm ${state.mossTarget === k ? "btn-primary" : "btn-ghost"}">${lbl}</button>
    `).join("");
    document.querySelectorAll("[data-mtgt]").forEach((btn) => {
      btn.onclick = () => { state.mossTarget = btn.dataset.mtgt; renderMossTargetPills(); };
    });

    const densityWrap = $("moss-density-pills");
    if (densityWrap) {
      const densityOpts = [
        ["minimal", "极简 (仅名字)"],
        ["light", "轻量 (推荐)"],
        ["full", "完整 (原版全量)"],
      ];
      densityWrap.innerHTML = densityOpts.map(([k, lbl]) => `
        <button type="button" data-mdens="${k}" class="btn btn-sm ${state.mossDensity === k ? "btn-primary" : "btn-ghost"}">${lbl}</button>
      `).join("");
      densityWrap.querySelectorAll("[data-mdens]").forEach((btn) => {
        btn.onclick = () => {
          state.mossDensity = btn.dataset.mdens;
          safeStorageSet("forgepad_moss_density", state.mossDensity);
          renderMossTargetPills();
        };
      });
    }
  }

  function renderMossCharShop() {
    renderMossTargetPills();

    const series = state.mossSummary?.topSeries || [];
    const side = [
      { id: "favorites", name: "★ 我的收藏", count: state.mossFavorites.length },
      { id: "all", name: "全部热门角色", count: state.mossSummary?.totalCharacters || 0 },
      { id: "styles", name: "MOSS 内置画风", count: state.mossSummary?.totalStyles || 0 },
      ...series.map((s) => ({ id: s.name, name: s.name, count: s.count })),
    ];
    $("moss-shop-sidebar").innerHTML = side.map((s) => `
      <button type="button" data-maisle="${escapeAttr(s.id)}" class="aisle-btn ${state.mossAisle === s.id ? "active" : ""}">
        <span class="truncate">${escapeHtml(s.name)}</span>
        <span class="mono" style="opacity:0.75;">${s.count}</span>
      </button>`).join("");
    document.querySelectorAll("[data-maisle]").forEach((btn) => {
      btn.onclick = () => {
        state.mossAisle = btn.dataset.maisle;
        state.mossPage = 1;
        fetchMossBrowsePage();
      };
    });

    const maxPage = Math.max(1, Math.ceil(state.mossTotal / 24));
    $("moss-aisle-title").textContent = state.mossSearch.trim()
      ? `检索：“${state.mossSearch.trim()}” (${state.mossTotal.toLocaleString()} 条)`
      : `${state.mossAisle === "all" ? "全部热门角色" : state.mossAisle === "favorites" ? "★ 我的收藏角色" : state.mossAisle === "styles" ? "MOSS 已知画风" : state.mossAisle} (${state.mossTotal.toLocaleString()} 条)`;
    $("moss-page-info").textContent = `${state.mossPage} / ${maxPage}`;
    $("moss-page-prev").disabled = state.mossPage <= 1;
    $("moss-page-next").disabled = state.mossPage >= maxPage;

    const favSet = new Set(state.mossFavorites);
    $("moss-char-grid").innerHTML = state.mossItems.length ? state.mossItems.map((it) => {
      const starred = favSet.has(it.id);
      const thumbSrc = it.thumb ? `/api/moss-catalog/thumb?path=${encodeURIComponent(it.thumb)}` : "";
      const traits = [...(it.hair || []), ...(it.eyes || [])].slice(0, 3).join(" · ");
      return `<div class="char-card">
        <div class="char-thumb-box">
          ${thumbSrc ? `<img src="${thumbSrc}" loading="lazy" decoding="async" alt="${escapeAttr(it.name)}" onerror="this.style.display='none'" />` : `<span class="text-xs muted">无缩略图</span>`}
          <button type="button" data-mstar="${escapeAttr(it.id)}" class="star-btn ${starred ? "starred" : ""}" style="background:rgba(0,0,0,0.52);color:${starred ? "var(--warning)" : "#fff"};">${starred ? "★" : "☆"}</button>
        </div>
        <div class="char-card-body">
          <div style="font-weight:700;font-size:13px;" class="truncate">${escapeHtml(it.name)}</div>
          <div class="text-xs muted truncate">${escapeHtml(it.copyright)}</div>
          ${traits ? `<div class="text-xs muted truncate">${escapeHtml(traits)}</div>` : ""}
          <div class="row-between" style="margin-top:auto;padding-top:6px;gap:4px;">
            <span class="text-xs mono muted">${it.sourceCount ? `${(it.sourceCount / 1000).toFixed(1)}k` : it.kind}</span>
            <div class="row" style="gap:4px;">
              <button type="button" data-mcopy="${escapeAttr(it.id)}" class="btn btn-sm btn-ghost">复制</button>
              <button type="button" data-madd="${escapeAttr(it.id)}" class="btn btn-sm btn-primary">+ 加入</button>
            </div>
          </div>
        </div>
      </div>`;
    }).join("") : `<div class="muted text-sm" style="grid-column:1/-1;text-align:center;padding:36px;">没有找到匹配的角色或画风</div>`;
  }

  // -------------------- Modals: LoRA Picker, Presets, Repaint --------------------
  function renderLoraModal() {
    const allLoras = state.boot?.loras || [];
    const wfLoras = allLoras.filter((l) => l.family === state.workflow);
    const cats = [
      ["recommended", `${state.workflow === "moss" ? "MOSS 推荐" : "Anima 推荐"} (${wfLoras.length})`],
      ["character", `角色 (${wfLoras.filter((l) => l.category === "character").length})`],
      ["style", `画风 (${wfLoras.filter((l) => l.category === "style").length})`],
      ["slider", `滑块 (${wfLoras.filter((l) => l.category === "slider").length})`],
      ["all", `全部本地 (${allLoras.length})`],
    ];
    $("lora-filter-tabs").innerHTML = cats.map(([k, lbl]) => `
      <button type="button" data-lcat="${k}" class="btn btn-sm ${state.loraCat === k ? "btn-primary" : "btn-ghost"}">${lbl}</button>
    `).join("");
    document.querySelectorAll("[data-lcat]").forEach((btn) => {
      btn.onclick = () => { state.loraCat = btn.dataset.lcat; renderLoraModal(); };
    });

    const q = state.loraSearch.trim().toLowerCase();
    const list = allLoras.filter((l) => {
      if (q) {
        return (
          l.title.toLowerCase().includes(q) ||
          l.file.toLowerCase().includes(q) ||
          (l.note || "").toLowerCase().includes(q) ||
          (l.triggers || []).some((t) => t.toLowerCase().includes(q))
        );
      }
      if (state.loraCat === "recommended" && l.family !== state.workflow) return false;
      if (["character", "style", "slider"].includes(state.loraCat) && (l.category !== state.loraCat || l.family !== state.workflow)) return false;
      return true;
    });

    const mounted = new Set(state.loras.map((x) => x.file));
    $("lora-catalog-grid").innerHTML = list.map((l) => {
      const isM = mounted.has(l.file);
      return `<div class="lora-card">
        ${l.previewUrl ? `<img src="${l.previewUrl}&thumb=280" class="lora-thumb" loading="lazy" decoding="async" alt="" />` : ""}
        <div style="padding:10px;display:flex;flex-direction:column;gap:6px;flex:1;">
          <div class="row-between">
            <span class="text-sm truncate" style="font-weight:700;">${escapeHtml(l.title)}</span>
            <span class="pill mono">${l.family.toUpperCase()}</span>
          </div>
          <div class="text-xs mono muted truncate">${escapeHtml(l.file)}</div>
          ${l.note ? `<div class="text-xs muted">${escapeHtml(l.note)}</div>` : ""}
          ${l.triggers?.length ? `<div class="row-wrap">${l.triggers.map((t) => `<button type="button" data-ltrig="${escapeAttr(t)}" class="btn btn-sm btn-ghost" style="color:var(--link);">+ ${escapeHtml(t)}</button>`).join("")}</div>` : ""}
          <div class="row-between" style="margin-top:auto;padding-top:6px;">
            <span class="text-xs mono muted">推荐 ${l.defaultWeight > 0 ? "+" : ""}${l.defaultWeight}</span>
            <button type="button" data-lmount="${escapeAttr(l.file)}" class="btn btn-sm ${isM ? "btn-secondary" : "btn-primary"}">${isM ? "已挂载 (移除)" : "+ 挂载"}</button>
          </div>
        </div>
      </div>`;
    }).join("") || `<div class="muted text-xs" style="grid-column:1/-1;text-align:center;padding:24px;">无匹配 LoRA</div>`;

    document.querySelectorAll("[data-lmount]").forEach((btn) => {
      btn.onclick = () => {
        const f = btn.dataset.lmount;
        const i = state.loras.findIndex((x) => x.file === f);
        if (i >= 0) state.loras.splice(i, 1);
        else {
          const m = findLoraMeta(f);
          state.loras.push({ file: f, weight: m.defaultWeight, enabled: true });
        }
        renderLoraStack();
        renderLoraModal();
      };
    });
    document.querySelectorAll("[data-ltrig]").forEach((btn) => {
      btn.onclick = () => {
        const t = btn.dataset.ltrig;
        const key = state.workflow === "anima" ? "character" : "subject";
        const obj = getFields();
        obj[key] = obj[key].trim() ? `${obj[key].trim()}, ${t}` : t;
        renderPromptComposer();
        toast(`触发词已加入角色栏：${t}`);
      };
    });
  }

  function renderPresetsModal() {
    const typeLbl = { full: "完整套组", character: "角色卡", style: "画风+LoRA" };
    $("presets-list-body").innerHTML = state.presets.length ? state.presets.map((p) => `
      <div class="sub-box">
        <div class="row-between">
          <div style="min-width:0;">
            <div class="row" style="flex-wrap:wrap;">
              <span style="font-weight:700;">${escapeHtml(p.name)}</span>
              <span class="pill mono">${p.workflow.toUpperCase()}</span>
              <span class="pill">${typeLbl[p.type] || p.type}</span>
            </div>
            <div class="text-xs muted" style="margin-top:4px;">${escapeHtml(p.summary || "")}</div>
          </div>
          <div class="row" style="flex-shrink:0;">
            <button type="button" data-papply="${p.id}" class="btn btn-sm btn-primary">应用</button>
            <button type="button" data-pdel="${p.id}" class="btn btn-sm btn-ghost">删</button>
          </div>
        </div>
      </div>`).join("") : `<div class="muted text-xs" style="text-align:center;padding:28px;">还没有保存过预设，点右下角「+ 保存当前配置」开始收藏！</div>`;

    document.querySelectorAll("[data-papply]").forEach((btn) => {
      btn.onclick = () => {
        const p = state.presets.find((x) => x.id === btn.dataset.papply);
        if (!p) return;
        const d = p.data || {};
        state.workflow = p.workflow || state.workflow;
        if (d.animaCheckpoint) state.animaCheckpoint = d.animaCheckpoint;
        if (d.mossPreset) state.mossPreset = d.mossPreset;
        if (d.animaFields) Object.assign(state.animaFields, d.animaFields);
        if (d.mossFields) Object.assign(state.mossFields, d.mossFields);
        if (d.neg !== undefined) { state.neg = d.neg; state.negOpen = Boolean(d.neg); }
        if (d.width) state.width = d.width;
        if (d.height) state.height = d.height;
        if (d.steps) state.steps = d.steps;
        if (d.cfg) state.cfg = d.cfg;
        if (d.sampler) state.sampler = d.sampler;
        if (d.scheduler) state.scheduler = d.scheduler;
        if (d.hires) state.hires = JSON.parse(JSON.stringify(d.hires));
        if (d.composition) state.composition = JSON.parse(JSON.stringify(d.composition));
        if (d.loras) {
          if (p.type === "character") {
            d.loras.forEach((cl) => {
              const ex = state.loras.find((x) => x.file === cl.file);
              if (ex) { ex.weight = cl.weight; ex.enabled = true; }
              else state.loras.unshift(JSON.parse(JSON.stringify(cl)));
            });
          } else {
            state.loras = JSON.parse(JSON.stringify(d.loras));
          }
        }
        $("presets-modal").classList.add("hidden");
        syncAll();
        toast(`已应用预设：${p.name}`);
      };
    });

    document.querySelectorAll("[data-pdel]").forEach((btn) => {
      btn.onclick = async () => {
        const res = await api(`/api/presets/${btn.dataset.pdel}`, { method: "DELETE" });
        state.presets = res.presets || [];
        renderPresetsModal();
        renderWorkflowHeader();
        toast("已删除预设");
      };
    });
  }

  function renderSavePresetModal() {
    document.querySelectorAll(".ptype-btn").forEach((btn) => {
      const act = btn.dataset.ptype === state.newPresetType;
      btn.className = `btn ptype-btn ${act ? "btn-primary" : "btn-ghost"}`;
    });
    const desc = {
      full: `保存当前 ${state.workflow.toUpperCase()} 全部分栏提示词、构图站位、分辨率、高清修复、采样参数与 LoRA 栈。`,
      character: "仅保存角色外观栏、负向词与当前已启用 LoRA；套用时不覆盖场景与画风。",
      style: "仅保存画风栏与当前已启用的 LoRA 权重组合。",
    };
    $("save-preset-summary").textContent = desc[state.newPresetType];
  }

  function openRepaintModal() {
    const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
    if (!cur?.image?.filename) { toast("请先生成一张图后再使用局部重绘"); return; }
    const isAnima = cur.workflow === "anima";
    $("repaint-engine-note").textContent = isAnima
      ? "Anima 自动调用本机 anima-lllite-inpainting-v2（非选区 100% 像素锁定不变，支持挂独立角色 LoRA）"
      : "MOSS 使用 SetLatentNoiseMask 羽化局部重绘（微调配饰/表情 0.55–0.65，大换装/发色 0.80–0.90）";
    $("repaint-denoise-row").classList.toggle("hidden", isAnima);
    $("repaint-denoise-slider").value = state.repaintDenoise;
    $("repaint-denoise-val").textContent = state.repaintDenoise.toFixed(2);

    const loraSel = $("repaint-extra-lora");
    const matching = (state.boot?.loras || []).filter((l) => l.family === cur.workflow || l.family === "other");
    loraSel.innerHTML = `<option value="">不额外叠加 LoRA（沿用当前 LoRA）</option>` +
      matching.map((l) => `<option value="${escapeAttr(l.file)}">${escapeHtml(l.title)} (${escapeHtml(l.file)})</option>`).join("");

    // Default prompt suggestion
    const cIdx = state.repaintBoxKey === "right" ? 1 : 0;
    const chPrompt = state.composition.characters[cIdx]?.prompt || cur.prompt;
    $("repaint-prompt").value = chPrompt;
    renderRepaintBoxButtons();
    $("repaint-modal").classList.remove("hidden");
  }

  function renderRepaintBoxButtons() {
    document.querySelectorAll(".rbox-btn").forEach((btn) => {
      const act = btn.dataset.rbox === state.repaintBoxKey;
      btn.className = `btn rbox-btn ${act ? "btn-primary" : "btn-ghost"}`;
    });
  }

  async function runCharacterRepaint() {
    const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
    if (!cur?.image?.filename) return;
    const boxes = {
      left: { x: 0.0, y: 0.0, w: 0.52, h: 1.0 },
      right: { x: 0.48, y: 0.0, w: 0.52, h: 1.0 },
      center: { x: 0.24, y: 0.0, w: 0.52, h: 1.0 },
    };
    const loras = JSON.parse(JSON.stringify(state.loras));
    const extraLora = $("repaint-extra-lora").value;
    if (extraLora) {
      const w = Number($("repaint-extra-lora-w").value || 0.8);
      const ex = loras.find((l) => l.file === extraLora);
      if (ex) { ex.weight = w; ex.enabled = true; }
      else loras.push({ file: extraLora, weight: w, enabled: true });
    }

    $("repaint-modal").classList.add("hidden");
    setGenerating(true);
    $("progress-phase").textContent = "已提交单人局部重绘...";

    try {
      const res = await api("/api/repaint-character", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          clientId: CLIENT_ID,
          workflow: cur.workflow,
          animaCheckpoint: state.animaCheckpoint,
          sourceFilename: cur.image.filename,
          sourceSubfolder: cur.image.subfolder || "",
          width: cur.outW || cur.width,
          height: cur.outH || cur.height,
          steps: state.steps,
          cfg: state.cfg,
          sampler: state.sampler,
          scheduler: state.scheduler,
          seed: -1,
          denoise: state.repaintDenoise,
          prompt: $("repaint-prompt").value.trim(),
          negative: state.neg,
          box: boxes[state.repaintBoxKey] || boxes.left,
          loras,
          stripMetadata: state.stripMetadata,
        }),
      });
      state.activePromptId = res.promptId;
      pollCompletionFallback(res.promptId);
    } catch (e) {
      setGenerating(false);
      toast(`局部重绘提交失败：${e.message}`);
    }
  }

  // -------------------- Workflow & Preset Helpers --------------------
  function switchWorkflow(wf) {
    if (state.workflow === wf) return;
    state.workflow = wf;
    state.loraCat = "recommended";
    if (wf === "moss") {
      applyMossPreset(state.mossPreset);
    } else {
      state.neg = "worst quality, low quality, score_1, score_2, score_3, bad anatomy, extra fingers, blurry";
      state.negOpen = true;
      applyAnimaCheckpoint(state.animaCheckpoint);
      state.loras = [];
      syncAll();
    }
    if (state.activeView === "shop") openStorefront();
    toast(`已切换至 ${wf === "anima" ? "Anima" : "MOSS Image"}`);
  }

  function applyMossPreset(key) {
    state.mossPreset = key;
    const p = state.boot?.mossLibrary?.presets?.[key];
    if (p) {
      state.mossFields.style = p.suffix || "";
      state.neg = p.negative || "";
      state.negOpen = Boolean(state.neg);
      state.steps = state.mossTurbo ? 4 : (p.steps || 22);
      state.cfg = state.mossTurbo ? 1.0 : (p.cfg || 2.5);
      state.sampler = p.sampler_name || "er_sde";
      state.scheduler = p.scheduler || "simple";
      state.loras = (p.loras || []).map(([file, weight]) => ({
        file,
        weight: Number(weight),
        enabled: Number(weight) !== 0,
      }));
    }
    syncAll();
  }

  function applyAnimaCheckpoint(ckpt) {
    state.animaCheckpoint = ckpt;
    const isTurbo = ckpt.toLowerCase().includes("turbo");
    state.steps = isTurbo ? 8 : 26;
    state.cfg = isTurbo ? 1.8 : 4.0;
    state.sampler = isTurbo ? "euler" : "er_sde";
    state.scheduler = isTurbo ? "sgm_uniform" : "simple";
    syncAll();
  }

  function switchMobileTab(tab) {
    state.mobileTab = tab;
    const grid = $("studio-grid");
    grid.classList.toggle("mobile-show-create", tab === "create");
    grid.classList.toggle("mobile-show-result", tab === "result");
    $("mtab-create").className = `btn ${tab === "create" ? "btn-primary" : "btn-secondary"}`;
    $("mtab-result").className = `btn ${tab === "result" ? "btn-primary" : "btn-secondary"}`;
  }

  function syncAll() {
    renderWorkflowHeader();
    renderPromptComposer();
    renderComposition();
    renderControlNet();
    renderResolutionAndHires();
    renderSampling();
    renderLoraStack();
    renderStage();
  }

  function escapeHtml(s) {
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function escapeAttr(s) { return escapeHtml(s); }

  // -------------------- Event Listeners & Init --------------------
  function bindEvents() {
    $("btn-theme-toggle").onclick = () => {
      const light = document.body.classList.toggle("theme-light");
      $("btn-theme-toggle").textContent = light ? "☾" : "☀";
      safeStorageSet("forgepad_theme", light ? "light" : "dark");
    };
    if (safeStorageGet("forgepad_theme") === "light") {
      document.body.classList.add("theme-light");
      $("btn-theme-toggle").textContent = "☾";
    }

    const statusRow = $("status-row");
    if (statusRow) {
      statusRow.onclick = async () => {
        toast("正在重新探测 ComfyUI 连接...");
        const ok = await refreshBootstrapFromComfy();
        if (ok && !state.wsConnected) connectWS();
        if (!ok) toast("ComfyUI 仍未响应，请检查电脑端是否已启动");
      };
    }

    $("btn-dismiss-warn").onclick = () => $("preview-warning-banner").classList.add("hidden");
    $("view-btn-studio").onclick = () => { state.activeView = "studio"; renderViewSwitch(); };
    $("view-btn-shop").onclick = openStorefront;
    $("btn-go-shop").onclick = openStorefront;
    $("btn-shop-sticky").onclick = openStorefront;
    $("btn-tag-back").onclick = () => { state.activeView = "studio"; renderViewSwitch(); };
    $("btn-moss-shop-back").onclick = () => { state.activeView = "studio"; renderViewSwitch(); };

    $("wf-btn-anima").onclick = () => switchWorkflow("anima");
    $("wf-btn-moss").onclick = () => switchWorkflow("moss");
    $("mtab-create").onclick = () => switchMobileTab("create");
    $("mtab-result").onclick = () => switchMobileTab("result");

    $("anima-checkpoint").onchange = (e) => applyAnimaCheckpoint(e.target.value);
    $("moss-turbo-toggle").onchange = (e) => {
      state.mossTurbo = e.target.checked;
      state.steps = state.mossTurbo ? 4 : 22;
      state.cfg = state.mossTurbo ? 1.0 : 2.5;
      renderSampling();
    };

    $("pmode-structured").onclick = () => { state.promptMode = "structured"; renderPromptComposer(); };
    $("pmode-raw").onclick = () => { state.rawPrompt = compilePromptPreview(); state.promptMode = "raw"; renderPromptComposer(); };
    $("raw-prompt-input").oninput = (e) => { state.rawPrompt = e.target.value; autoGrowTextarea(e.target); renderCompiledPreview(); };
    $("btn-copy-compiled").onclick = () => { navigator.clipboard?.writeText(compilePromptPreview()); toast("已复制提示词"); };
    $("toggle-neg-btn").onclick = () => { state.negOpen = !state.negOpen; renderNegative(); requestAnimationFrame(autoGrowAllPrompts); };
    $("neg-input").oninput = (e) => { state.neg = e.target.value; autoGrowTextarea(e.target); renderNegative(); };

    // Stage layout toggle & Lightbox
    applyStageLayout();
    const toggleSizeBtn = $("btn-toggle-stage-size");
    if (toggleSizeBtn) {
      toggleSizeBtn.onclick = () => {
        state.stageCompact = !state.stageCompact;
        safeStorageSet("forgepad_stage_compact", state.stageCompact ? "1" : "0");
        applyStageLayout();
      };
    }
    $("btn-open-lightbox")?.addEventListener("click", openLightbox);
    $("stage-img")?.addEventListener("click", openLightbox);
    $("stage-grade-canvas")?.addEventListener("click", openLightbox);
    $("btn-close-lightbox")?.addEventListener("click", () => $("lightbox-modal").classList.add("hidden"));
    $("lightbox-modal")?.addEventListener("click", (e) => {
      if (e.target.id === "lightbox-modal") $("lightbox-modal").classList.add("hidden");
    });
    window.addEventListener("keydown", (e) => {
      if (e.key === "Escape") $("lightbox-modal")?.classList.add("hidden");
    });
    window.addEventListener("resize", () => requestAnimationFrame(autoGrowAllPrompts));

    // Inline Non-Destructive Color Grading
    syncGradeSlidersUI();
    $("btn-toggle-grade")?.addEventListener("click", async () => {
      const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
      if (!cur?.image?.url) {
        toast("请先生成或选中一张图片");
        return;
      }
      state.gradeOpen = !state.gradeOpen;
      syncGradeSlidersUI();
      if (state.gradeOpen && state.lastStageUrl) {
        await loadGradeSourceBitmap(state.lastStageUrl);
        if (hasActiveGrade()) scheduleGradeRender();
      } else {
        updateStageGradeVisibility();
      }
    });
    $("btn-grade-close")?.addEventListener("click", () => {
      state.gradeOpen = false;
      syncGradeSlidersUI();
      updateStageGradeVisibility();
    });
    $("btn-grade-reset")?.addEventListener("click", () => {
      resetGradeState(false);
      toast("调色参数已重置");
    });
    const cmpBtn = $("btn-grade-compare");
    if (cmpBtn) {
      const startCmp = () => { state.gradeComparing = true; updateStageGradeVisibility(); };
      const endCmp = () => { state.gradeComparing = false; updateStageGradeVisibility(); };
      cmpBtn.addEventListener("pointerdown", startCmp);
      cmpBtn.addEventListener("pointerup", endCmp);
      cmpBtn.addEventListener("pointerleave", endCmp);
      cmpBtn.addEventListener("pointercancel", endCmp);
    }
    document.querySelectorAll("[data-gkey]").forEach((sl) => {
      sl.oninput = () => {
        const k = sl.dataset.gkey;
        const v = Number(sl.value);
        state.gradeParams[k] = v;
        const out = $(`gval-${k}`);
        if (out) out.textContent = v > 0 ? `+${v}` : String(v);
        scheduleGradeRender();
      };
    });
    document.querySelectorAll("[data-gpreset]").forEach((btn) => {
      btn.onclick = async () => {
        const preset = GRADE_PRESETS[btn.dataset.gpreset];
        if (!preset) return;
        state.gradeParams = { ...GRADE_DEFAULT, ...preset };
        syncGradeSlidersUI();
        if (state.lastStageUrl) await loadGradeSourceBitmap(state.lastStageUrl);
        scheduleGradeRender();
      };
    });
    $("btn-grade-download")?.addEventListener("click", () => runColorGradeExport(false));
    $("btn-grade-save")?.addEventListener("click", () => runColorGradeExport(true));
    $("btn-toggle-hist-fav")?.addEventListener("click", async () => {
      const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
      if (!cur) return;
      const nextFav = !Boolean(cur.favorite);
      try {
        await api(`/api/history/${encodeURIComponent(cur.id)}/favorite`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ favorite: nextFav }),
        });
        cur.favorite = nextFav;
        state.lastHistRenderKey = "";
        renderStage();
        toast(nextFav ? "已加入成图收藏（永久保留，不占 500 条上限）" : "已取消成图收藏");
      } catch (e) {
        toast(`收藏操作失败：${e.message}`);
      }
    });

    // Composition
    $("comp-toggle").onchange = (e) => {
      state.composition.enabled = e.target.checked;
      if (state.composition.enabled && !state.composition.characters[0]?.prompt) {
        state.composition.characters[0].prompt = state.workflow === "anima" ? state.animaFields.character : state.mossFields.subject;
      }
      renderComposition();
      renderPromptComposer();
    };
    $("btn-add-comp-char").onclick = () => {
      const limit = state.workflow === "anima" ? 2 : 11;
      if (state.composition.characters.length >= limit) return;
      state.composition.characters.push({ x: 0.72, y: 0.52, w: 0.45, h: 1.0, scale: "medium", strength: 1.0, prompt: "" });
      const n = state.composition.characters.length;
      state.composition.characters.forEach((c, i) => { c.x = +((i + 1) / (n + 1)).toFixed(2); });
      state.composition.selectedCharIdx = n - 1;
      renderComposition();
      renderCompiledPreview();
    };

    // ControlNet
    $("cn-toggle").onchange = (e) => { state.controlnet.enabled = e.target.checked; renderControlNet(); };
    $("btn-add-cn-unit").onclick = () => {
      if (state.controlnet.units.length >= 2) return;
      state.controlnet.units.push({
        enabled: true, type: "depth", preprocessor: "depth_anything_v2",
        strength: 0.65, startPercent: 0.0, endPercent: 0.80,
        imageName: "", localPreviewUrl: "", preprocessedUrl: "",
      });
      renderControlNet();
    };
    $("cn-file-input").onchange = async (e) => {
      const file = e.target.files?.[0];
      if (!file) return;
      const fd = new FormData();
      fd.append("image", file, file.name);
      toast("正在上传参考图至 ComfyUI...");
      try {
        const res = await api("/api/upload-image", { method: "POST", body: fd });
        const u = state.controlnet.units[state.controlnet.uploadingUnitIdx];
        u.imageName = res.name;
        u.localPreviewUrl = URL.createObjectURL(file);
        u.preprocessedUrl = "";
        renderControlNet();
        toast(`参考图已上传：${res.name}`);
      } catch (err) {
        toast(`上传失败：${err.message}`);
      } finally {
        e.target.value = "";
      }
    };

    // Resolution & Hires
    $("width-slider").oninput = (e) => { state.width = Number(e.target.value); renderResolutionAndHires(); };
    $("height-slider").oninput = (e) => { state.height = Number(e.target.value); renderResolutionAndHires(); };
    $("btn-swap-wh").onclick = () => { [state.width, state.height] = [state.height, state.width]; renderResolutionAndHires(); };
    $("hires-toggle").onchange = (e) => { state.hires.enabled = e.target.checked; renderResolutionAndHires(); };
    document.querySelectorAll(".hscale-btn").forEach((btn) => {
      btn.onclick = () => { state.hires.scale = Number(btn.dataset.hscale); renderResolutionAndHires(); };
    });
    $("hires-upscaler").onchange = (e) => { state.hires.upscaler = e.target.value; };
    $("hires-denoise-slider").oninput = (e) => { state.hires.denoise = Number(e.target.value); renderResolutionAndHires(); };
    $("hires-steps-slider").oninput = (e) => { state.hires.steps = Number(e.target.value); renderResolutionAndHires(); };
    $("hires-tiled-vae").onchange = (e) => { state.hires.tiledVae = e.target.checked; };

    // Sampling & Seed
    $("steps-slider").oninput = (e) => { state.steps = Number(e.target.value); renderSampling(); };
    document.querySelectorAll(".step-nudge").forEach((btn) => {
      btn.onclick = () => { state.steps = Math.max(4, Math.min(50, state.steps + Number(btn.dataset.stepDelta))); renderSampling(); };
    });
    $("cfg-slider").oninput = (e) => { state.cfg = Number(e.target.value); renderSampling(); };
    document.querySelectorAll(".cfg-nudge").forEach((btn) => {
      btn.onclick = () => { state.cfg = Math.max(1.0, Math.min(10.0, +(state.cfg + Number(btn.dataset.cfgDelta)).toFixed(1))); renderSampling(); };
    });
    $("sampler-select").onchange = (e) => { state.sampler = e.target.value; };
    $("scheduler-select").onchange = (e) => { state.scheduler = e.target.value; };
    $("seed-input").oninput = (e) => { state.seed = e.target.value === "" ? -1 : Number(e.target.value); };
    $("btn-seed-random").onclick = () => { state.seed = -1; renderSampling(); };
    $("btn-seed-reuse").onclick = () => { if (state.lastSeed != null) { state.seed = state.lastSeed; renderSampling(); } };

    // Generate / Interrupt
    $("btn-generate").onclick = runGenerate;
    $("btn-generate-sticky").onclick = runGenerate;
    $("btn-interrupt").onclick = async () => {
      await api("/api/interrupt", { method: "POST" }).catch(() => {});
      state.activePromptId = null;
      setGenerating(false);
      toast("已发送中止信号");
    };

    $("strip-meta-toggle").checked = state.stripMetadata;
    $("strip-meta-toggle").onchange = (e) => {
      state.stripMetadata = e.target.checked;
      safeStorageSet("forgepad_strip_meta", state.stripMetadata ? "1" : "0");
      renderStage();
      toast(state.stripMetadata ? "已开启：自动无损抹除出图元数据（防泄露提示词与工作流）" : "已关闭元数据抹除（保留 ComfyUI 原始 PNG 信息）");
    };

    // Stage actions
    $("btn-lock-preview-seed").onclick = () => {
      const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
      if (cur) { state.seed = cur.seed; renderSampling(); toast(`已锁定种子：${cur.seed}`); }
    };
    $("btn-send-hires").onclick = () => {
      const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
      if (cur) {
        state.seed = cur.seed;
        state.hires.enabled = true;
        renderResolutionAndHires();
        renderSampling();
        toast(`已锁种子 ${cur.seed} 并开启高清重绘，点「生成 1 张图像」即可`);
      }
    };
    $("btn-reuse-all").onclick = () => {
      const cur = state.history.find((h) => h.id === state.activeHistoryId) || state.history[0];
      if (!cur) return;
      state.workflow = cur.workflow;
      if (cur.promptMode === "structured" && cur.fields && typeof cur.fields === "object") {
        state.promptMode = "structured";
        if (cur.workflow === "anima") state.animaFields = { ...state.animaFields, ...cur.fields };
        else state.mossFields = { ...state.mossFields, ...cur.fields };
      } else {
        state.promptMode = "raw";
        state.rawPrompt = cur.prompt || "";
      }
      state.neg = cur.negative || "";
      state.width = cur.width;
      state.height = cur.height;
      state.steps = cur.steps;
      state.cfg = cur.cfg;
      state.sampler = cur.sampler;
      state.scheduler = cur.scheduler;
      state.seed = cur.seed;
      state.loras = JSON.parse(JSON.stringify(cur.loras || []));
      syncAll();
      toast("已回填该图全部参数与 LoRA");
    };
    $("btn-open-repaint").onclick = openRepaintModal;
    $("btn-close-repaint-modal").onclick = () => $("repaint-modal").classList.add("hidden");
    $("btn-cancel-repaint").onclick = () => $("repaint-modal").classList.add("hidden");
    document.querySelectorAll(".rbox-btn").forEach((btn) => {
      btn.onclick = () => { state.repaintBoxKey = btn.dataset.rbox; renderRepaintBoxButtons(); };
    });
    $("repaint-denoise-slider").oninput = (e) => {
      state.repaintDenoise = Number(e.target.value);
      $("repaint-denoise-val").textContent = state.repaintDenoise.toFixed(2);
    };
    $("btn-run-repaint").onclick = runCharacterRepaint;

    // Delegated click handlers for Anima Tag Storefront & MOSS Character Storefront (0ms response, no re-bind churn)
    $("tag-shelves").onclick = async (e) => {
      const starBtn = e.target.closest("[data-tstar]");
      if (starBtn) {
        e.stopPropagation();
        const en = starBtn.dataset.tstar;
        const i = state.favoriteTags.indexOf(en);
        const nowStarred = i < 0;
        if (nowStarred) state.favoriteTags.unshift(en);
        else state.favoriteTags.splice(i, 1);
        starBtn.classList.toggle("starred", nowStarred);
        starBtn.textContent = nowStarred ? "★" : "☆";
        const favBadge = $("tag-shop-sidebar").querySelector('[data-taisle="favorites"] .mono');
        if (favBadge) favBadge.textContent = String(state.favoriteTags.length);
        await api("/api/tags/favorites", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ favorites: state.favoriteTags }),
        }).catch(() => {});
        return;
      }
      const pickBtn = e.target.closest("[data-tpick]");
      if (pickBtn) {
        const card = pickBtn.closest(".tag-card");
        toggleAnimaShopTag(pickBtn.dataset.tpick, pickBtn.dataset.tfb, card);
      }
    };

    $("tag-cart-chips").onclick = (e) => {
      const btn = e.target.closest("[data-crm-slot]");
      if (!btn) return;
      const s = btn.dataset.crmSlot;
      const tag = btn.dataset.crmTag;
      const next = (state.animaFields[s] || "").split(",").map((x) => x.trim()).filter((x) => x && x !== tag).join(", ");
      state.animaFields[s] = next;
      renderPromptComposer();
      renderAnimaTagCart();
      // Also un-highlight matching card in place if visible
      $("tag-shelves").querySelectorAll(".tag-card.picked").forEach((c) => {
        if (formatAnimaTag(c.dataset.cardEn || "").toLowerCase() === tag.toLowerCase()) {
          c.classList.remove("picked");
          const stSpan = c.querySelector(".tag-state-lbl");
          if (stSpan) stSpan.textContent = "+ 加入";
        }
      });
    };

    $("btn-tag-load-more").onclick = () => loadAnimaTagPage(true);

    $("moss-char-grid").onclick = async (e) => {
      const starBtn = e.target.closest("[data-mstar]");
      if (starBtn) {
        e.stopPropagation();
        const id = starBtn.dataset.mstar;
        const i = state.mossFavorites.indexOf(id);
        const nowStarred = i < 0;
        if (nowStarred) state.mossFavorites.unshift(id);
        else state.mossFavorites.splice(i, 1);
        starBtn.classList.toggle("starred", nowStarred);
        starBtn.style.color = nowStarred ? "var(--warning)" : "#fff";
        starBtn.textContent = nowStarred ? "★" : "☆";
        const favBadge = $("moss-shop-sidebar").querySelector('[data-maisle="favorites"] .mono');
        if (favBadge) favBadge.textContent = String(state.mossFavorites.length);
        await api("/api/moss-catalog/favorites", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ favorites: state.mossFavorites }),
        }).catch(() => {});
        return;
      }
      const copyBtn = e.target.closest("[data-mcopy]");
      if (copyBtn) {
        const it = state.mossItems.find((x) => x.id === copyBtn.dataset.mcopy);
        if (!it) return;
        const text = buildMossCharPrompt(it, state.mossDensity);
        navigator.clipboard?.writeText(text);
        toast(`已复制角色词：${text.slice(0, 48)}${text.length > 48 ? "..." : ""}`);
        return;
      }
      const addBtn = e.target.closest("[data-madd]");
      if (addBtn) {
        const it = state.mossItems.find((x) => x.id === addBtn.dataset.madd);
        if (!it) return;
        const text = buildMossCharPrompt(it, state.mossDensity);
        if (it.kind === "style") {
          if (state.promptMode === "raw") {
            state.rawPrompt = state.rawPrompt.trim() ? `${state.rawPrompt.trim()}, ${text}` : text;
          } else {
            state.mossFields.style = state.mossFields.style ? `${state.mossFields.style}, ${text}` : text;
          }
          renderPromptComposer();
          toast(`已将画风「${it.name}」加入提示词`);
          return;
        }
        if (state.mossTarget === "raw_append") {
          const curRaw = state.promptMode === "raw" ? state.rawPrompt : compilePromptPreview();
          state.promptMode = "raw";
          state.rawPrompt = curRaw.trim() ? `${curRaw.trim()}\n${text}` : text;
          renderPromptComposer();
          toast(`已将「${it.name}」追加到合并文本`);
        } else if (state.mossTarget === "subject") {
          state.mossFields.subject = text;
          state.composition.enabled = false;
          renderPromptComposer();
          renderComposition();
          toast(`已将「${it.name}」写入 MOSS 主体栏`);
        } else if (state.mossTarget === "replace_selected") {
          state.composition.enabled = true;
          const idx = state.composition.selectedCharIdx;
          if (!state.composition.characters[idx]) {
            state.composition.characters.push({ x: 0.5, y: 0.5, w: 0.4, h: 1.0, scale: "medium", strength: 1.0, prompt: text });
          } else {
            state.composition.characters[idx].prompt = text;
          }
          renderComposition();
          renderPromptComposer();
          toast(`已替换角色 ${CHAR_LETTERS[idx]} 为「${it.name}」`);
        } else {
          state.composition.enabled = true;
          const chars = state.composition.characters;
          if (chars.length === 1 && !chars[0].prompt.trim()) {
            chars[0].prompt = text;
            state.composition.selectedCharIdx = 0;
          } else if (chars.length < 11) {
            chars.push({ x: 0.5, y: 0.52, w: 0.35, h: 1.0, scale: "medium", strength: 1.0, prompt: text });
            const n = chars.length;
            chars.forEach((c, i) => { c.x = +((i + 1) / (n + 1)).toFixed(2); });
            state.composition.selectedCharIdx = n - 1;
          } else {
            toast("最多支持 11 位角色");
            return;
          }
          renderComposition();
          renderPromptComposer();
          renderMossTargetPills();
          toast(`已添加「${it.name}」为角色 ${CHAR_LETTERS[state.composition.selectedCharIdx]}（共 ${chars.length} 人）`);
        }
      }
    };

    // Anima Tag Shop Search
    let tagDebounce = null;
    $("tag-search-input").oninput = (e) => {
      state.tagSearch = e.target.value;
      clearTimeout(tagDebounce);
      if (!state.tagSearch.trim()) { state.tagSearchHits = []; renderAnimaSubcats(); loadAnimaTagPage(false); return; }
      tagDebounce = setTimeout(async () => {
        const res = await api(`/api/tags/search?q=${encodeURIComponent(state.tagSearch.trim())}&limit=60`);
        state.tagSearchHits = res.results || [];
        renderAnimaSubcats();
        loadAnimaTagPage(false);
      }, 200);
    };
    $("tag-space-toggle").onchange = (e) => { state.tagConvertSpaces = e.target.checked; loadAnimaTagPage(false); };
    const syncTagBtn = $("btn-sync-tag-db");
    if (syncTagBtn) syncTagBtn.onclick = () => syncAnimaTagDb();

    // MOSS Character Shop Search & Filters
    let mossDebounce = null;
    $("moss-char-search").oninput = (e) => {
      state.mossSearch = e.target.value;
      state.mossPage = 1;
      clearTimeout(mossDebounce);
      mossDebounce = setTimeout(fetchMossBrowsePage, 220);
    };
    $("moss-char-gender").onchange = (e) => { state.mossGender = e.target.value; state.mossPage = 1; fetchMossBrowsePage(); };
    $("moss-char-hair").onchange = (e) => { state.mossHair = e.target.value; state.mossPage = 1; fetchMossBrowsePage(); };
    $("moss-page-prev").onclick = () => { if (state.mossPage > 1) { state.mossPage -= 1; fetchMossBrowsePage(); } };
    $("moss-page-next").onclick = () => { state.mossPage += 1; fetchMossBrowsePage(); };
    $("btn-sync-moss-catalog").onclick = () => syncMossCatalog(false);

    // LoRA Modal
    $("btn-open-lora-drawer").onclick = () => { $("lora-modal").classList.remove("hidden"); renderLoraModal(); };
    $("btn-lora-sticky").onclick = () => { $("lora-modal").classList.remove("hidden"); renderLoraModal(); };
    $("btn-close-lora-modal").onclick = () => $("lora-modal").classList.add("hidden");
    $("btn-done-lora-modal").onclick = () => $("lora-modal").classList.add("hidden");
    $("lora-search").oninput = (e) => { state.loraSearch = e.target.value; renderLoraModal(); };

    // Presets Modal
    $("btn-open-presets").onclick = () => { $("presets-modal").classList.remove("hidden"); renderPresetsModal(); };
    $("btn-close-presets-modal").onclick = () => $("presets-modal").classList.add("hidden");
    function openSaveModal() {
      $("presets-modal").classList.add("hidden");
      $("new-preset-name").value = "";
      $("save-preset-modal").classList.remove("hidden");
      renderSavePresetModal();
    }
    $("btn-save-preset").onclick = openSaveModal;
    $("btn-new-preset-from-modal").onclick = openSaveModal;
    $("btn-close-save-modal").onclick = () => $("save-preset-modal").classList.add("hidden");
    $("btn-cancel-save-preset").onclick = () => $("save-preset-modal").classList.add("hidden");
    document.querySelectorAll(".ptype-btn").forEach((btn) => {
      btn.onclick = () => { state.newPresetType = btn.dataset.ptype; renderSavePresetModal(); };
    });
    $("btn-confirm-save-preset").onclick = async () => {
      const name = $("new-preset-name").value.trim() || `${state.workflow.toUpperCase()} 预设 ${state.presets.length + 1}`;
      const isAnima = state.workflow === "anima";
      let data = {};
      if (state.newPresetType === "character") {
        data = {
          ...(isAnima ? { animaFields: { character: state.animaFields.character } } : { mossFields: { subject: state.mossFields.subject } }),
          neg: state.neg,
          loras: state.loras.filter((l) => l.enabled),
        };
      } else if (state.newPresetType === "style") {
        data = {
          ...(isAnima ? { animaFields: { style: state.animaFields.style } } : { mossFields: { style: state.mossFields.style } }),
          loras: state.loras.filter((l) => l.enabled),
        };
      } else {
        data = {
          animaCheckpoint: state.animaCheckpoint,
          mossPreset: state.mossPreset,
          animaFields: JSON.parse(JSON.stringify(state.animaFields)),
          mossFields: JSON.parse(JSON.stringify(state.mossFields)),
          neg: state.neg,
          width: state.width, height: state.height,
          steps: state.steps, cfg: state.cfg,
          sampler: state.sampler, scheduler: state.scheduler,
          hires: JSON.parse(JSON.stringify(state.hires)),
          composition: JSON.parse(JSON.stringify(state.composition)),
          loras: JSON.parse(JSON.stringify(state.loras)),
        };
      }
      const res = await api("/api/presets", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name,
          type: state.newPresetType,
          workflow: state.workflow,
          summary: `${state.width}×${state.height} · ${state.steps}步 · ${state.loras.filter((l) => l.enabled).length} LoRA`,
          data,
        }),
      });
      state.presets = res.presets || [];
      $("save-preset-modal").classList.add("hidden");
      renderWorkflowHeader();
      toast(`预设「${name}」已保存并同步`);
    };
  }

  function populateDropdownsFromBoot(boot) {
    const models = boot.animaModels?.length ? boot.animaModels : ["anima-base-v1.0.safetensors"];
    $("anima-checkpoint").innerHTML = models.map((m) => `<option value="${escapeAttr(m)}">${escapeHtml(m)}</option>`).join("");
    if (!models.includes(state.animaCheckpoint)) {
      state.animaCheckpoint = models.includes("anima-base-v1.0.safetensors") ? "anima-base-v1.0.safetensors" : models[0];
    }

    const upscalers = [...(boot.upscalers || []), "latent_bislerp", "latent_nearest"];
    $("hires-upscaler").innerHTML = upscalers.map((u) => {
      const lbl = u === "latent_bislerp" ? "Latent 放大 (bislerp · 省显存)" : u === "latent_nearest" ? "Latent 放大 (nearest-exact)" : `${u} (像素超分)`;
      return `<option value="${escapeAttr(u)}">${escapeHtml(lbl)}</option>`;
    }).join("");
    if (!upscalers.includes(state.hires.upscaler)) {
      state.hires.upscaler = upscalers[0];
    }

    $("sampler-select").innerHTML = (boot.samplers || ["er_sde", "euler"]).map((s) => `<option value="${escapeAttr(s)}">${escapeHtml(s)}</option>`).join("");
    $("scheduler-select").innerHTML = (boot.schedulers || ["simple", "normal"]).map((s) => `<option value="${escapeAttr(s)}">${escapeHtml(s)}</option>`).join("");
  }

  async function init() {
    try {
      bindEvents();
      syncAll();
      const boot = await api("/api/bootstrap", { timeoutMs: 12000 });
      state.boot = boot;
      state.presets = boot.presets || [];
      state.favoriteTags = boot.favorites || [];
      state.mossFavorites = boot.mossFavorites || [];
      state.history = boot.history || [];
      if (state.history.length) {
        state.activeHistoryId = state.history[0].id;
        state.lastSeed = state.history[0].seed;
      }

      populateDropdownsFromBoot(boot);

      if (boot.previewWarning) {
        $("preview-warning-banner").classList.remove("hidden");
      }

      syncAll();
      updateStatus(boot.comfyOnline ? "connected" : "booting");
      if (!boot.comfyOnline) startOfflineRecoveryPoll();
      connectWS();
    } catch (e) {
      state.lastErrorText = e?.message || String(e);
      updateStatus("error");
      toast(`初始化失败：${state.lastErrorText}`);
    }
  }

  window.addEventListener("error", (ev) => {
    state.lastErrorText = ev?.message || "前端脚本异常";
    const t = $("status-text");
    if (t) t.textContent = `前端异常：${state.lastErrorText}`;
  });

  init();
})();
