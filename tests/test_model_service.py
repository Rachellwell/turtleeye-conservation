from __future__ import annotations

import pytest

from services.api.model_service import (
    DEMO_RESULT,
    ModelNotConfiguredError,
    ModelService,
)
from services.api.settings import Settings


def test_demo_prediction_returns_marked_placeholder_without_models():
    service = ModelService(Settings())
    first = service.predict(b"not-even-an-image")
    assert first == DEMO_RESULT
    assert "演示" in first["species"]
    assert first["confidence_level"] == "demo"

    first["species"] = "mutated"
    second = service.predict(b"anything")
    assert second["species"] == DEMO_RESULT["species"]
    assert service.status()["demo_mode"] is True
    assert service.status()["models_loaded"] == 0


def test_non_demo_without_configuration_fails_loudly():
    service = ModelService(Settings(demo_mode=False))
    with pytest.raises(ModelNotConfiguredError):
        service.predict(b"\x89PNG\r\n\x1a\n")
