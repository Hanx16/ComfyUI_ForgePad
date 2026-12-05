# ComfyUI ForgePad

**面向 iPad 与移动设备的 ComfyUI 轻量化抽卡前端**（类 Stable Diffusion WebUI Forge / NeoForge 表单体验），专为 **Anima** 与 **MOSS Image** 工作流深度适配。

> 本项目仅包含轻量 Web 前端与本地转发服务（`aiohttp`），不绑定特定 ComfyUI 发行版。先自行启动本地 ComfyUI，再运行本项目一键启动脚本即可在电脑、iPad 或手机上直接写 Prompt 抽卡。

---

## 核心特性

- **iPad / 手机触控优先**：无需在平板上拖拽 ComfyUI 节点连线，零外部 CDN 依赖（局域网完全离线秒开），支持 Safari 添加到主屏幕全屏使用。
- **双工作流原生适配**：一键切换 **Anima**（Cosmos-Predict2 DiT）与 **MOSS Image**，严格锁定单批出图（`batch_size = 1`），保护中低显存显卡。
- **按模型定制的分栏提示词**：
  - **Anima**：`画质人数 → 角色外观 → 动作场景 → 画风补充`
  - **MOSS Image**：`主体角色 → 动作姿势 → 场景光线 → 画风镜头`
  - 同时支持一键切换为「合并纯文本」模式，底部实时预览最终提交词句。
- **单人壁纸 & 多人构图站位（5×5 交互网格）**：
  - 内置「左三分壁纸 / 右三分壁纸 / 远景大留白 / 双人并肩 / 前近后远 / 三人合影 / 四人排排站」等一键构图预设。
  - **MOSS Image**：默认采用空间句编排，支持 1~11 位角色精准站位。
  - **Anima**：支持 1~2 位角色，提供「空间句直出（默认，自动防分屏）」「区域条件强隔离（进阶）」以及「成图后单人局部重绘（`anima-lllite-inpainting-v2`，支持独立挂角色 LoRA）」。
- **商店式标签超市 & MOSS 角色商店**：
  - **Anima 标签超市**：可挂载本地中文分类词表（`zh_CN.yaml`）与 Danbooru 词库（`danbooru_2025.csv`），像逛商店一样按 11 大类挑词，支持中英检索、收藏夹、智能归栏与下划线自动转空格。
  - **MOSS 角色商店**：内置网页自动拉取与一键更新 [MOSS-Image-Character-Catalog](https://huggingface.co/spaces/hide1/MOSS-Image-Character-Catalog)（3.4 万+ 角色与画风），首次打开自动下载建本地索引，按作品/发色/性别逛店并一键加入多人站位。
- **完整抽卡增强能力**：
  - **实时采样中间预览**：自动在每次提交时启用 ComfyUI `latent2rgb` 实时预览，零显存开销，无需修改 ComfyUI 启动参数。
  - **高清修复 / 重绘（Hires. fix）**：支持像素超分模型（如 `RealESRGAN_x4plus.pth`）与省显存 Latent 放大，自动启用 `VAEDecodeTiled`。
  - **Anima ControlNet（LLLite）**：支持 Pose / Lineart / Depth 权重与 `controlnet_aux` 预处理器实时预览，可直接从 iPad 相册传图。
  - **多 LoRA 挂载与负权重**：支持正/负权重滑块（兼容 MOSS 反向滑块 LoRA）及同名 `.preview.png` 预览图。
  - **无损抹除出图元数据（防泄露）**：支持自动清除 PNG 中的 `prompt` 与 `workflow` 信息块（同时覆盖本地落盘与 iPad 保存原图），防止他人从原图提取提示词与工作流，同时 ForgePad 历史记录仍保留个人参数回填。
  - **跨设备预设同步**：在 iPad 上保存「完整套组 / 角色卡 / 画风+LoRA」，持久化存放在电脑端 `data/presets.json`。

---

## 快速开始（3 步）

### 1. 获取项目并安装依赖

```bash
git clone git@github.com:Hanx16/ComfyUI_ForgePad.git
cd ComfyUI_ForgePad
pip install -r requirements.txt
```

> 如果直接使用 ComfyUI 自带的 Python 环境，通常已预装 `aiohttp`、`PyYAML` 和 `Pillow`，无需额外安装。

### 2. 先启动你的 ComfyUI 后端

按平时习惯启动本机 ComfyUI（默认地址 `http://127.0.0.1:8188`）。

### 3. 一键启动 ForgePad

**Windows (PowerShell)**：

```powershell
.\start_forgepad.ps1
```

**macOS / Linux**：

```bash
chmod +x start_forgepad.sh
./start_forgepad.sh
```

终端会打印本机访问地址与局域网地址（例如 `http://192.168.x.x:7865`），用同一 Wi-Fi 下的 iPad Safari 打开即可使用。

---

## 详细使用教程

完整的新手配置说明（包括模型准备、iPad 防火墙放行、添加到主屏幕、挂载完整中文标签词库、拉取 3.4 万 MOSS 角色库以及常见问题排查）请阅读：

👉 **[详细使用教程（GUIDE.md）](./GUIDE.md)**

---

## 目录结构

```text
ComfyUI_ForgePad/
├── server.py                  # aiohttp 本地服务与 WebSocket 代理
├── workflow_builder.py        # Anima / MOSS 动态 ComfyUI API 工作流编译器
├── tag_index.py               # Anima 标签超市索引器（内置精简词库 + 支持外部全库）
├── moss_catalog.py            # MOSS 角色商店本地索引器
├── static/                    # 零外部依赖响应式 iPad / 移动端前端
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── scripts/
│   └── download_moss_catalog.py  # 一键下载 MOSS 角色库索引文件
├── config.example.json        # 可选配置文件模板（复制为 config.json 使用）
├── start_forgepad.ps1         # Windows 一键启动脚本
├── start_forgepad.sh          # Linux / macOS 一键启动脚本
├── GUIDE.md                   # 新手详细使用教程
└── LICENSE                    # MIT 开源协议
```

---

## 开源协议

本项目基于 [MIT License](./LICENSE) 开源。
