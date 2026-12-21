from __future__ import annotations

from pathlib import Path

import pytest

from services.api.settings import Settings

ENV_KEYS = [
    "TURTLEYE_DEMO_MODE",
    "TURTLEYE_DB_PATH",
    "TURTLEYE_KNOWLEDGE_PATH",
    "TURTLEYE_CORS_ORIGINS",
    "TURTLEYE_MAX_UPLOAD_MB",
    "WX_APPID",
    "WX_SECRET",
    "TURTLEYE_WX_API_BASE",
    "TURTLEYE_SPECIES_CONFIG",
    "TURTLEYE_TURTLE_MODEL_PATH",
    "TURTLEYE_EGG_MODEL_PATH",
    "TURTLEYE_MODEL_INPUT_SIZE",
    "TURTLEYE_MODEL_CONF_THRESHOLD",
    "TURTLEYE_CONF_HIGH_THRESHOLD",
    "TURTLEYE_CONF_MEDIUM_THRESHOLD",
    "TURTLEYE_MODEL_VERSION",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for key in ENV_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_defaults_are_demo_and_need_no_private_config():
    settings = Settings()
    assert settings.demo_mode is True
    assert settings.wechat_configured is False
    assert settings.has_any_model is False
    assert settings.inference_enabled is False
    assert settings.max_upload_bytes == settings.max_upload_mb * 1024 * 1024
    assert settings.missing_inference_env() == (
        "TURTLEYE_SPECIES_CONFIG",
        "TURTLEYE_TURTLE_MODEL_PATH/TURTLEYE_EGG_MODEL_PATH",
        "TURTLEYE_MODEL_INPUT_SIZE",
        "TURTLEYE_MODEL_CONF_THRESHOLD",
        "TURTLEYE_CONF_HIGH_THRESHOLD",
        "TURTLEYE_CONF_MEDIUM_THRESHOLD",
    )


def test_from_env_parses_complete_inference_configuration(clean_env, tmp_path):
    env = {
        "TURTLEYE_DEMO_MODE": "false",
        "TURTLEYE_DB_PATH": str(tmp_path / "local.db"),
        "TURTLEYE_CORS_ORIGINS": "https://example.org, https://example.net",
        "WX_APPID": "unit-test-appid",
        "WX_SECRET": "unit-test-placeholder",
        "TURTLEYE_SPECIES_CONFIG": str(tmp_path / "species.json"),
        "TURTLEYE_TURTLE_MODEL_PATH": str(tmp_path / "turtle.onnx"),
        "TURTLEYE_MODEL_INPUT_SIZE": "96",
        "TURTLEYE_MODEL_CONF_THRESHOLD": "0.11",
        "TURTLEYE_CONF_HIGH_THRESHOLD": "0.99",
        "TURTLEYE_CONF_MEDIUM_THRESHOLD": "0.44",
        "TURTLEYE_MODEL_VERSION": "unit-test",
    }
    for key, value in env.items():
        clean_env.setenv(key, value)

    settings = Settings.from_env()
    assert settings.demo_mode is False
    assert settings.wechat_configured is True
    assert settings.cors_origins == ("https://example.org", "https://example.net")
    assert settings.database_path == tmp_path / "local.db"
    assert settings.inference_enabled is True
    assert settings.missing_inference_env() == ()
    assert settings.model_input_size == 96
    assert settings.model_conf_threshold == pytest.approx(0.11)
    assert settings.conf_high_threshold == pytest.approx(0.99)
    assert settings.conf_medium_threshold == pytest.approx(0.44)


def test_demo_mode_disables_inference_configuration(clean_env, tmp_path):
    clean_env.setenv("TURTLEYE_DEMO_MODE", "true")
    clean_env.setenv("TURTLEYE_SPECIES_CONFIG", str(tmp_path / "species.json"))
    clean_env.setenv("TURTLEYE_TURTLE_MODEL_PATH", str(tmp_path / "turtle.onnx"))
    clean_env.setenv("TURTLEYE_MODEL_INPUT_SIZE", "96")
    clean_env.setenv("TURTLEYE_MODEL_CONF_THRESHOLD", "0.11")
    clean_env.setenv("TURTLEYE_CONF_HIGH_THRESHOLD", "0.99")
    clean_env.setenv("TURTLEYE_CONF_MEDIUM_THRESHOLD", "0.44")
    settings = Settings.from_env()
    assert settings.demo_mode is True
    assert settings.inference_enabled is False


def test_blank_optional_values_become_none(clean_env):
    clean_env.setenv("TURTLEYE_TURTLE_MODEL_PATH", "   ")
    clean_env.setenv("TURTLEYE_MODEL_CONF_THRESHOLD", "")
    settings = Settings.from_env()
    assert settings.turtle_model_path is None
    assert settings.model_conf_threshold is None
    assert settings.egg_model_path is None


@pytest.mark.parametrize(
    "overrides, message_part",
    [
        ({"max_upload_mb": 0}, "TURTLEYE_MAX_UPLOAD_MB"),
        ({"model_input_size": 16}, "TURTLEYE_MODEL_INPUT_SIZE"),
        ({"model_conf_threshold": 0.0}, "TURTLEYE_MODEL_CONF_THRESHOLD"),
        ({"model_conf_threshold": 1.01}, "TURTLEYE_MODEL_CONF_THRESHOLD"),
        ({"conf_high_threshold": 0.5, "conf_medium_threshold": 0.5}, "greater than"),
        ({"conf_high_threshold": 0.4, "conf_medium_threshold": 0.6}, "greater than"),
    ],
)
def test_invalid_numeric_configuration_is_rejected(overrides, message_part):
    with pytest.raises(ValueError) as excinfo:
        Settings(**overrides)
    assert message_part in str(excinfo.value)


def test_invalid_boolean_is_rejected(clean_env):
    clean_env.setenv("TURTLEYE_DEMO_MODE", "maybe")
    with pytest.raises(ValueError) as excinfo:
        Settings.from_env()
    assert "TURTLEYE_DEMO_MODE" in str(excinfo.value)


def test_paths_are_resolved_relative_to_repo_root(clean_env):
    clean_env.setenv("TURTLEYE_DB_PATH", "services/api/data/unit-test.db")
    settings = Settings.from_env()
    assert settings.database_path.is_absolute()
    assert settings.database_path.parts[-3:] == ("services", "api", "data") or str(
        settings.database_path
    ).endswith("unit-test.db")
    assert isinstance(settings.database_path, Path)
