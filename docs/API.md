# API 说明

服务端入口：`services/api/main.py`，默认监听 `http://127.0.0.1:8000`（本地开发）。交互式 OpenAPI 文档位于 `/docs`。

- 除 `/`、`/api/health`、`/api/knowledge`、`/api/auth/login` 外，其余接口需要请求头 `Authorization: Bearer <token>`。
- 错误响应统一格式：`{"detail": {"code": "<机器可读代码>", "message": "<中文提示>"}}`。
- 以下示例中的 token、记录 ID、置信度均为演示值或占位值，不包含任何真实数据。

## 1. 公共接口

### `GET /`

```json
{
  "name": "TurtleEye API",
  "version": "0.1.0",
  "docs": "/docs",
  "demo_mode": true,
  "inference_enabled": false
}
```

### `GET /api/health`

```json
{"status": "ok", "demo_mode": true, "inference_enabled": false}
```

### `GET /api/knowledge`

返回 `{"items": [...]}`。每个条目包含：

| 字段 | 类型 | 说明 |
| --- | --- | --- |
| `id` | string | 唯一标识 |
| `title` | string | 标题 |
| `category` | string | 分类 |
| `emoji` | string | 图标字符（前端使用 Emoji，不加载图片） |
| `summary` | string | 摘要 |
| `sections` | array | `[{heading, body}]`，正文段落 |

当前内容为 8 篇保守科普（基础认知、龟蛋观察、禁止放生、观赏伦理、救助、识别结果解读、数据隐私、项目说明）；不包含具体物种清单、精确地点或未经核实的统计数字。

## 2. 登录

### `POST /api/auth/login`

请求体：

```json
{"code": "<wx.login 返回的临时 code 或演示 code>"}
```

校验：`code` 必填、去空白后非空、长度 1–256。

- **演示模式**（默认）：不调用微信接口；由 code 的哈希派生 `demo_` 前缀用户标识；返回 `demo_mode: true`。
- **非演示模式**：要求 `WX_APPID` 与 `WX_SECRET` 已配置；服务端调用微信 `code2session`；配置缺失返回 503，微信诱导失败返回 401，**不会降级为演示身份**。

成功响应：

```json
{
  "token": "<server-issued-random-token>",
  "user": {"id": 1, "created_at": "2026-01-01T00:00:00+00:00"},
  "demo_mode": true
}
```

要点：

- 响应不包含 `openid`；`openid` 仅保存在服务端数据库中。
- 数据库只为用户保存当前 token 的 SHA-256 哈希；同一用户再次登录会签发新 token，旧 token 随即失效。
- 客户端应将 token 保存于本地存储并通过 Bearer 头发送；不要写入日志或分享给他人。

## 3. 识别与记录（需要鉴权）

### `POST /api/inference`

- 请求：`multipart/form-data`，文件字段名 `file`。
- 大小限制：`TURTLEYE_MAX_UPLOAD_MB`（默认 8 MB）；超限返回 413 `image_too_large`。
- 类型限制：按文件头仅接受 JPEG（`FF D8 FF`）与 PNG（`89 50 4E 47 0D 0A 1A 0A`）；其他返回 415 `unsupported_image_type`；空文件返回 400 `empty_file`。
- 图片仅在内存中处理，不落盘；不解析、不保存 EXIF/GPS。
- 演示模式：对合法 JPEG/PNG 返回显式的演示结果（`is_mock: true`），不使用任何真实模型或真实图片。
- 非演示模式但模型/标签表/输入尺寸/阈值未完整配置：返回 503 `model_not_configured`；模型运行失败返回 500 `inference_failed`。

演示模式成功响应示例（同时是写入数据库并返回的记录）：

```json
{
  "id": 1,
  "user_id": 1,
  "object_type": "演示目标",
  "species": "示例物种（演示模式）",
  "confidence": 0.0,
  "confidence_percent": 0,
  "confidence_level": "demo",
  "confidence_label": "演示模式",
  "protection_level": "待鉴定",
  "advice": "当前为演示模式，未加载真实识别模型。本结果仅用于验证登录、上传、记录与反馈流程，不代表任何真实物种判断。",
  "model_version": "demo-no-model",
  "is_mock": true,
  "feedback": null,
  "created_at": "2026-01-01T00:00:00+00:00"
}
```

真实推理成功时 `confidence_level` 为 `high` / `medium` / `low`（对应 `confidence_label` 分别为“高置信”“中置信”“低置信”），`is_mock` 为 `false`；当所有候选都低于最低阈值时返回 `object_type: "未检测到目标"`、`confidence_percent: 0`、`confidence_level: "low"`、`protection_level: "不适用"`。

> 接口永远不返回图片 URL、原图内容、边界框、经纬度或 GPS 字段。

### `GET /api/records`

查询参数：`limit`（1–100，默认 20）、`offset`（>=0，默认 0）。仅返回当前用户记录，按 `id` 降序。

```json
{
  "items": [ { "id": 1, "species": "示例物种（演示模式）", "confidence_level": "demo", "is_mock": true } ],
  "total": 1,
  "limit": 20,
  "offset": 0
}
```

（实际条目包含与上节记录相同的全部字段。）

### `GET /api/records/{record_id}`

返回单条记录；不存在或不属于当前用户时返回 404 `not_found`。

### `POST /api/records/{record_id}/feedback`

请求体：`{"feedback": "correct" | "wrong" | "unsure"}`。其他取值返回 422。成功返回更新后的完整记录；记录不存在或不属于当前用户返回 404。

### `GET /api/stats`

```json
{"total": 1, "correct": 1, "wrong": 0, "unsure": 0}
```

## 4. 常见错误码

| HTTP | `code` | 场景 |
| --- | --- | --- |
| 400 | `invalid_code` | 登录 code 为空白 |
| 400 | `empty_file` | 上传文件为空 |
| 400 | `invalid_image` | 真实推理路径下图片无法解码 |
| 401 | `unauthorized` | 缺少/无效 Bearer token，或 token 已被新登录替换 |
| 401 | `wechat_login_failed` | 非演示模式微信 code2session 未通过 |
| 404 | `not_found` | 记录不存在或不属于当前用户 |
| 413 | `image_too_large` | 上传超过大小上限 |
| 415 | `unsupported_image_type` | 文件头不是 JPEG/PNG |
| 422 | —（FastAPI 校验错误） | 请求体/查询参数不合法（如 feedback 非白名单值） |
| 500 | `inference_failed` | 推理过程异常 |
| 503 | `wechat_not_configured` | 非演示模式缺少 `WX_APPID` / `WX_SECRET` |
| 503 | `model_not_configured` | 非演示模式缺少模型配置、权重文件或运行时依赖 |
