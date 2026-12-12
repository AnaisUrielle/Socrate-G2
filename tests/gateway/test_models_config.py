from __future__ import annotations

from gateway.config.loader import VALID_PROFILES, load_models_config


def test_models_yaml_est_valide():
    config = load_models_config()

    defaults = config["defaults"]
    assert defaults["profile"] in VALID_PROFILES
    assert defaults["temperature"] == 0.2
    assert defaults["timeout_s"] > 0

    models = config["models"]
    assert "ollama-qwen2.5-coder-3b" in models
    assert "ollama-deepseek-coder" in models

    for name, entry in models.items():
        assert entry["provider"], f"provider manquant pour {name}"
        assert entry["model"], f"model manquant pour {name}"
        assert entry["profile"] in VALID_PROFILES
        if entry["provider"] == "ollama":
            assert entry.get("host_env") == "OLLAMA_HOST"
            assert "base_url" not in entry
            assert entry.get("quantization")