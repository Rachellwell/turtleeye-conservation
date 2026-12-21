"""On-demand ONNX inference for TurtleEye.

Design constraints:
- Model weights, label catalogues, input size and confidence thresholds are
  private configuration and are loaded from local paths / environment
  variables only. None of these values live in the repository.
- Core demo mode never imports heavy ML dependencies and never fabricates a
  real-looking species prediction.
- Only the top-1 class confidence is returned. Bounding boxes and any
  geospatial metadata are intentionally not exposed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from .settings import Settings


class ModelServiceError(RuntimeError):
    """Base error for inference-related failures."""


class ModelNotConfiguredError(ModelServiceError):
    """Raised when real inference is requested without complete config."""


class InvalidImageError(ModelServiceError):
    """Raised when uploaded bytes cannot be decoded as an image."""


class SpeciesConfigError(ModelServiceError):
    """Raised when the local species catalogue is missing or inconsistent."""


DEMO_RESULT: Dict[str, Any] = {
    "object_type": "演示目标",
    "species": "示例物种（演示模式）",
    "confidence": 0.0,
    "confidence_percent": 0,
    "confidence_level": "demo",
    "protection_level": "待鉴定",
    "advice": (
        "当前为演示模式，未加载真实识别模型。本结果仅用于验证登录、上传、"
        "记录与反馈流程，不代表任何真实物种判断。"
    ),
    "model_version": "demo-no-model",
    "is_mock": True,
}

NO_DETECTION_ADVICE = (
    "未检测到足够可信的目标。请尝试光线充足、主体清晰的近景照片；"
    "识别结果仅供参考，请以专业人员现场判断为准。"
)


@dataclass
class LoadedModel:
    group: str
    session: Any
    input_name: str
    classes: Dict[int, Dict[str, Any]]
    default_object_type: str
    model_version: str


class ModelService:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._loaded = False
        self._models: List[LoadedModel] = []

    # ------------------------------------------------------------------
    # Status / configuration helpers
    # ------------------------------------------------------------------
    def status(self) -> Dict[str, Any]:
        return {
            "demo_mode": self.settings.demo_mode,
            "inference_enabled": self.settings.inference_enabled,
            "loaded": self._loaded,
            "models_loaded": len(self._models),
            "model_version": self._version_string(),
        }

    def _version_string(self) -> str:
        if self.settings.demo_mode:
            return DEMO_RESULT["model_version"]
        return self.settings.model_version or "custom"

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        if not self.settings.inference_enabled:
            missing = ", ".join(self.settings.missing_inference_env())
            raise ModelNotConfiguredError(
                f"inference is enabled but required configuration is missing: {missing}"
            )

        if not self.settings.species_config_path:
            raise ModelNotConfiguredError("TURTLEYE_SPECIES_CONFIG is missing")

        catalog = self._load_catalog(self.settings.species_config_path)

        try:
            import numpy  # noqa: F401
            import onnxruntime as ort
            from PIL import Image  # noqa: F401
        except ImportError as exc:
            raise ModelNotConfiguredError(
                "Model inference dependencies are missing; install requirements-model.txt"
            ) from exc

        specs = (
            ("turtle", self.settings.turtle_model_path, "疑似幼体龟"),
            ("egg", self.settings.egg_model_path, "疑似龟蛋"),
        )
        loaded: List[LoadedModel] = []
        for group, model_path, default_type in specs:
            if model_path is None:
                continue
            if not model_path.is_file():
                raise ModelNotConfiguredError(f"{group} model file is missing: {model_path}")
            group_catalog = catalog.get(group)
            if not group_catalog:
                raise SpeciesConfigError(f"species catalogue has no '{group}' section")
            try:
                session = ort.InferenceSession(
                    str(model_path), providers=["CPUExecutionProvider"]
                )
            except Exception as exc:  # runtime-specific exceptions
                raise ModelNotConfiguredError(
                    f"failed to load {group} ONNX model"
                ) from exc
            inputs = session.get_inputs()
            if not inputs:
                raise ModelNotConfiguredError(f"{group} model has no inputs")
            loaded.append(
                LoadedModel(
                    group=group,
                    session=session,
                    input_name=inputs[0].name,
                    classes=group_catalog["classes"],
                    default_object_type=group_catalog.get("object_type", default_type),
                    model_version=group_catalog.get("model_version", "custom"),
                )
            )

        if not loaded:
            raise ModelNotConfiguredError("no ONNX model path is configured")
        self._models = loaded
        self._loaded = True

    @staticmethod
    def _load_catalog(path: Path) -> Dict[str, Dict[str, Any]]:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise SpeciesConfigError(f"failed to read species catalogue: {path}") from exc
        if not isinstance(raw, dict):
            raise SpeciesConfigError("species catalogue must be a JSON object")

        result: Dict[str, Dict[str, Any]] = {}
        for group in ("turtle", "egg"):
            section = raw.get(group)
            if not isinstance(section, dict):
                continue
            classes_raw = section.get("classes")
            if not isinstance(classes_raw, dict):
                raise SpeciesConfigError(f"'{group}.classes' must be an object")
            classes: Dict[int, Dict[str, Any]] = {}
            for key, value in classes_raw.items():
                try:
                    class_id = int(key)
                except (TypeError, ValueError) as exc:
                    raise SpeciesConfigError(
                        f"class id must be an integer in group '{group}'"
                    ) from exc
                if not isinstance(value, dict):
                    raise SpeciesConfigError(f"class {class_id} in '{group}' must be an object")
                for required in ("species", "protection_level", "advice"):
                    if not isinstance(value.get(required), str) or not value[required].strip():
                        raise SpeciesConfigError(
                            f"class {class_id} in '{group}' is missing '{required}'"
                        )
                classes[class_id] = {
                    "species": value["species"].strip(),
                    "object_type": str(
                        value.get("object_type", section.get("object_type", ""))
                    ).strip(),
                    "protection_level": value["protection_level"].strip(),
                    "advice": value["advice"].strip(),
                }
            result[group] = {
                "classes": classes,
                "object_type": str(section.get("object_type", "")).strip(),
                "model_version": str(section.get("model_version", "custom")),
            }
        if not result:
            raise SpeciesConfigError("species catalogue defines neither turtle nor egg")
        return result

    # ------------------------------------------------------------------
    # Inference
    # ------------------------------------------------------------------
    def predict(self, image_bytes: bytes) -> Dict[str, Any]:
        if self.settings.demo_mode:
            return dict(DEMO_RESULT)

        if not self.settings.inference_enabled:
            missing = ", ".join(self.settings.missing_inference_env())
            raise ModelNotConfiguredError(f"inference configuration is incomplete: {missing}")

        self._ensure_loaded()
        image = self._decode_image(image_bytes)

        candidates = []
        for model in self._models:
            result = self._predict_with_model(model, image)
            if result is not None:
                candidates.append(result)

        if not candidates:
            return {
                "object_type": "未检测到目标",
                "species": "未识别",
                "confidence": 0.0,
                "confidence_percent": 0,
                "confidence_level": "low",
                "protection_level": "不适用",
                "advice": NO_DETECTION_ADVICE,
                "model_version": self._version_string(),
                "is_mock": False,
            }

        best = max(candidates, key=lambda item: item["confidence"])
        confidence = max(0.0, min(1.0, float(best["confidence"])))
        return {
            "object_type": best["object_type"] or self._default_type(best["group"]),
            "species": best["species"],
            "confidence": round(confidence, 4),
            "confidence_percent": int(round(confidence * 100)),
            "confidence_level": self._confidence_level(confidence),
            "protection_level": best["protection_level"],
            "advice": best["advice"],
            "model_version": best["model_version"] or self._version_string(),
            "is_mock": False,
        }

    def _default_type(self, group: str) -> str:
        return "疑似幼体龟" if group == "turtle" else "疑似龟蛋"

    def _confidence_level(self, confidence: float) -> str:
        high = self.settings.conf_high_threshold
        medium = self.settings.conf_medium_threshold
        assert high is not None and medium is not None
        if confidence >= high:
            return "high"
        if confidence >= medium:
            return "medium"
        return "low"

    def _decode_image(self, image_bytes: bytes) -> Any:
        try:
            from io import BytesIO

            from PIL import Image, UnidentifiedImageError
        except ImportError as exc:
            raise ModelNotConfiguredError(
                "Pillow is missing; install requirements-model.txt"
            ) from exc
        try:
            image = Image.open(BytesIO(image_bytes))
            image.load()
            return image.convert("RGB")
        except (UnidentifiedImageError, OSError, ValueError) as exc:
            raise InvalidImageError("uploaded bytes are not a valid image") from exc

    def _preprocess(self, image: Any) -> Any:
        import numpy as np
        from PIL import Image

        size = int(self.settings.model_input_size or 0)
        width, height = image.size
        if width <= 0 or height <= 0:
            raise InvalidImageError("image has invalid dimensions")

        ratio = min(size / width, size / height)
        new_width = max(1, int(round(width * ratio)))
        new_height = max(1, int(round(height * ratio)))
        pad_x = (size - new_width) // 2
        pad_y = (size - new_height) // 2

        resized = image.resize((new_width, new_height), Image.BILINEAR)
        canvas = Image.new("RGB", (size, size), (114, 114, 114))
        canvas.paste(resized, (pad_x, pad_y))
        array = np.asarray(canvas, dtype=np.float32) / 255.0
        array = array.transpose(2, 0, 1)[None, ...]
        return np.ascontiguousarray(array)

    def _predict_with_model(self, model: LoadedModel, image: Any) -> Optional[Dict[str, Any]]:
        import numpy as np

        tensor = self._preprocess(image)
        outputs = model.session.run(None, {model.input_name: tensor})
        if not outputs:
            raise ModelServiceError(f"{model.group} model returned no outputs")

        predictions = np.asarray(outputs[0])
        if predictions.ndim == 3:
            predictions = predictions[0]
        if predictions.ndim != 2 or predictions.shape[1] < 5:
            raise ModelServiceError(f"{model.group} model output has unexpected shape")

        # YOLO models exported to ONNX use either (4 + nc, anchors) or
        # (anchors, 4 + nc). Normalize to (anchors, 4 + nc).
        if predictions.shape[0] < predictions.shape[1]:
            predictions = predictions.T

        class_scores = predictions[:, 4:]
        flat_index = int(np.argmax(class_scores))
        anchor_index, class_id = np.unravel_index(flat_index, class_scores.shape)
        confidence = float(class_scores[anchor_index, class_id])

        threshold = float(self.settings.model_conf_threshold or 0.0)
        if not np.isfinite(confidence) or confidence < threshold:
            return None

        entry = model.classes.get(int(class_id))
        if entry is None:
            raise SpeciesConfigError(
                f"class id {int(class_id)} from '{model.group}' model is not defined "
                "in TURTLEYE_SPECIES_CONFIG"
            )

        return {
            "group": model.group,
            "confidence": confidence,
            "species": entry["species"],
            "object_type": entry.get("object_type") or model.default_object_type,
            "protection_level": entry["protection_level"],
            "advice": entry["advice"],
            "model_version": model.model_version or self._version_string(),
        }
