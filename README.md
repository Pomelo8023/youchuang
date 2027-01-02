<div align="center">
  <img src="docs/banner.svg" alt="柚创 YouChuang — 本地优先的 AI 视频与多模态创作工作台" width="100%">
</div>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.10%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="FastAPI" src="https://img.shields.io/badge/FastAPI-0.100%2B-009688?style=flat-square&logo=fastapi&logoColor=white">
  <img alt="Vue" src="https://img.shields.io/badge/Vue-3-42B883?style=flat-square&logo=vuedotjs&logoColor=white">
  <img alt="Backend Tests" src="https://img.shields.io/badge/Tests-pytest-2e7d32?style=flat-square&logo=pytest&logoColor=white">
  <a href="https://github.com/Pomelo8023/youchuang/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Pomelo8023/youchuang/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License" src="https://img.shields.io/badge/License-MIT-3da639?style=flat-square">
  <img alt="Platform" src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux%20%7C%20macOS-0078D6?style=flat-square">
</p>

<p align="center">
  <a href="https://github.com/Pomelo8023/youchuang/releases/latest"><img alt="Download Windows EXE" src="https://img.shields.io/badge/Download-Windows%20EXE%20%E2%80%94%20%E5%85%8D%E5%AE%89%E8%A3%85%E5%8D%B3%E7%94%A8-7A9B7A?style=for-the-badge&logo=windows&logoColor=white"></a>
  <a href="https://github.com/Pomelo8023/youchuang/releases/tag/v1.3.0-android"><img alt="Download Android APK" src="https://img.shields.io/badge/Download-Android%20APK%20%28arm64%29-3DDC84?style=for-the-badge&logo=android&logoColor=white"></a>
  <a href="https://github.com/Pomelo8023/youchuang"><img alt="GitHub Stars" src="https://img.shields.io/github/stars/Pomelo8023/youchuang?style=for-the-badge&logo=github&color=E89A5E"></a>
</p>

<p align="center">
  <b>本地优先 · 无广告 · 像 App 一样干净的 AI 创作工作台</b><br>
  灵感对话 → 图片 / 视频生成 → 短剧 / 多镜头 / 数字人 / 诗歌流水线 → 配音字幕合成 · 电脑与局域网手机端通用
</p>

<p align="center">
  <a href="#desktop-exe">⬇️ 桌面版下载</a> ·
  <a href="#quickstart">🚀 快速开始</a> ·
  <a href="#what">✨ 这是什么</a> ·
  <a href="#features">🎯 核心亮点</a> ·
  <a href="#preview">📱 界面预览</a> ·
  <a href="#arch">🧠 架构说明</a> ·
  <a href="#models">🎛️ 模型与供应商</a> ·
  <a href="#deploy">🌐 服务器部署</a> ·
  <a href="#android">🤖 Android APK</a> ·
  <a href="#security">🔐 安全说明</a>
</p>

<div align="center">
  <img src="docs/preview.png" alt="柚创 YouChuang 桌面与手机端界面预览" width="100%">
</div>

---

<a id="what"></a>
## ✨ 这是什么

**柚创（YouChuang）** 是一套运行在你自己电脑或服务器上的 AI 创作工作台（FastAPI + Vue 3）。它解决的是很多网页版套壳工具的共同痛点：**满屏广告、所有控件挤在一个页面、配色和弹窗割裂、API Key 要交给别人托管**。

柚创把界面做成了干净的「聊天 + 创作台 + 我的」三栏 App 结构，同时把后端做成了可并行的任务流水线引擎：

- **纯净无广告**：没有任何弹窗广告、推广位或第三方统计脚本（GA 默认完全关闭，只有你自己设置环境变量才会启用）。
- **本地优先**：用户数据、任务记录、生成产物和配置文件保存在你自己的机器上，Key 由你自己填写和管理。
- **前端零 Node 可跑**：仓库已提交构建好的 `static/` 前端产物，clone 下来装好 Python 依赖即可直接启动；二次开发时再跑 Vite 构建。
- **多模型供应商**：支持 Agnes 系列模型、Infistar 网关与自定义 OpenAI 兼容网关，可按用途分开配置聊天 / 图片 / 视频 Key 与 Base URL。

> 说明：代码开源免费（MIT），但调用第三方模型 API 产生的额度或费用取决于对应服务商（如 Agnes、Infistar 或你自己的网关），与开源项目本身无关。

---

<a id="features"></a>
## 🎯 核心亮点

| 模块 | 功能说明 |
| --- | --- |
| 💬 **灵感对话（类豆包交互）** | AI 回复无气泡纯文本流、820px 居中阅读列，自带灵感提示卡；支持对话生成视频提示词与快捷创作 |
| 🎨 **全能创作台** | 图片生成、简单视频、图生视频、关键帧动画、多参考图、创意长视频等模式统一表单，三列工具卡直达任务列表 / 风格预设 / 画廊 |
| 📸 **图片生成与参考图** | 尺寸档位（1K–4K）、比例、张数与风格选择，支持最多 5 张参考图，后台队列异步生成不阻塞请求 |
| 🎛️ **模型参数能力表** | `core/model_capabilities.py` 统一管理各模型支持的时长、比例、首尾帧、参考音频等能力；前端按模型动态渲染参数，后端兜底裁剪，避免发出上游不支持的参数 |
| 🔀 **多供应商与排队策略** | 支持内置 Agnes、Infistar、自定义 OpenAI 兼容网关；预置豆包 Seedance、Wan、即梦、MiniMax H3 等展示项；排队中可切换「智能切换 / 只等 2.5 / 改用 2.0」策略，续传失败任务 |
| 🎬 **短剧创作工作台** | 独立的短剧创作页（`ShortDramaPage`），从剧本故事、角色场景拆镜到分镜生成与成片串联 |
| 🎞️ **四条专业视频流水线** | 多镜头（`multi_scene.py`）、创意稿件（`manuscript_video.py` + `creative/`）、数字人/主播口播（`anchor_video.py`）、诗歌视频（`poetry_video.py`），统一继承 `BasePipeline` |
| ⏸️ **检查点暂停与恢复** | 流水线支持检查点暂停（`CheckpointPause`），手动确认分步产物后再继续，也可在中断后恢复 |
| 🔊 **配音、字幕与合成** | Edge-TTS 免费语音合成、音色目录、SRT 字幕生成与烧录、水印开关、MoviePy 隔离临时音频合成（并发不串音） |
| 📡 **实时进度与后台队列** | WebSocket 实时进度推送 + 断线指数退避重连，页面隐藏时暂停轮询；任务离开页面云端继续跑，支持停止、续传、删除与模型切换 |
| 📲 **多端与多语言** | 响应式桌面/移动界面、**墨绿抹茶暗色 + 暖纸亮色**双主题、本地圆体字体；内置多语言 i18n 懒加载；支持局域网手机浏览器直接访问，或使用内置后端的独立 Android APK |
| 🖥️ **桌面版体验** | Windows 免安装 EXE：启动画面 + 无黑框控制台 + 系统托盘图标（左键打开、右键退出）+ 自动打开浏览器，配置/作品/日志全部保存在 exe 同级目录 |

---

<a id="preview"></a>
## 📱 界面预览

> 电脑端与手机端共用同一套界面：**墨绿暗色 / 暖纸亮色**双主题、无气泡宽文字对话；手机连同一 Wi-Fi 打开地址即可使用。

### 🖥️ 桌面端

**灵感对话 · 无 AI 气泡，宽文字更顺眼**

![聊天首页 · 无气泡宽文字对话](docs/screenshot-chat.png)

**全能创作台 · 三列工具卡 + 动态参数面板**

![创作台 · 模式切换与动态参数](docs/screenshot-studio.png)

**我的 · 头像卡 + 双列设置入口**

![我的页 · API 配置与模型选择](docs/screenshot-profile.png)

### 📱 手机端（局域网 / APK 通用）

![手机端界面 · 聊天首页 / 创作台 / 我的](docs/preview-mobile.png)

<details>
<summary>查看单张手机端原始截图</summary>

![手机端聊天首页](docs/screenshot-mobile-chat.png)

![手机端创作台](docs/screenshot-mobile-studio.png)

![手机端我的页](docs/screenshot-mobile-profile.png)

</details>

---

<a id="desktop-exe"></a>
## 💻 Windows 桌面版（免安装 EXE，双击即用）

不想配置 Python 和 FFmpeg 环境？可以直接使用打包好的 Windows 桌面版：

1. 在 [GitHub Releases](https://github.com/Pomelo8023/youchuang/releases/latest) 下载 `YouChuang-windows-x64.zip`（约 119 MB，内含 Python 运行时与 FFmpeg，无需安装任何环境）。
2. 解压到**桌面或 D 盘**（不要放进需要管理员权限的 `C:\Program Files`）。
3. 双击文件夹里的 **`YouChuang.exe`**：先出现品牌启动画面，几秒后自动打开默认浏览器进入创作界面（没有黑色控制台窗口）。
4. 启动后程序常驻**系统托盘**（右下角柚子图标）：左键重新打开页面，右键「退出柚创」才会真正停止服务。
5. 首次运行若出现蓝色 SmartScreen 提示，点击「更多信息 → 仍要运行」；若需手机连同一 Wi-Fi 访问，防火墙弹窗请勾选「专用网络」并允许。
6. 打开网页「我的 → 密钥管理 / 模型选择 / 供应商与付费模型」，直接填写你的模型 Key 即可开始使用。

**便携设计**：所有配置（`.youchuang_config/`）、作品（`.working_dir/`）和日志（`logs/`）都保存在 `YouChuang.exe` 同级目录，重启不丢；搬电脑直接整文件夹复制即可。默认端口 8765 被占用时会自动顺延到空闲端口，实际地址会记在 `logs/stdio.log` 里。

也可以自己打包源码：安装依赖后执行 `powershell -ExecutionPolicy Bypass -File scripts/build_exe.ps1`（脚本会用 `scripts/make_desktop_assets.py` 生成图标与启动画面，再交给 PyInstaller 打包；也可直接用 `python desktop_launcher.py` 运行桌面启动器）。EXE 自检：`YouChuang.exe --self-test --no-browser`，结果写入同级 `logs/selftest.json`。

---

<a id="quickstart"></a>
## ⬇️ 快速开始（本地运行）

### 环境要求

- **Python 3.10+**
- **ffmpeg**（视频拼接与音频处理依赖；Windows 可 `winget install Gyan.FFmpeg`，Linux `sudo apt install ffmpeg`）
- 可选：**Node.js 20+**（只有修改前端源码重新构建时才需要，普通运行不用装）

### 方式一：一键脚本（推荐新手）

| 平台 | 启动方式 | 默认端口 |
| --- | --- | --- |
| Windows | 双击 `start.bat`（自动建 `.venv`、装依赖、启动并打开浏览器） | `8765` |
| Windows（免建 venv） | 双击 `start_local_server.bat`（用已有 `.venv` 或系统 `python` 运行） | `8766`（可用环境变量 `PORT` 覆盖） |
| Linux / macOS | `chmod +x start.sh && ./start.sh` | `8765` |

启动后在浏览器打开 `http://localhost:8765`。

### 方式二：手动运行

```bash
# 1. 克隆仓库
git clone https://github.com/Pomelo8023/youchuang.git
cd youchuang

# 2. 创建并激活虚拟环境
python -m venv .venv
# Windows: .venv\Scripts\activate
# Linux/macOS:
source .venv/bin/activate

# 3. 安装依赖
pip install -r requirements.txt

# 4.（可选）配置 .env，也可稍后在网页「我的 → API 配置」里填 Key
cp .env.example .env

# 5. 启动服务（默认仅本机 127.0.0.1:8765；需要手机/局域网访问时显式设置 HOST=0.0.0.0）
python server.py
```

### 同一局域网用手机访问

电脑启动后保持运行，手机连**同一个 Wi-Fi**，浏览器访问：

```
http://电脑局域网IP:8765
```

> Windows 首次局域网访问如果打不开，检查 Windows 防火墙是否放行了 Python/对应端口的入站连接。

---

<a id="models"></a>
## 🎛️ 模型与供应商配置

进入「**我的 → 密钥管理 / 模型选择 / 供应商与付费模型 / 模型地址**」即可在页面上完成配置：

1. **密钥管理**：聊天、图片、视频可分别添加多把 Key，支持单 Key 测试、编辑、删除和自动轮换；服务端也可通过 `.env` 的 `YOUCHUANG_API_KEY`（及 `_2`、`_3`）提供默认 Key。
2. **模型与地址**：默认 Agnes 地址推荐 `https://apihub.agnes-ai.cn/v1`；文本、图片、视频模型名与 Base URL 均可分别填写（默认文本 `agnes-3.0-flash`、图片 `agnes-image-2.5-flash`、视频 `agnes-video-2.5-flash`，以官方当前可用模型为准）。
3. **Infistar / 第三方付费网关**：在「供应商与付费模型」里选择 `https://infistar.ai/v1`、`https://infistar.cc/v1`，或填入你自己的 OpenAI 兼容接口地址和 Key。模型能力表对非内置模型按通用视频网关参数渲染，首尾帧与参考音频支持情况以网关实际实现为准。
4. **管理员权限**：修改全局配置（模型、域名、水印、额度、供应商、工作区等）需要本机请求或管理员令牌；公网部署请设置强密码 `YOUCHUANG_ADMIN_PASSWORD`。非本机请求**默认锁定全局 Key**（聊天、提示词、短剧解析等），仅本机或管理员可用；如确实需要家庭/团队共享，显式设置 `YOUCHUANG_GLOBAL_KEY_LOCKDOWN=0`。
5. **接口文档保护**：设置 `YOUCHUANG_API_TOKEN`（APK 默认）或 `YOUCHUANG_DISABLE_DOCS=1` 后，`/docs`、`/redoc`、`/openapi.json` 自动关闭。
6. **Android 独立版**：APK 内置 Python/FastAPI 后端与 FFmpeg，默认在本机 `127.0.0.1:8765` 启动，直接打开即用，无需在 WebView 控制台改地址；局域网手机浏览器访问电脑端时，电脑端需显式设置 `HOST=0.0.0.0`，非本机请求默认锁定全局 Key（可在电脑端登录管理员，或显式设置 `YOUCHUANG_GLOBAL_KEY_LOCKDOWN=0` 允许共享）。

---

<a id="arch"></a>
## 🧠 架构与目录说明

```mermaid
flowchart LR
    A["桌面浏览器 / 手机浏览器 / APK"] --> B["Vue 3 + Vite 前端<br/>聊天 · 创作台 · 短剧页 · 我的"]
    B -->|REST /api| C["FastAPI 服务 server.py"]
    B <-->|WebSocket /ws 进度推送| C
    C --> D["任务队列与 TaskManager<br/>限流 / 额度 / 并发信号量"]
    D --> E["流水线层 BasePipeline<br/>短剧 · 多镜头 · 稿件 · 主播 · 诗歌"]
    C --> F["模型参数能力表<br/>model_capabilities.py"]
    E --> G["模型网关层 core/api<br/>Agnes / Infistar / 自定义兼容接口"]
    E --> H["音频 TTS 与字幕<br/>Edge-TTS · SRT"]
    E --> I["合成器 core/compositor<br/>MoviePy 隔离合成 · 水印 · 拼接"]
    G --> J[("本地工作目录 .working_dir/<br/>任务产物与中间文件")]
    I --> J
    J -->|视频/图片流式回放| B
```

```text
youchuang/
├── server.py                  # FastAPI 入口、中间件、静态资源挂载与 uvicorn 启动
├── desktop_launcher.py        # 桌面版启动器（启动画面 / 托盘图标 / 自动开浏览器 / --self-test）
├── youchuang.spec             # PyInstaller 打包配置（onedir 绿色版，无控制台窗口）
├── core/
│   ├── api/                   # 模型 HTTP 会话、重试、网关调用
│   ├── audio/                 # Edge-TTS 语音合成与音色目录
│   ├── compositor/            # 视频拼接、字幕烧录、水印、MoviePy 隔离输出
│   ├── pipelines/             # 多镜头/稿件/主播/诗歌/简单/创意视频流水线
│   ├── screenwriter/          # 故事、角色、场景编剧辅助
│   ├── model_capabilities.py  # 各模型参数能力表（前后端共用裁剪规则）
│   └── task_manager.py        # 任务状态机与并发管理
├── web/
│   ├── routes/                # chat / image / video / task / config / gallery / ws 等路由
│   └── security.py            # 本机判断、Origin 校验、请求限流等安全辅助
├── frontend/                  # Vue 3 + TypeScript + Vite + Capacitor 源码
├── static/                    # 已构建的前端产物（直接运行无需 Node）与本地字体
├── resource/                  # 字幕烧录字体与预设资源
├── deploy/nginx_youchuang.conf # Nginx 反代参考（含 WebSocket 与 SSE 配置）
├── scripts/
│   ├── build_exe.ps1          # 一键打包 Windows EXE（准备 ffmpeg → 生成图标/启动画面 → PyInstaller → zip）
│   ├── make_desktop_assets.py # 生成深色圆角应用图标与 640×360 启动画面
│   └── ...                    # 清理旧任务、回归脚本等运维工具
├── tests/                     # pytest 测试集（390+ 项，含安全/配置/路径回归）
├── frontend/tests/            # Node 前端回归测试（Token 注入约束与版本一致性）
└── .github/workflows/ci.yml   # CI：pytest + 前端类型检查、回归测试与构建
```

---

<a id="deploy"></a>
## 🌐 部署到自己的服务器（含宝塔）

1. 将整个项目上传到服务器（例如 `/www/wwwroot/youchuang`），安装 `python3`、`python3-venv` 和 `ffmpeg`。
2. 用 `start.sh` 或进程守护工具（systemd / supervisor / 宝塔 Python 项目管理器）运行 `server.py`，保持后端监听本机或内网端口（默认 `8765`）。建议生产环境绑定本机回环：
   ```bash
   HOST=127.0.0.1 PORT=8765 .venv/bin/python server.py
   ```
3. 在宝塔网站配置文件中，参考 `deploy/nginx_youchuang.conf` 替换 `location` 规则：
   - `/ws/` 单独反代并带上 `Upgrade` / `Connection "upgrade"` 头，`proxy_read_timeout 3600s`；
   - `/api/` 关闭 `proxy_buffering` 和 `proxy_request_buffering`（保证 SSE 流式聊天与大文件上传顺畅），`client_max_body_size 50m`；
   - 其余路径统一反代到 `http://127.0.0.1:8765`。
4. 保存后执行 `nginx -t && nginx -s reload`。**请用 HTTPS 域名访问**：代码中的 HSTS 与 WebSocket `wss://` 自适应在 HTTPS 站点下工作更稳定，且避免浏览器拦截混合内容。

---

<a id="dev"></a>
## 🛠️ 二次开发与测试

```bash
# 后端测试（安装开发依赖后）
pip install -r requirements.txt -r requirements-dev.txt
python -m pytest -p no:cacheprovider

# 前端开发与构建
cd frontend
npm ci
npm run dev          # 开发模式（已配置 /api 与 /ws 代理到本地后端）
npm run build:check  # 类型检查 + 生产构建，输出到 ../static
```

仓库内置了 `scripts/ci.example.yml` 模板（含后端 `pytest` 与前端 `npm run build:check` 双任务）。推送到 `.github/workflows/` 需要令牌具备 `workflow` 权限，因此首次开源发布暂存为示例；需要开启云端自动测试时，将其复制为 `.github/workflows/ci.yml` 提交推送即可。

---

<a id="android"></a>
## 🤖 Android APK（独立运行版）

可直接下载 [v1.2.8 Android APK](https://github.com/Pomelo8023/youchuang/releases/tag/v1.3.0-android)（`youchuang-v1.3.0-arm64-release.apk`，仅 `arm64-v8a`，Android 9+）。

APK 已内置 Python/FastAPI/uvicorn 后端、WebView 前端与 FFmpeg，首次启动完成初始化后在「我的 → 密钥管理」填入 Key 即可独立使用，不依赖电脑或远程服务器。Release 版已开启代码压缩、`allowBackup=false`、`usesCleartextTraffic=false`、Android Keystore 配置加密和每次启动随机生成的本机接口 Token。

从源码构建（需 JDK 21、Android SDK、Node 20+）：

```bash
cd frontend
npm ci
npm run lint
npm run build:mobile
npx cap sync android
cd android
./gradlew assembleRelease
```

发布签名读取 `frontend/android/keystore.properties` 与对应 keystore；两者已被 `.gitignore` 忽略，禁止提交。调试构建可使用 `./gradlew assembleDebug`。

---

<a id="security"></a>
## 🔐 安全与隐私说明

1. **绝不要上传的文件**（已在 `.gitignore` 中忽略）：`.env`、`.youchuang_config/`、`.working_dir/`、`logs/`、`frontend/android/youchuang-release.keystore`、`frontend/android/keystore.properties`。
2. **Key 存储方式**：Android APK 使用 Android Keystore 的 AES-256-GCM 加密整个 `.youchuang_config/config.json`；Windows/Linux/macOS 服务端以 `0600` 权限保存 JSON，仍属本机明文，请勿分享配置目录。配置文件损坏或解密失败时会自动备份为 `config.json.corrupt-*.bak`，并在修复或删除原文件前阻止覆盖写入，避免静默丢失密钥。
3. **统计与外部上报**：默认不加载任何 Google Analytics 或其他埋点脚本；只有构建者主动设置 `VITE_GA_MEASUREMENT_ID` 环境变量重新构建前端时才会启用统计。模型生成请求仅发往你配置的模型接口地址。
4. **公网安全建议**：服务端默认只监听本机 `127.0.0.1`；需要手机/局域网访问时显式设置 `HOST=0.0.0.0`，非本机请求默认锁定全局 Key、启用管理员校验与按 IP/用户的每日额度；上传图片会校验真实格式与大小（单张≤20MB），上传目录中的文件需签名或本机/管理员访问，并会按 `YOUCHUANG_UPLOAD_TTL_DAYS`（默认 30 天）自动清理；用户密码采用 60 万次 PBKDF2 迭代并自动迁移旧哈希。直接暴露到公网时还须设置强 `YOUCHUANG_ADMIN_PASSWORD`、开启 HTTPS、通过 Nginx 限流，并设置 `YOUCHUANG_DISABLE_DOCS=1`。
5. **成本与观测**：可设置 `YOUCHUANG_MODEL_PRICES`（JSON，例：`{"happywan":0.41,"image":0.1}`）覆盖参考单价，设置 `YOUCHUANG_TASK_BUDGET_CNY` / `YOUCHUANG_DAILY_BUDGET_CNY` 开启单任务/每日预算拦截；外部调用重试与估算成本记录在配置目录 `cost_events.jsonl`，`/api/metrics` 返回任务状态、失败原因 Top、磁盘占用与成本汇总。
5. **上游与第三方**：模型接口与内容审核政策由对应服务商决定，请遵守其使用条款；生成内容的合规责任由使用者自行承担。

---

## 🙏 致谢与许可证

- 本项目部分基础模块源自开源项目 [lcy362/agnes-video-generator](https://github.com/lcy362/agnes-video-generator)（MIT License），在此感谢原作者；在此基础上重构了界面与交互、多供应商网关、参数能力表、图片异步队列、安全与权限边界及多条视频流水线。本仓库 `LICENSE` 同时保留上游与后续贡献者的版权声明。
- 界面使用「寒蝉全圆体（ChillRoundF）」圆体字体（免费可商用，作者 ChillFish），字体来源说明见 `static/fonts/README.md`。
- 仓库托管在 GitHub 上：`Pomelo8023/youchuang`。

本项目代码采用 **[MIT License](LICENSE)** 开源，欢迎 Star、Issue 与 PR。
