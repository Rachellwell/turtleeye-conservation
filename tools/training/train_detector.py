"""Environment/config-driven YOLO detector training entry point (example).

All private paths, architecture choices and numeric hyper-parameters live in a
local YAML file (see ``configs/training.example.yaml``) and are excluded from
version control via ``*.local.*``. This script intentionally contains no
dataset paths, class catalogues, weights names, image sizes, learning rates or
epoch counts.

Usage (from the repository root):
    cp configs/training.example.yaml configs/training.local.yaml
    # edit configs/training.local.yaml
    python tools/training/train_detector.py --config configs/training.local.yaml

Optional CBAM layers:
    Set ``use_cbam: true`` and point ``model`` at your own Ultralytics-style
    architecture YAML containing ``[-1, 1, CBAM, []]`` lines. Also set
    ``TURTLEYE_CBAM_REDUCTION`` and ``TURTLEYE_CBAM_KERNEL_SIZE`` in ``.env``.
    See ``tools/training/README.md`` for the placeholder mechanism and caveats.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from typing import Any, Dict

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

PATH_KEYS = {"data", "project", "pretrained"}


def load_dotenv_if_present(path: Path) -> None:
    if not path.is_file():
        return
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(path, override=False)


def _resolve_path(value: str, config_dir: Path) -> str:
    p = Path(value).expanduser()
    if p.is_absolute():
        return str(p)
    # Paths written relative to the repo root are the documented convention;
    # fall back to config-dir-relative if that is where the file actually is.
    root_candidate = REPO_ROOT / p
    if root_candidate.exists():
        return str(root_candidate.resolve())
    return str((config_dir / p).resolve())


def load_training_config(config_path: Path) -> Dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as handle:
        cfg = yaml.safe_load(handle) or {}
    if not isinstance(cfg, dict):
        raise ValueError("training config must be a mapping")

    missing = [
        key
        for key in ("model", "use_cbam", "train")
        if cfg.get(key) in (None, "", {})
    ]
    if missing:
        raise ValueError(
            "replace the placeholders in the training config before running: "
            + ", ".join(missing)
        )
    if not isinstance(cfg["train"], dict):
        raise ValueError("'train' must be a mapping of Ultralytics train arguments")

    config_dir = config_path.parent
    cfg["model"] = _resolve_path(str(cfg["model"]), config_dir)

    train: Dict[str, Any] = dict(cfg["train"])
    for key in PATH_KEYS & train.keys():
        if train[key] not in (None, ""):
            train[key] = _resolve_path(str(train[key]), config_dir)

    missing_train = [
        key
        for key in ("data", "epochs", "imgsz", "batch", "device")
        if train.get(key) in (None, "")
    ]
    if missing_train:
        raise ValueError(
            "set these required train fields in your local config: "
            + ", ".join(missing_train)
        )
    cfg["train"] = train
    return cfg


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--config",
        required=True,
        help="Path to a local YAML training config (e.g. configs/training.local.yaml)",
    )
    args = parser.parse_args(argv)

    config_path = Path(args.config).expanduser().resolve()
    if not config_path.is_file():
        parser.error(f"config file not found: {config_path}")

    load_dotenv_if_present(REPO_ROOT / ".env")
    cfg = load_training_config(config_path)

    model_path = Path(cfg["model"])
    if not model_path.is_file():
        raise FileNotFoundError(f"model config/weights not found: {model_path}")

    try:
        from ultralytics import YOLO
    except ImportError as exc:  # pragma: no cover - depends on local environment
        raise SystemExit(
            "ultralytics is not installed; install it locally (it is not a "
            "runtime dependency of the API)."
        ) from exc

    use_cbam = bool(cfg["use_cbam"])
    if use_cbam:
        from cbam_patch import finalize_cbam, install_cbam_placeholder

        install_cbam_placeholder()

    model = YOLO(str(model_path))
    if use_cbam:
        finalize_cbam(model)

    project = cfg.get("project")
    if project not in (None, ""):
        model_path_override = _resolve_path(str(project), config_path.parent)
        cfg["train"]["project"] = model_path_override

    print(f"[train_detector] use_cbam={use_cbam} model={model_path.name}")
    model.train(**cfg["train"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
