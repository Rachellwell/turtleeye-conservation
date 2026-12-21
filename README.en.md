# TurtleEye

English | [简体中文](README.md)

**An open-source WeChat Mini Program + FastAPI prototype for turtle conservation education and early-stage identification support.**

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![WeChat Mini Program](https://img.shields.io/badge/WeChat-Mini%20Program-07C160?logo=wechat&logoColor=white)](#wechat-mini-program)
[![CI](https://github.com/Rachellwell/turtleeye-conservation/actions/workflows/ci.yml/badge.svg)](https://github.com/Rachellwell/turtleeye-conservation/actions/workflows/ci.yml)

> **Open code and implementation only.** This repository contains no real observation data, images, model weights, sensitive thresholds, credentials, or personal information.

<p align="center">
  <img src="https://raw.githubusercontent.com/Rachellwell/Rachellwell/main/promo/turtleeye-preview.png" alt="TurtleEye WeChat Mini Program interface concept: identify entry, demo-mode label, and sample recent result" width="100%">
</p>

<p align="center"><sub>Interface concept, not a device screenshot. Actual pages are defined by the code in <code>apps/miniprogram</code>.</sub></p>

TurtleEye combines a native WeChat Mini Program, a FastAPI service, optional local ONNX inference, and optional training utilities into one reproducible minimal system. It runs in **demo mode by default**: no real images, weights, or WeChat credentials are needed. Every simulated result is explicitly marked `is_mock: true`; demo output is never presented as a real species prediction.

## Quickstart (demo mode)

Requirements: Python 3.10+ (verified on Python 3.12), Git, and optionally WeChat DevTools to preview the mini program.

**Windows (PowerShell)**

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

- API docs: <http://127.0.0.1:8000/docs>
- Health check: <http://127.0.0.1:8000/api/health>
- Demo mode is the default (`TURTLEYE_DEMO_MODE=true`); sensitive environment variables may remain empty.
- Copy `.env.example` to `.env` only if you want to customize local settings. `.env` is gitignored.

### Optional: generate synthetic images

```bash
python scripts/generate_mock_data.py
```

This writes deterministic gradient/checker/noise PNGs to `services/api/data/mock_images/` (gitignored). They are placeholders for testing upload, not turtle photos and contain no EXIF/GPS data.

### WeChat Mini Program

1. Import `apps/miniprogram` in WeChat DevTools.
2. The `dev` environment in `apps/miniprogram/utils/config.js` already points to `http://127.0.0.1:8000`.
3. For device preview, replace the LAN placeholder in the same file, or override the API base in the DevTools console:

```js
wx.setStorageSync('api_base_url', 'https://REPLACE_ME_API_HOST')
```

## What is inside

- **WeChat Mini Program**: native WXML/WXSS/JS, no third-party UI dependency. Pages for identification, history, record detail, and conservation knowledge. The interface uses CSS, emoji, and inline SVG; no local image assets are required.
- **FastAPI service**: demo mode works out of the box; optional WeChat `code2session` login; server-side random tokens stored as hashes; per-user data isolation; uploaded images are validated and processed in memory and are not written to disk.
- **Privacy and release gates**: `.gitignore` excludes data, images, weights, databases, `.env`, caches, and build output. `scripts/release_check.py` scans tracked files for forbidden media/data suffixes, secret-like strings, PII patterns, non-local IPs, and front-end local asset references.
- **Optional local inference**: ONNX model path, label table, input size, and thresholds all come from local environment variables. No weights or thresholds are shipped.
- **Optional training utilities**: logic-only Ultralytics training entry point and a CBAM injection helper; example configs contain placeholders only.
- **Explicit demo/synthetic data**: the mock generator uses the Python standard library, and demo results carry `confidence_level="demo"` and `is_mock=true`.

## Architecture

```text
WeChat Mini Program
  └─ utils/api.js ── HTTP ──> FastAPI (services/api/main.py)
                                   ├─ auth / code2session
                                   ├─ inference (ModelService: demo or optional ONNX)
                                   ├─ records + feedback
                                   ├─ knowledge content
                                   └─ SQLite (local, gitignored)
```

Main routes include `/api/auth/login`, `/api/inference`, `/api/records`, `/api/records/{id}/feedback`, `/api/stats`, `/api/knowledge`, and `/api/health`. See the Chinese [README](README.md#七接口速览) and [docs/API.md](docs/API.md) for request/response details.

## Tests and release gate

```bash
python -m pytest -q
python scripts/release_check.py --tests
```

CI runs synthetic data generation, the release gate, and the test suite on every push and pull request.

## Data, privacy, and intended use

- The repository contains no real observation data, images, weights, precise locations, or personal data.
- Demonstration output is for workflow validation and conservation education only; it is not a species identification service, enforcement tool, or release/relocation decision.
- Real deployments require a governed local data process, expert review, and the security controls described in [docs/SECURITY.md](docs/SECURITY.md).
- The precise location of protected species is itself a risk. Do not publish nesting sites, habitat coordinates, or patrol routes.

## License

[MIT](LICENSE). If this project is useful to you, a ⭐ Star helps others working on turtle conservation and privacy-first engineering find it. Issues and pull requests are welcome.
