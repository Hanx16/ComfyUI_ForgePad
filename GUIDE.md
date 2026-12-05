# ComfyUI ForgePad 使用教程

本教程面向第一次接触本项目的用户，按步骤带你在 5 分钟内完成部署，并用 iPad / 手机连接电脑上的 ComfyUI 流畅抽卡。

---

## 第一步：准备 ComfyUI 后端

ForgePad 本身不执行模型推理，它通过局域网把你的操作实时转发给电脑上的 ComfyUI。使用前请确认 ComfyUI 已准备就绪：

1. **ComfyUI 版本**：建议使用较新版 ComfyUI（支持 Anima 与 MOSS Image 原生节点）。
2. **Anima 所需模型**（如需使用 Anima 工作流）：
   - `models/diffusion_models/`：`anima-base-v1.0.safetensors`（或 `anima-aesthetic-v1.1`、`anima-turbo-v1.1` 等）
   - `models/text_encoders/`：`qwen_3_06b_base.safetensors`
   - `models/vae/`：`qwen_image_vae.safetensors`
   - *（可选，用于 ControlNet 与单人局部重绘）* `models/model_patches/`：`anima-lllite-pose-1.safetensors`、`anima-lllite-lineart-1.safetensors`、`anima-lllite-depth-1.safetensors`、`anima-lllite-inpainting-v2.safetensors`，以及插件 `comfyui_controlnet_aux`。
3. **MOSS Image 所需模型**（如需使用 MOSS 工作流）：
   - `models/diffusion_models/`：`moss_image_base_int8_convrot.safetensors`
   - `models/text_encoders/`：`qwen3.5_9b_w4a8_gptq.safetensors`
   - `models/vae/`：`flux2-vae_small.safetensors`
4. **高清修复可选模型**：
   - `models/upscale_models/`：放入任意超分模型（例如 `RealESRGAN_x4plus.pth`）；如果不放，也可以直接选内置的「Latent 放大」。

> **无需手动折腾实时预览参数**：ForgePad 会在每次提交生成任务时自动通知 ComfyUI 开启零显存开销的 `latent2rgb` 实时预览，直接正常启动 ComfyUI 即可。

---

## 第二步：下载与安装 ForgePad

1. 克隆本仓库到任意目录（可以放在 ComfyUI 同级目录，也可以单独放别处）：

   ```bash
   git clone git@github.com:Hanx16/ComfyUI_ForgePad.git
   cd ComfyUI_ForgePad
   ```

2. 安装 Python 依赖（只需要 3 个轻量库）：

   ```bash
   pip install -r requirements.txt
   ```

   > 如果你用的是 ComfyUI 整合包，可以直接用整合包里的 `python.exe` 启动，通常不需要再装任何包。

---

## 第三步：可选配置（零配置也能直接跑）

如果你的 ComfyUI 就在本机默认端口 `http://127.0.0.1:8188`，**可以跳过这一步直接启动**——ForgePad 会自动通过 ComfyUI 接口读取你的底模、LoRA、采样器和超分模型列表。

如果你希望解锁以下进阶体验，可以把 `config.example.json` 复制一份重命名为 `config.json` 并按需填写：

```json
{
  "comfy_url": "http://127.0.0.1:8188",
  "comfy_root": "D:/你的路径/ComfyUI",
  "python_path": "D:/你的路径/python/python.exe",
  "port": 7865,
  "host": "0.0.0.0",
  "moss_styles_json": "",
  "tag_zh_yaml": "",
  "tag_danbooru_csv": "",
  "hf_mirror": "https://hf-mirror.com"
}
```

各项作用说明：
- `comfy_root`：填了之后，LoRA 选择器会自动显示 `models/loras/` 下同名的 `.preview.png` 预览图和 `.json` 触发词说明。
- `python_path`：Windows 启动脚本默认用系统 `python`，如果你用的是 ComfyUI 自带 Python，填这里即可。
- `tag_zh_yaml` / `tag_danbooru_csv`：填入本地中文分类标签表（例如 `sd-webui-prompt-all-in-one` 的 `zh_CN.yaml`）和 `danbooru_2025.csv`，即可把 Anima 标签超市从内置基础词库升级为 18 万+ 全库检索。
- `hf_mirror`：国内网络建议设为 `https://hf-mirror.com`，方便下载 MOSS 角色库与加载角色缩略图。

---

## 第四步：一键启动与 iPad 连接

1. **先启动 ComfyUI**，确认浏览器能打开 `http://127.0.0.1:8188`。
2. **再启动 ForgePad**：
   - Windows PowerShell：
     ```powershell
     .\start_forgepad.ps1
     ```
   - macOS / Linux：
     ```bash
     ./start_forgepad.sh
     ```
3. 终端会打印类似下面的地址：
   ```text
   Local URL    : http://127.0.0.1:7865
   iPad / LAN   : http://192.168.1.100:7865
   ```
4. **在 iPad 上打开**：
   - 确保 iPad 和电脑连接在**同一个 Wi-Fi 局域网**下。
   - 用 Safari 打开终端显示的 `iPad / LAN` 地址。
   - **推荐**：点 Safari 右上角「分享图标 → 添加到主屏幕」，之后从桌面图标打开就是无地址栏的全屏抽卡 App！

### 如果 iPad 提示无法连接（Windows 防火墙放行）

Windows 默认会拦截局域网访问新端口。用**管理员身份**打开 PowerShell 执行一次放行命令即可：

```powershell
New-NetFirewallRule -DisplayName "ForgePad 7865" -Direction Inbound -Protocol TCP -LocalPort 7865 -Action Allow
```

---

## 第五步：核心功能上手指南

### 1. 分栏提示词（不用死记词序）
- 顶部切换 **Anima** 或 **MOSS Image** 后，正向提示词会自动切换为最适合该模型的 4 栏结构：
  - **Anima**：`1 画质人数` → `2 角色外观` → `3 动作场景` → `4 画风补充`
  - **MOSS**：`1 主体角色` → `2 动作姿势` → `3 场景光线` → `4 画风镜头`
- 不喜欢分栏时，点「合并文本」即可切回自由输入框；底部始终会展示最终拼接好的提交文本。

### 2. 构图与人物站位（单人横屏壁纸 + 多人控位）
打开 **「构图与人物站位」** 卡片即可使用 5×5 触控站位画布：
- **做横屏壁纸（单人）**：直接点 `左三分壁纸`、`右三分壁纸` 或 `远景大留白`，画幅会自动切到 `16:9`，点击网格任意格即可把人物挪到想要的留白位置。
- **画多人**：
  - **MOSS 模式**：支持 1~11 人自由添加，默认走「空间句精准编排」，不翻倍耗时且不串色。
  - **Anima 模式**：支持 1~2 人，默认走「空间句直出 + 自动防分屏负向」（约 1× 速度）；如需极强区域隔离可切「区域条件强隔离」；如需给左右两人挂**各自不同的角色 LoRA**，推荐先出双人基础图，再点成图下方的 **「单人局部重绘」**。

### 3. Anima 标签超市 & MOSS 角色商店
点顶部导航栏的 **「标签超市」**（Anima 模式）或 **「MOSS 角色商店」**（MOSS 模式）：
- **Anima 标签超市**：左侧逛 11 大分类频道，顶部中英双语搜索，支持「智能归栏」（点衣服自动进角色栏、点背景自动进场景栏）和星标收藏。
- **MOSS 角色商店（3.4 万+ 角色）**：**首次在网页里点开「MOSS 角色商店」时会自动从 Hugging Face / 镜像源拉取约 7 MB 离线索引并即时建库**（无需敲任何命令）；后续也可以随时在页面右上角点 **「拉取 / 更新角色库」** 同步最新角色。完成后即可按作品（如蔚蓝档案、原神、东方、明日方舟等）、发色、性别逛店，点「+ 加入」可连续把多位已知角色自动排布到 5×5 构图网格里。
  *(如果偏好命令行手动下载，也可运行 `python scripts/download_moss_catalog.py`。)*

### 4. 高清修复（Hires. fix）与两段抽卡技巧
为了节省本机显存和时间，推荐抽卡工作流：
1. 先**关闭**高清修复，用标准分辨率（`896×1152` 或 `1152×896`）快速抽构图。
2. 抽到满意的构图后，点击预览图下方的 **「同种子高清重绘」**，系统会自动锁定这张图的种子并开启 `1.5×` 高清重绘，再点生成即可出高清成图。

### 5. Anima ControlNet（LLLite）
切换到 Anima 模式后，打开 **「ControlNet · Anima LLLite」** 卡片：
1. 点「上传参考图」直接从 iPad 相册选图。
2. 选择控制类型（Pose 姿势 / Lineart 线稿 / Depth 深度），点「预览预处理图」可先核对提取出来的骨骼或线稿，确认没问题再点生成。

---

## 常见问题排查

- **页面顶部提示「ComfyUI 未启动」**：确认 ComfyUI 已启动且端口与 `config.json` 中的 `comfy_url` 一致，刷新网页即可。
- **MOSS 角色商店显示 0 条**：请先运行 `python scripts/download_moss_catalog.py` 下载索引文件，然后重启 ForgePad。
- **采样时没有中间预览图，只有进度条**：确认 ComfyUI 版本支持 per-prompt `preview_method`（ComfyUI 0.45+ 原生支持）；老版本请在启动 ComfyUI 时手动加上 `--preview-method latent2rgb`。
- **开启高清修复时显存不足（OOM）**：勾选高清修复卡片里的「自动 Tiled VAE 解码」，并将放大倍率调为 `1.25×` 或改用「Latent 放大」。
