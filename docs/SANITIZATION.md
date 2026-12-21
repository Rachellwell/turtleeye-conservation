# 脱敏、隔离与重建清单

本文记录从原始代码目录（`gui`、`TurtleEye-WeChat-Starter`）和文档目录（`龟文档`、`out`、`old`）重建本仓库时的处置方式。原始目录保持只读、未被修改；本仓库是独立新建的干净目录与全新 Git 历史。

## 1. 总体盘点（整合前）

子系统 D 的只读盘点（清单不进入本仓库）结果：

| 项目 | 数值 |
| --- | --- |
| 文件总数 | 197,627 |
| 总大小 | 122,580,430,882 字节（约 122.58 GB） |
| 分类数量（code / config / doc / data / image / weight / secret / archive / audio / video / font / other） | 76,804 / 581 / 1,280 / 25,140 / 37,215 / 174 / 13 / 279 / 95 / 29 / 378 / 55,639 |
| 高风险资产 | 图片 37,215 个（约 90.4 GB）；数据 25,140 个（约 3.96 GB）；权重 174 个（约 5.51 GB） |
| 凭据/证书类文件 | 13 个（5 个项目内 `.env`/SSL 私钥，8 个随依赖存在的 CA 证书包） |
| 数据库文件 | 24 个，全部排除 |
| 重复文件 | 11,011 个（约 25.55 GB），其中 `gui/project_upload` 全部 32 个文件与 `gui/project` 镜像重复 |
| 候选代码（include + sanitize） | 495 个（最终仅重写保留必要部分） |

说明：盘点过程中还发现 `old/` 下存在体积很大的虚拟环境、浏览器配置与历史压缩包；这些目录整体排除。上述数字仅作审计记录，盘点清单、CSV 与原始审计报告全部留在仓库外。

## 2. 处置分类定义

- **排除**：不复制进重建目录，`.gitignore` 覆盖同类路径/后缀。
- **隔离**：保留在原始目录或本地私有位置，极端敏感项不进入任何暂存区；本仓库无对应文件。
- **改写**：基于原有技术逻辑重新实现或重写文案，去除硬编码、私有参数与隐私；不是简单字符串替换。
- **新增**：原项目缺失但开源仓库需要的文件（LICENSE、`.env.example`、发布门禁、CI、合成数据脚本等）。

## 3. 文件级处置清单

### 3.1 原始代码目录 — 凭据与配置

| 原始位置 / 模式 | 处置 | 说明 |
| --- | --- | --- |
| `gui/project/.env`、`TurtleEye-WeChat-Starter/backend/.env`、`*.env`、`*.env.*`（`.env.example` 除外） | 隔离，不复制 | 含明文微信 AppID/AppSecret、数据库或服务地址；已按泄露处理，需轮换 |
| `TurtleEye-WeChat-Starter/start-demo.bat` 等启动脚本中的 AppID/AppSecret/环境变量 | 不复制 | 改写为 README 中的环境变量说明与 `.env.example`（仅变量名） |
| `*.pem`、`*.key`、`*.p12`、`*.pfx`、`*.jks`、SSL 证书/私钥目录 | 隔离，不复制 | 原服务端或依赖附带的私钥与证书 |
| `project.private.config.json`、`*.local.*`、`config.local.*` | 不复制 | 微信开发者工具私有配置与本地覆盖配置；`.gitignore` 排除 |
| `gui/project/config.py`、训练脚本中的 Windows 绝对路径与数据集路径 | 不复制 | 重新实现为环境变量/本地 YAML 驱动 |
| 任何含真实 AppID 的 `project.config.json` | 改写 | 仅保留 `"appid": "touristappid"` 与公开项目名 |
| 小程序 `utils/config.js` 中的真实环境域名、局域网/公网 IP、端口 | 改写 | 改为 `dev`（本机回环）、`lan`（`REPLACE_ME_LAN_IP`）、`prod`（`REPLACE_ME_API_HOST`）占位，默认 `dev` |
| 服务端 `WX_APPID` / `WX_SECRET` 硬编码 | 改写 | 统一由服务端环境变量读取，`WX_SECRET` 不进入小程序端 |

### 3.2 原始代码目录 — 数据、图片、权重与训练产物

| 原始位置 / 模式 | 处置 | 说明 |
| --- | --- | --- |
| 数据集、清洗/标注目录（`dataclean/`、`datanew/` 等） | 排除 | 真实观测图片、标签、划分表，全部保留本地 |
| `*.db`、`*.sqlite*`、`*.csv`、`*.tsv`、`*.xlsx`、`*.parquet`、`*.jsonl` | 排除 | 观测数据库、导出表与统计表 |
| `*.wav`、`*.mp3`、`*.m4a`、`*.mp4` 等音视频 | 排除 | 监测录音/视频与演示材料 |
| `*.jpg`、`*.jpeg`、`*.png`、`*.webp`、`*.bmp`、`*.gif`、`*.svg`、`*.ico` 等图片/图标 | 排除 | 含照片、截图、示意图、头像（如原始 `touxiang.jpg`）；仓库零图片 |
| `*.pt`、`*.pth`、`*.onnx`、`*.tflite`、`*.h5`、`*.ckpt`、`*.safetensors` 等权重/模型 | 排除 | 含原始 `best.onnx` 等；模型权重不在开源范围 |
| `runs/`、`weights/`、`models/`、`checkpoints/`、结果 CSVs、混淆矩阵、训练曲线图 | 排除 | 训练输出与可反推参数的指标文件 |
| `gui/project_upload/` | 排除（整目录） | 与 `gui/project` 重复的 32 个文件（含权重/配置副本） |
| `gui/project/README.md`、训练脚本中记录的准确率/指标与关键超参数 | 不复制 | 仅保留重写的训练工具说明；原指标不公开 |
| 上传目录（`uploads/`、`exports/` 等）与其中的文件 | 排除 | 用户上传原图、导出数据 |
| `_audit/`、临时脚本、`.venv/`、Chrome profile、压缩包 | 排除 | 本地审计与运行态产物，不进入仓库历史 |

### 3.3 原始训练代码 — 改写为「仅逻辑」

| 原始内容 | 处置 | 本仓库对应物 |
| --- | --- | --- |
| 硬编码数据/模型路径、图像尺寸、epoch、batch、学习率、CBAM 参数、类别名 | 不复制 | `configs/training.example.yaml`、`configs/dataset.example.yaml` 仅保留 `null` 与 `REPLACE_ME` 占位 |
| 依赖复制/修改 Ultralytics `parse_model` 的 CBAM 补丁 | 改写 | `tools/training/cbam_patch.py`：占位 `CBAM` 模块 + 构建后替换，通道数与核大小从环境变量读取 |
| `train_all.py`、`train.py` 等训练入口 | 改写 | `tools/training/train_detector.py`：由本地 YAML 驱动，不含任何真实超参数 |
| `config.py` 与物种映射表 | 不复制 | `config/species.example.json` 仅保留占位标签结构 |
| 训练 README 中的模型版本、精度与硬件信息 | 不复制 | `tools/training/README.md` 改写为工具机制与注意事项，不含原始指标 |

### 3.4 服务端与小程序代码 — 改写要点

| 文件（本仓库路径） | 处置 | 主要修改 |
| --- | --- | --- |
| `services/api/main.py` | 重写 | 统一端点与响应格式；token 只存哈希；上传流式限长与文件头校验；演示/真实双路径；错误体统一 `code/message` |
| `services/api/database.py` | 重写 | 仅保留 `users` 与 `records` 两表；不含图片路径、GPS、设备字段；按用户隔离 |
| `services/api/settings.py` | 重写 | 所有关键参数无默认值；越界校验；支持 `.env`；CORS 默认关闭 |
| `services/api/model_service.py` | 重写 | 演示结果显式 `is_mock=true`；真实推理需完整本地配置；仅输出 top-1 结论，不暴露边框/位置 |
| `services/api/wechat.py` | 重写 | 仅服务端调用 `code2session`；失败抛统一异常，不降级 |
| `services/api/content/knowledge.json` | 重写 | 8 篇保守科普；删除未验证的物种数量、温度/孵化参数、法律断言与具体地点建议 |
| `apps/miniprogram/pages/index/index.js` / `.wxml` / `.wxss` | 重写/改写 | 使用实际 API 路径；删除 `dev-code` 回退；删除前端硬编码的百分数阈值（等级由服务端返回）；增加 `is_mock` 演示提示；无本地图片 |
| `apps/miniprogram/pages/history/history.js` / `.wxml` / `.wxss` | 改写 | 删除 `image_full_url` 等图片字段；Emoji + CSS 缩略图；字段映射到后端实际返回；无 token 不弹错误提示 |
| `apps/miniprogram/pages/detail/detail.js` / `.wxml` / `.wxss` | 改写 | 删除 `image_full_url` 展示；增加 CSS 渐变头图与 Emoji；删除无来源的 `corrected_label`/`reviewer_note` 逻辑；加入免责声明 |
| `apps/miniprogram/pages/knowledge/knowledge.js` / `.wxml` | 重写/改写 | 读取 `data.items`；分类动态生成；删除“近20 龟蛋种类/近20 幼体龟种类”等无依据统计与死链；本地兜底压缩为 4 条通用提示 |
| `apps/miniprogram/utils/api.js` | 改写 | 统一错误消息解析；401 清除会话；上传 401 处理；不再拼接 `${baseUrl}/image_full_url` |
| `apps/miniprogram/app.js` | 改写 | 去除无依据统计与版本/配置，改为开源示例版本 `0.3.0` |
| `apps/miniprogram/project.config.json` | 改写 | AppID 改为 `touristappid`，项目描述改为开源示例 |
| `apps/miniprogram/app.json`、`app.wxss`、`custom-tab-bar/*`、页面 `.json` | 保留/检查 | 未发现凭据或本地图片引用；底栏使用 Emoji |

### 3.5 原始文档目录

| 原始位置 | 处置 | 说明 |
| --- | --- | --- |
| `龟文档/` 全部内容 | 不复制 | 多时段策划书、任务书、开题/毕业材料、评审意见、汇报稿；含姓名、学校、单位、签名与内部数据风险 |
| `out/` 全部内容 | 不复制 | 渲染稿、汇报文件、截图与重复草稿 |
| `old/` 全部内容 | 不复制 | 历史版本、早期实现、定位/巡护相关描述、图片与数据；`out` 与 `old` 无逐字节重复 |
| 原始文档中的示意图、流程图、截图 | 不复制 | 本仓库仅保留 Mermaid 文字图与 Markdown 表格 |
| 原始文档中的姓名、学号、学校、指导教师、合作单位、联系人、手机号、邮箱、签名、证件 | 不删除源文件，但全部隔离 | 仓库不出现任何此类信息 |
| 原始文档中的物种精确位置、产卵场/巢穴 GPS、巡护路线、红外相机点位、迁徙点位 | 隔离 | 仓库文档只保留通用原则与“县级/管理网格级”建议，不含具体坐标、地名或点位 |
| 原文档中的预算、进度、评审分数、未公开数据 | 不复制 | 与开源技术实现无关 |

### 3.6 测试与示例

| 项目 | 处置 |
| --- | --- |
| 测试中的模型输入尺寸/阈值示例 | 使用与原始项目无关的任意夹具值，仅用于验证配置解析逻辑；不代表任何真实阈值 |
| 合成图片生成器 | 新增；纯标准库生成 PNG，无 EXIF/GPS，输出目录被忽略 |
| `.env.example` | 新增；仅变量名与公开默认值，敏感变量为空 |
| 发布门禁、CI、LICENSE、文档 | 新增/重写 |

## 4. 发布前检查

每次推送前执行并保留输出：

```bash
git ls-files
python scripts/release_check.py --history --tests
git log --all --stat
```

通过标准：

- `git ls-files` 中无数据、图片、音视频、数据库、权重、私钥、`.env`、本地配置、缓存；
- 全仓库及提交历史敏感模式扫描零命中；
- 无真实姓名、学号、学校、手机号、邮箱、精确位置坐标；
- 新克隆环境可按 README 在演示模式下跑通测试与接口流程；
- 原始源目录中曾出现的明文 AppSecret 已由持有者更换（见 `docs/SECURITY.md`）。
