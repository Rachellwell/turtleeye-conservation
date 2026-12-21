# TurtleEye · 龟类保护识别与科普小程序（开源技术实现）

简体中文 | [English](README.en.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![WeChat Mini Program](https://img.shields.io/badge/WeChat-Mini%20Program-07C160?logo=wechat&logoColor=white)](#小程序端)
[![CI](https://github.com/Rachellwell/turtleeye-conservation/actions/workflows/ci.yml/badge.svg)](https://github.com/Rachellwell/turtleeye-conservation/actions/workflows/ci.yml)
[![Last Commit](https://img.shields.io/github/last-commit/Rachellwell/turtleeye-conservation)](https://github.com/Rachellwell/turtleeye-conservation/commits/main)

> 面向龟类保护科普与早期阶段辅助识别的开源技术原型：**只开源技术与实现，不包含任何真实观测数据、图片、模型权重、关键参数、密钥或个人隐私。**

TurtleEye 将“微信小程序 + FastAPI 服务端 + 可选本地 ONNX 推理 + 可选训练工具”整合为一个可复现的最小系统。仓库默认以**演示模式（demo mode）**运行：无需真实数据、图片、权重或微信凭据，即可跑通登录、上传（合成图片）、识别结果记录、用户反馈与科普内容展示的完整流程；所有看似“识别结果”的演示输出都会明确标注为 `is_mock: true`，不会伪造真实物种判断。

## 先看预览

<p align="center">
  <img src="https://raw.githubusercontent.com/Rachellwell/Rachellwell/main/promo/turtleeye-preview.png" alt="TurtleEye 微信小程序界面示意：识别入口、演示模式标识与最近识别示例" width="100%">
</p>

<p align="center"><sub>项目预览图 · 界面示意，非真机截图；实际页面以 <code>apps/miniprogram</code> 代码为准</sub></p>

## 立即跑起来（演示模式，默认）

**要求：** Python 3.10+。不需要真实图片、模型权重或微信凭据。

**Windows PowerShell**

```powershell
git clone https://github.com/Rachellwell/turtleeye-conservation.git
cd turtleeye-conservation
py -m venv .venv; .\.venv\Scripts\Activate.ps1
python -m pip install -r services/api/requirements-dev.txt
uvicorn services.api.main:app --reload --port 8000
```

**macOS / Linux**

```bash
git clone https://github.com/Rachellwell/turtleeye-conservation.git
cd turtleeye-conservation
python3 -m venv .venv && source .venv/bin/activate
python -m pip install -r services/api/requirements-dev.txt
uvicorn services.api.main:app --reload --port 8000
```

服务启动后，打开 <http://127.0.0.1:8000/docs> 查看接口，或访问 <http://127.0.0.1:8000/api/health> 确认服务状态。

小程序端用微信开发者工具导入 `apps/miniprogram`。`utils/config.js` 的 `dev` 环境默认指向本机 `http://127.0.0.1:8000`，本地调试无需改仓库配置。演示模式下所有识别结果均带 `is_mock=true`，仅用于流程验证。

**如果这个项目对你有帮助，点一个 ⭐ Star 能让更多关注龟类保护与隐私设计的人看到；欢迎提 issue 或 PR。**

---

## 一、为什么做这个项目（龟类保护公益背景）

龟类（尤其是淡水龟与海龟）面临栖息地破碎化、非法捕捉与交易、巢址干扰等多重压力。早期阶段（龟蛋、幼体龟）的公众识别与科普，能够帮助发现者做出“不打扰、不捕捉、报告专业机构”的正确选择，也能降低因误判导致的二次伤害。

与此同时，**物种精确位置本身就是风险**：栖息地、产卵场、巢穴、巡护路线、红外相机点位和迁徙点位一旦公开，可能被用于盗猎或非法采集。因此，本项目在工程设计上坚持三条底线：

1. **不采集精确位置**：记录只保存识别结论与用户反馈，不保存原图、不保存 GPS 或地图点位；
2. **只做辅助提示**：识别结果仅供科普与初步参考，不构成物种鉴定、执法或放生依据；
3. **最小化公开面**：历史观测数据、图片、模型权重、识别阈值、训练超参数与任何凭据都不进入版本库。

> 说明：本仓库是技术实现与流程演示，不提供“完整识别模型产品”。模型权重与关键参数不在开源范围，请自行训练或通过 GitHub Issues 联系作者。

---

## 二、特性

- **微信小程序端**（原生 WXML/WXSS/JS，无第三方 UI 依赖）
  - 识别页：拍照/相册选图、本地上传、演示模式提示、置信度分级展示、用户反馈（正确 / 错误 / 不确定）；
  - 记录页：轻量列表、以 Emoji 与 CSS 代替图片缩略图、明确区分真实结果与演示结果；
  - 详情页：记录详情、保护建议、复核说明、免责声明；
  - 科普页：从后端读取内容、分类筛选、失败时使用内置保守兜底文案；
  - 界面不含任何本地图片资源（CSS、Emoji、内联 SVG 风格元素实现）。
- **FastAPI 服务端**
  - 演示模式开箱即用（无模型、无外部服务、无微信凭据）；
  - 微信登录由服务端完成 `code2session` 换取 `openid`，`WX_SECRET` 永不进入小程序端；
  - 登录态为服务端随机 token，数据库只保存 token 哈希；同一微信用户重新登录会使旧 token 失效；
  - 用户数据按 `user_id` 隔离；反馈只接受白名单取值；
  - 图片仅在内存中校验与处理，不落盘、不提供静态文件访问；
  - 可选的本地 ONNX 推理（权重、标签表、输入尺寸与阈值全部由本地环境变量提供）。
- **显式的演示/合成数据**
  - `scripts/generate_mock_data.py` 使用 Python 标准库生成确定性、无 EXIF/GPS 的合成 PNG，写入被 `.gitignore` 排除的目录；
  - 演示结果 `confidence_level="demo"`、`is_mock=true`，前端显示“演示模式”提示。
- **训练工具（仅逻辑）**
  - `tools/training/train_detector.py`：由本地 YAML 驱动的 Ultralytics 训练入口，仓库内不含数据集路径与超参数；
  - `tools/training/cbam_patch.py`：通过占位模块为 Ultralytics YAML 模型注入 CBAM 的可选工具，通道缩减比与卷积核大小从环境变量读取；
  - 示例配置只保留结构与 `REPLACE_ME` 占位符。
- **隐私与发布门禁**
  - `.gitignore` 覆盖数据、图片、权重、数据库、`.env`、缓存、构建产物；
  - `scripts/release_check.py` 对 `git ls-files` 清单执行文件名/后缀、密钥模式、PII 模式、非本机 IP、前端本地图片引用等检查，并支持扫描提交历史与运行测试；
  - `.github/workflows/ci.yml` 在每次 push / pull request 时自动运行测试与发布门禁。

---

## 三、系统架构

```mermaid
flowchart LR
    subgraph MP["apps/miniprogram 微信小程序"]
        UI["页面：识别 / 记录 / 详情 / 科普"]
        APIJS["utils/api.js<br/>请求封装 / token"]
        CFG["utils/config.js<br/>环境占位配置"]
        UI --> APIJS
        APIJS --> CFG
    end

    subgraph SVC["services/api FastAPI"]
        AUTH["POST /api/auth/login"]
        INF["POST /api/inference"]
        REC["GET /api/records<br/>GET /api/records/{id}"]
        FB["POST /api/records/{id}/feedback"]
        STATS["GET /api/stats"]
        KNOW["GET /api/knowledge"]
        DB[("SQLite 本地数据库<br/>gitignored")]
        MS["ModelService"]
    end

    WX["微信 code2session<br/>仅非演示模式"]
    ONNX["本地 ONNX 权重 + 物种标签<br/>不在仓库，gitignored"]
    MOCK["scripts/generate_mock_data.py<br/>合成 PNG，仅本地生成"]

    APIJS -->|"HTTPS / 本机 HTTP"| AUTH
    APIJS -->|"multipart 图片，不落盘"| INF
    APIJS --> REC
    APIJS --> FB
    APIJS --> STATS
    APIJS --> KNOW

    AUTH -->|"非演示模式"| WX
    AUTH --> DB
    INF --> MS
    MS -->|"demo 模式"| DEMO["显式演示结果<br/>is_mock=true"]
    MS -->|"可选真实推理"| ONNX
    INF --> DB
    REC --> DB
    FB --> DB
    STATS --> DB
    MOCK -.->|"本地手动上传验证"| UI
```

**数据流要点**

1. 小程序调用 `wx.login` 获取临时 `code`，发送到 `POST /api/auth/login`；服务端在演示模式外调用微信 `code2session` 换取 `openid`，签发随机 token。
2. 选图后调用 `POST /api/inference`，服务端限制大小并校验文件头（仅接受 JPEG / PNG）；图片字节只在内存中用于演示或本地 ONNX 推理，不写入数据库或磁盘。
3. 结果写入 SQLite 的 `records` 表（仅结论字段、模型版本、`is_mock` 标记与时间），返回前端展示。
4. 用户反馈写入同一记录的 `feedback` 字段；统计接口按用户聚合。
5. 原始图片、GPS、设备信息、精确点位一律不进入数据模型。

---

## 四、目录结构

```text
turtleeye-conservation/
├─ .github/workflows/ci.yml        # CI：合成数据 → 发布门禁 → 测试
├─ .env.example                    # 仅变量名与占位值，无任何真实密钥/参数
├─ .gitignore                      # 数据/图片/权重/密钥/缓存排除规则
├─ LICENSE                         # MIT
├─ README.md
├─ requirements.txt                # 指向 services/api/requirements.txt
├─ pytest.ini
├─ apps/
│  └─ miniprogram/                 # 原生微信小程序（无本地图片资源）
│     ├─ app.js / app.json / app.wxss
│     ├─ custom-tab-bar/           # 自定义底栏（Emoji）
│     ├─ pages/index/              # 识别页
│     ├─ pages/history/            # 记录页
│     ├─ pages/detail/             # 详情页
│     ├─ pages/knowledge/          # 科普页
│     ├─ utils/api.js              # 请求封装
│     ├─ utils/config.js           # 占位配置（dev/lan/prod）
│     └─ project.config.json       # appid=touristappid
├─ services/api/
│  ├─ main.py                      # FastAPI 应用与路由
│  ├─ settings.py                  # 环境变量配置（frozen dataclass）
│  ├─ database.py                  # SQLite 持久化
│  ├─ model_service.py             # 演示/ONNX 推理（可选）
│  ├─ wechat.py                    # 服务端 code2session
│  ├─ content/knowledge.json       # 保守科普文案（无具体物种/地点数据）
│  ├─ requirements.txt             # 运行依赖
│  ├─ requirements-dev.txt         # 测试依赖
│  └─ requirements-model.txt       # 可选 ONNX 依赖
├─ config/
│  └─ species.example.json         # 物种标签表结构示例（占位标签）
├─ configs/
│  ├─ dataset.example.yaml         # 数据集 YAML 模板（占位路径）
│  └─ training.example.yaml        # 训练配置模板（数值全部 null/占位）
├─ scripts/
│  ├─ generate_mock_data.py        # 合成 PNG 生成器（无 EXIF）
│  └─ release_check.py             # 发布门禁检查
├─ tests/                          # pytest 用例
├─ tools/training/
│  ├─ train_detector.py            # YAML 驱动的训练入口（仅逻辑）
│  ├─ cbam_patch.py                # CBAM 占位注入（参数来自 env）
│  └─ README.md
└─ docs/
   ├─ PROJECT_OVERVIEW.md          # 背景、目标、演进、架构与边界
   ├─ API.md                        # 接口说明
   ├─ SECURITY.md                   # 安全与隐私说明
   ├─ SANITIZATION.md               # 脱敏与隔离清单
   └─ DECISIONS.md                  # 决策日志
```

---

## 五、快速开始（无真实数据即可跑通）

### 1. 环境要求

- Python 3.10 及以上（已在 Python 3.12 上验证）
- Git
- 微信开发者工具（可选，仅用于预览小程序界面；不填 AppID 也可使用测试号/游客模式）

### 2. 克隆与安装

```powershell
git clone https://github.com/Rachellwell/turtleeye-conservation.git
cd turtleeye-conservation

python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r services/api/requirements-dev.txt
```

### 3. 准备本地环境变量（仅演示模式可留空）

```powershell
# Windows PowerShell
Copy-Item .env.example .env
# macOS / Linux
# cp .env.example .env
```

演示模式是默认值（`TURTLEYE_DEMO_MODE=true`），`.env` 中所有敏感项保持为空即可启动。`.env` 已被 `.gitignore` 排除，不要提交。

### 4. 生成合成图片（可选，用于手动验证上传流程）

```powershell
python scripts/generate_mock_data.py
```

生成文件位于 `services/api/data/mock_images/`（已被忽略）：`synthetic_gradient.png`、`synthetic_checker.png`、`synthetic_noise.png` 以及 `synthetic_manifest.json`。它们是纯色/渐变/噪声占位图，**不是龟类照片，无 EXIF/GPS，也不代表任何真实观测**。

### 5. 运行测试与发布门禁

```powershell
python -m pytest -q
python scripts/release_check.py --tests
```

### 6. 启动服务端

```powershell
uvicorn services.api.main:app --reload --port 8000
```

- 接口文档：`http://127.0.0.1:8000/docs`
- 健康检查：`GET http://127.0.0.1:8000/api/health`
- 演示流程最小验证（PowerShell，上传合成图片）：

```powershell
$login = Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/auth/login `
  -ContentType 'application/json' -Body '{"code":"demo-code"}'
$headers = @{ Authorization = "Bearer $($login.token)" }
$png = Get-Item services/api/data/mock_images/synthetic_gradient.png
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/api/inference `
  -Headers $headers -Form @{ file = $png }
```

返回结果中 `is_mock` 为 `true`、`confidence_level` 为 `demo`、`confidence_percent` 为 `0`。

### 7. 小程序端（微信开发者工具）

1. 用微信开发者工具导入 `apps/miniprogram` 目录；
2. 本地调试使用 `utils/config.js` 的 `dev` 环境（默认 `http://127.0.0.1:8000`）；如真机调试，将 `lan` 改为本机局域网占位地址，或在开发者工具控制台执行：
   ```js
   wx.setStorageSync('api_base_url', 'https://REPLACE_ME_API_HOST')
   ```
3. 小程序端不保存 AppSecret。预览/发布前，请在微信公众平台把合法 HTTPS 请求域名加入“request 合法域名”，并把 `utils/config.js` 的 `CURRENT_ENV` 切换为 `prod`、填入自己的域名占位；
4. 真机调试的局域网地址与本机后端仅用于个人开发，不要写死到公开仓库。

---

## 六、环境变量说明

完整变量名见 [`.env.example`](.env.example)。所有“关键参数”（模型路径、标签表、输入尺寸、阈值、训练超参数、CBAM 参数）都没有仓库内默认值；未配置时服务端会明确返回配置缺失错误，而不是悄悄回落到某个调好的数值。

### 运行与演示

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TURTLEYE_DEMO_MODE` | `true` | 演示模式。为 `true` 时不需要模型、真实数据和微信凭据；演示结果明确标注 `is_mock=true` |
| `TURTLEYE_DB_PATH` | `services/api/data/turtleeye.db` | SQLite 路径（目录被 git 忽略） |
| `TURTLEYE_KNOWLEDGE_PATH` | `services/api/content/knowledge.json` | 科普内容 JSON 路径 |
| `TURTLEYE_CORS_ORIGINS` | 空 | 允许跨域的源，逗号分隔；为空时不启用 CORS 中间件 |
| `TURTLEYE_MAX_UPLOAD_MB` | `8` | 上传大小上限（MB） |

### 微信小程序登录（仅服务端持有）

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `WX_APPID` | 空 | 小程序 AppID；小程序端 `project.config.json` 仅保留公开占位 `touristappid` |
| `WX_SECRET` | 空 | 小程序 AppSecret，**只在服务端环境变量中配置**，严禁进入小程序代码或仓库 |
| `TURTLEYE_WX_API_BASE` | `https://api.weixin.qq.com` | 微信 API 基地址（测试可指向本地 mock 服务） |

### 可选真实推理（全部留空即不启用）

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TURTLEYE_TURTLE_MODEL_PATH` | 空 | 幼体龟 ONNX 权重本地路径（不入库） |
| `TURTLEYE_EGG_MODEL_PATH` | 空 | 龟蛋 ONNX 权重本地路径（不入库） |
| `TURTLEYE_SPECIES_CONFIG` | 空 | 本地物种标签表 JSON（结构参考 `config/species.example.json`，真实标签不入库） |
| `TURTLEYE_MODEL_INPUT_SIZE` | 空 | 模型输入边长（正整数） |
| `TURTLEYE_MODEL_CONF_THRESHOLD` | 空 | 最低置信度阈值（`0 < t <= 1`） |
| `TURTLEYE_CONF_HIGH_THRESHOLD` | 空 | “高置信”分级阈值，必须大于中置信阈值 |
| `TURTLEYE_CONF_MEDIUM_THRESHOLD` | 空 | “中置信”分级阈值 |
| `TURTLEYE_MODEL_VERSION` | 空 | 自定义模型版本字符串（显示用） |

真实推理启用条件：`TURTLEYE_DEMO_MODE=false`，且上述模型/标签/尺寸/三个阈值全部提供；同时需要 `pip install -r services/api/requirements-model.txt`。当前 ONNX 适配只读取模型输出的最佳单类候选（无 NMS、不返回边界框），接入自己的模型前请先核对输出张量格式；详见 `services/api/model_service.py` 顶部说明。

### 可选 CBAM 训练辅助

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `TURTLEYE_CBAM_REDUCTION` | 空 | 通道缩减比（正整数，私有参数，本地填写） |
| `TURTLEYE_CBAM_KERNEL_SIZE` | 空 | 空间注意力卷积核（奇数，私有参数，本地填写） |

训练数据集路径、架构 YAML、epoch、图像尺寸、batch、device 等全部放在本地 `configs/training.local.yaml`（被 `*.local.*` 规则忽略）；模板见 `configs/training.example.yaml`。`tools/training/README.md` 说明 CBAM 占位注入的机制与注意事项。

> 不要把真实的 `.env`、`configs/training.local.yaml`、标签表、权重或数据集放进仓库；`.gitignore` 已排除这些路径，但提交前仍应运行发布门禁。

---

## 七、接口速览

| 方法 | 路径 | 鉴权 | 说明 |
| --- | --- | --- | --- |
| `GET` | `/` | 否 | 服务信息、版本、`demo_mode`、`inference_enabled` |
| `GET` | `/api/health` | 否 | 健康检查 |
| `GET` | `/api/knowledge` | 否 | 科普内容 `{items: [...]}` |
| `POST` | `/api/auth/login` | 否 | 请求体 `{code}`；返回 `{token, user, demo_mode}` |
| `POST` | `/api/inference` | Bearer | multipart 字段 `file`；仅 JPEG/PNG；返回记录 |
| `GET` | `/api/records` | Bearer | 查询参数 `limit`（1–100，默认 20）、`offset`（默认 0） |
| `GET` | `/api/records/{id}` | Bearer | 记录详情，仅本人可见 |
| `POST` | `/api/records/{id}/feedback` | Bearer | 请求体 `{feedback}`：`correct` / `wrong` / `unsure` |
| `GET` | `/api/stats` | Bearer | 当前用户统计 `{total, correct, wrong, unsure}` |

错误响应统一为 `{"detail": {"code": "...", "message": "..."}}`。完整字段说明见 [`docs/API.md`](docs/API.md)。

---

## 八、数据、参数与图片不开源声明

本仓库**有意不包含**以下内容，且它们不属于开源范围：

| 类别 | 具体内容 | 处置 |
| --- | --- | --- |
| 观测数据 | 观测记录、巡护记录、样本库、数据库、导出表、标注文件、识别日志 | 全部留在本地；仓库只提供合成数据生成脚本 |
| 图片 | 照片、截图、示意图、缩略图、含 EXIF/GPS 的文件 | 零图片入库；前端仅用 CSS / Emoji / 运行时用户自选图预览；合成 PNG 只在本机生成 |
| 敏感位置 | 栖息地/产卵场/巢穴 GPS、巡护路线、红外相机点位、迁徙点位 | 数据模型不含位置字段；科普文案不含精确点位；后续如扩展仅采用县级或管理网格级聚合 |
| 模型与参数 | `.pt` / `.pth` / `.onnx` / `.tflite` / `.h5` 等权重、标签表、识别阈值/置信度、输入尺寸、训练超参数、CBAM 参数 | 不入库；全部改为本地 `.env` / `config.local.*` / 本地 YAML |
| 密钥与凭据 | API Key、Token、Secret、AppSecret、数据库连接串、账号密码、私钥 | 全部清除；示例配置只保留变量名；`release_check.py` 持续扫描 |
| 个人隐私 | 真实姓名、学号、学校、手机号、邮箱、指导教师、合作单位联系人、签名、证件、毕业材料 | 全部脱敏删除；作者署名仅使用 GitHub 昵称 `Rachellwell` |

**权重与关键参数不在开源范围，请自行训练或联系作者。** 原始项目的策划书、任务书、开题材料、历史版本设计稿和包含真实数据的文档均未纳入本仓库；仓库 `docs/` 仅保留重新编写的技术说明。

---

## 九、安全说明（重要）

1. **立即更换历史凭据**：整合前的本地源文件中曾出现明文微信 `AppID/AppSecret` 及本地环境配置（未复制进本仓库，本仓库历史从零创建）。按“凭据可能已暴露”处理：请立即在微信公众平台重置/更换对应的小程序 AppSecret，并检查任何曾推送过旧配置的远端仓库或压缩包；如旧仓库存在明文凭据，应同时吊销其他曾出现的 Token / API Key。
2. **不提交 `.env`**：`.env`、`config.local.*`、`project.private.config.json`、本地训练 YAML、标签表、权重、数据库均被忽略；CI 与本地发布门禁双重检查。
3. **AppSecret 只在服务端**：小程序端只调用 `wx.login` 获取临时 `code`；非演示模式下服务端统一向微信 `code2session` 换取 `openid`，失败直接返回 401，不降级、不伪造登录。
4. **图片不落盘**：上传图片只在内存中校验与推理；接口只返回结论字段，不返回或保存 `image_url` / `image_full_url`。生成合成图时只写 PNG 头与像素数据，不写 EXIF。
5. **位置最小化**：数据库与接口不含纬度/经度、GPS、地图或巡护字段；科普内容只给出“行政区/管理网格级”的报告建议，不鼓励公开具体巢址或坐标。
6. **发布前门禁**：`python scripts/release_check.py --history --tests` 必须全绿才允许推送。若公开后发现泄露：立即吊销相关凭据，删除仓库或重写历史并强制推送，保留本地备份与事件说明。

更多部署加固与漏洞报告方式见 [`docs/SECURITY.md`](docs/SECURITY.md)。

---

## 十、测试与质量门禁

- 本地测试：`python -m pytest -q`（覆盖演示模式全流程、鉴权与用户隔离、微信登录失败不降级、上传校验与大小限制、无模型配置时报错、合成 PNG 无 EXIF、配置校验等）。
- 发布门禁：`python scripts/release_check.py --history --tests`
  - 检查 `git ls-files` 清单中不存在数据/图片/音视频/权重/数据库/密钥等禁用后缀与目录；
  - 扫描密钥模式、PII 模式（邮箱、手机号、疑似学号/身份证）、非本机 IP、前端本地图片引用；
  - `--history` 扫描提交历史新增行中的密钥模式；`--tests` 运行 pytest。
- CI：`.github/workflows/ci.yml` 在 push / pull request 时自动安装依赖、生成合成图并运行门禁与测试。

---

## 十一、Roadmap

- [ ] 专家复核工作流：由保护机构人员复核疑似高置信结果，并导出匿名统计（需独立权限模型与审计日志）
- [ ] 县级/管理网格级聚合统计示例（绝不引入精确 GPS 存储或展示）
- [ ] 更完整的 ONNX 后处理与可替换模型适配说明
- [ ] 小程序端无障碍与多语言文案
- [ ] 可选管理端看板（纯读接口、聚合数据、无原始图片）
- [ ] 部署示例（反向代理、HTTPS、限流与备份脚本）

> 以上为计划项，未在本仓库中实现；欢迎通过 GitHub Issues 讨论优先级。

---

## 十二、License 与致谢

- 本仓库代码以 [MIT License](LICENSE) 开源，版权署名为 `TurtleEye Contributors`。
- 致谢：TurtleEye 项目原始文档与代码的贡献者（按隐私要求不列出真实姓名与单位）；FastAPI、Ultralytics、微信小程序开发者工具等开源与平台生态。
- 问题反馈与安全报告请通过本仓库的 GitHub Issues 提交；涉及敏感信息时请使用 GitHub 安全公告或仅提供最小复现，不要附带真实数据与凭据。
