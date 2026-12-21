#!/usr/bin/env python3
"""Pre-push release gate for the TurtleEye open-source repository.

Checks only files tracked by git (or all files if no git repository exists):
  1. No observation data, images, media, databases, weights, secrets/env files.
  2. No hardcoded-looking credentials, private keys, personal phone/ID/email
     patterns, or non-placeholder IPv4 addresses.
  3. No local image/asset references in front-end source files.
  4. Required project files exist.

Optional:
  --history  also scan committed diffs (git log -p --all) for secret patterns.
  --tests    also run the pytest suite.

Exit code 0 means every executed check passed. Findings are printed with
file names and line numbers; sensitive values are redacted.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Iterable, List, Tuple

REQUIRED_FILES = (
    "README.md",
    "LICENSE",
    ".gitignore",
    ".env.example",
    "requirements.txt",
    "services/api/main.py",
    "services/api/settings.py",
    "services/api/database.py",
    "services/api/model_service.py",
    "services/api/wechat.py",
    "services/api/content/knowledge.json",
    "scripts/generate_mock_data.py",
    "apps/miniprogram/app.json",
    "apps/miniprogram/project.config.json",
    "apps/miniprogram/utils/config.js",
    "apps/miniprogram/pages/index/index.wxml",
    "tests/test_api_demo.py",
)

FORBIDDEN_SUFFIXES = {
    ".db", ".sqlite", ".sqlite3", ".csv", ".tsv", ".xlsx", ".xls", ".parquet",
    ".jsonl", ".pkl", ".pickle", ".npy", ".npz", ".wav", ".mp3", ".m4a",
    ".flac", ".ogg", ".mp4", ".mov", ".avi",
    ".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp", ".tif", ".tiff", ".heic",
    ".psd", ".svg", ".ico",
    ".pt", ".pth", ".onnx", ".tflite", ".h5", ".hdf5", ".ckpt", ".safetensors",
    ".weights", ".engine", ".bin", ".pb", ".caffemodel",
    ".pem", ".key", ".p12", ".pfx", ".jks",
}
ALLOWED_ENV_EXAMPLE = {".env.example"}
FORBIDDEN_NAMES = {
    "project.private.config.json", "id_rsa", "id_ed25519", "credentials.json",
    ".env", "config.local.js", "config.local.json", "config.local.py",
}
FORBIDDEN_PARTS = {
    "__pycache__", "node_modules", "dist", "build", "data", "datasets",
    "dataclean", "uploads", "exports", "runs", "weights", "models", "checkpoints",
    ".venv", "venv", ".pytest_cache", "_audit", "_work",
}

SECRET_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("wechat appsecret assignment", re.compile(r"(?i)appsecret\s*[:=]\s*['\"][0-9a-f]{16,}['\"]")),
    ("wx secret assignment", re.compile(r"(?i)wx_secret\s*=\s*['\"][A-Za-z0-9]{16,}['\"]")),
    ("github classic token", re.compile(r"gh[pousr]_[A-Za-z0-9]{36,}")),
    ("github fine-grained token", re.compile(r"github_pat_[A-Za-z0-9_]{40,}")),
    ("openai-style api key", re.compile(r"sk-[A-Za-z0-9]{24,}")),
    ("aws access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("private key block", re.compile("-----BEGIN " + r"[A-Z ]*PRIVATE KEY-----")),
    ("database url with password", re.compile(r"(?i)(mysql|postgres|postgresql|mongodb|redis)://[^/\s:@]+:[^/\s@]+@")),
    ("generic hardcoded secret", re.compile(r"(?i)\b(api_key|apikey|secret_key|access_token|password)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")),
]

PII_PATTERNS: List[Tuple[str, re.Pattern[str]]] = [
    ("email address", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("long numeric id (possible student id)", re.compile(r"(?<![0-9A-Za-z])20[0-9]{8,10}(?![0-9A-Za-z])")),
    ("chinese mobile number", re.compile(r"(?<![0-9])1[3-9][0-9]{9}(?![0-9])")),
    ("chinese resident id pattern", re.compile(r"(?<![0-9])[1-9][0-9]{5}(19|20)[0-9]{2}(0[1-9]|1[0-2])(0[1-9]|[12][0-9]|3[01])[0-9]{3}[0-9Xx](?![0-9])")),
]

IPV4_RE = re.compile(r"(?<![0-9.])((?:[0-9]{1,3}\.){3}[0-9]{1,3})(?![0-9.])")
ALLOWED_IPS = {"127.0.0.1", "0.0.0.0"}

LOCAL_ASSET_RE = re.compile(
    r"(?i)(?<![:/\w])(?:[\w.@~-]+/)*[\w.@~-]+\.(?:png|jpe?g|gif|webp|bmp|svg|ico)\b"
)
FRONTEND_SUFFIXES = {".html", ".htm", ".wxml", ".wxss", ".css", ".js", ".ts", ".vue", ".jsx", ".tsx"}
TEXT_SUFFIXES = {
    ".py", ".md", ".txt", ".json", ".js", ".ts", ".wxml", ".wxss", ".css",
    ".html", ".yml", ".yaml", ".toml", ".ini", ".cfg", ".sh", ".bat", ".ps1",
    ".example", ".gitignore", ".env.example", "",
}
MAX_TEXT_BYTES = 2 * 1024 * 1024


def redact(value: str) -> str:
    value = value.strip()
    if len(value) <= 6:
        return "***"
    return value[:3] + "***" + value[-2:]


def list_files(repo_root: Path) -> List[Path]:
    try:
        result = subprocess.run(
            ["git", "ls-files", "-z"],
            cwd=repo_root,
            capture_output=True,
            check=True,
        )
        raw = result.stdout.decode("utf-8", errors="replace")
        files = [repo_root / item for item in raw.split("\0") if item]
        return sorted(files)
    except (OSError, subprocess.CalledProcessError):
        files = []
        for path in repo_root.rglob("*"):
            if path.is_file() and ".git" not in path.parts:
                files.append(path)
        return sorted(files)


def check_paths(repo_root: Path, files: Iterable[Path]) -> List[str]:
    findings: List[str] = []
    for path in files:
        rel = path.relative_to(repo_root)
        rel_posix = rel.as_posix()
        name = path.name
        suffix = path.suffix.lower()

        if rel_posix == ".env.example":
            pass
        elif name == ".env" or name.startswith(".env.") or suffix in {".env"}:
            findings.append(f"FORBIDDEN env file: {rel_posix}")
        if name in FORBIDDEN_NAMES and name not in ALLOWED_ENV_EXAMPLE:
            findings.append(f"FORBIDDEN file name: {rel_posix}")
        if suffix in FORBIDDEN_SUFFIXES:
            findings.append(f"FORBIDDEN binary/data suffix: {rel_posix}")
        if any(part in FORBIDDEN_PARTS for part in rel.parts[:-1]):
            findings.append(f"FORBIDDEN directory in tracked path: {rel_posix}")
        if name.lower().endswith((".local.js", ".local.json", ".local.py", ".local.ts")):
            findings.append(f"FORBIDDEN local config: {rel_posix}")
    return findings


def iter_text_lines(path: Path) -> Iterable[Tuple[int, str]]:
    try:
        if path.stat().st_size > MAX_TEXT_BYTES:
            return
        text = path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return
    for number, line in enumerate(text.splitlines(), start=1):
        yield number, line


def check_content(repo_root: Path, files: Iterable[Path]) -> List[str]:
    findings: List[str] = []
    for path in files:
        rel = path.relative_to(repo_root).as_posix()
        suffix = path.suffix.lower()
        is_text = suffix in TEXT_SUFFIXES or path.name in {".gitignore", ".env.example", "LICENSE"}
        if not is_text or suffix in FORBIDDEN_SUFFIXES:
            continue
        for number, line in iter_text_lines(path):
            for label, pattern in SECRET_PATTERNS:
                match = pattern.search(line)
                if match:
                    findings.append(f"SECRET[{label}] {rel}:{number} -> {redact(match.group(0))}")
            for label, pattern in PII_PATTERNS:
                match = pattern.search(line)
                if match:
                    findings.append(f"PII[{label}] {rel}:{number} -> {redact(match.group(0))}")
            for match in IPV4_RE.finditer(line):
                ip = match.group(1)
                octets = [int(part) for part in ip.split(".")]
                if any(part > 255 for part in octets):
                    continue
                if ip not in ALLOWED_IPS:
                    findings.append(f"IP[{ip}] {rel}:{number}")
            if suffix in FRONTEND_SUFFIXES or path.name.endswith((".wxml", ".wxss")):
                for match in LOCAL_ASSET_RE.finditer(line):
                    findings.append(
                        f"LOCAL_ASSET[{match.group(0)}] {rel}:{number}"
                    )
    return findings


def check_example_env(files: Iterable[Path]) -> List[str]:
    findings: List[str] = []
    for path in files:
        if path.name != ".env.example":
            continue
        for number, line in iter_text_lines(path):
            stripped = line.strip()
            if not stripped or stripped.startswith("#") or "=" not in stripped:
                continue
            key, value = stripped.split("=", 1)
            key = key.strip()
            value = value.strip()
            if not re.fullmatch(r"[A-Z0-9_]+", key):
                findings.append(f"BAD_ENV_KEY .env.example:{number}")
            if not value:
                continue
            allowed_public = {
                "TURTLEYE_DEMO_MODE": {"true", "false"},
                "TURTLEYE_DB_PATH": {"services/api/data/turtleeye.db"},
                "TURTLEYE_KNOWLEDGE_PATH": {"services/api/content/knowledge.json"},
                "TURTLEYE_MAX_UPLOAD_MB": {"8"},
                "TURTLEYE_WX_API_BASE": {"https://api.weixin.qq.com"},
            }
            if key not in allowed_public or value not in allowed_public.get(key, set()):
                findings.append(
                    f"ENV_EXAMPLE_VALUE key={key} on .env.example:{number} (must stay blank/placeholder)"
                )
    return findings


def check_history(repo_root: Path) -> List[str]:
    findings: List[str] = []
    try:
        result = subprocess.run(
            ["git", "log", "--all", "-p", "--no-color"],
            cwd=repo_root,
            capture_output=True,
        )
    except OSError:
        return ["HISTORY unavailable: git not found"]
    if result.returncode != 0:
        return []
    text = result.stdout.decode("utf-8", errors="replace")
    current_file = "unknown"
    for line in text.splitlines():
        if line.startswith("+++ b/"):
            current_file = line[6:]
            continue
        if not line.startswith("+") or line.startswith("+++"):
            continue
        added = line[1:]
        for label, pattern in SECRET_PATTERNS:
            match = pattern.search(added)
            if match:
                findings.append(f"HISTORY_SECRET[{label}] {current_file} -> {redact(match.group(0))}")
    return findings


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--history", action="store_true", help="Scan committed diffs too.")
    parser.add_argument("--tests", action="store_true", help="Run pytest after static checks.")
    args = parser.parse_args()

    repo_root = args.repo_root.resolve()
    files = list_files(repo_root)
    rel_names = {path.relative_to(repo_root).as_posix() for path in files}

    findings: List[str] = []
    for required in REQUIRED_FILES:
        if required not in rel_names:
            findings.append(f"MISSING_REQUIRED {required}")

    findings.extend(check_paths(repo_root, files))
    findings.extend(check_content(repo_root, files))
    findings.extend(check_example_env(files))
    if args.history:
        findings.extend(check_history(repo_root))

    print(f"Release gate: scanned {len(files)} tracked file(s) in {repo_root}")
    if findings:
        print(f"FAIL: {len(findings)} finding(s)")
        for item in findings:
            print(f"  - {item}")
        return 1
    print("PASS: no forbidden files, secret patterns, PII patterns, IPs or local asset refs found")

    if args.tests:
        print("Running pytest...")
        proc = subprocess.run([sys.executable, "-m", "pytest"], cwd=repo_root)
        if proc.returncode != 0:
            print("FAIL: pytest returned a non-zero exit code")
            return proc.returncode
        print("PASS: pytest suite green")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
