from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG_PATH = Path(__file__).with_name("models.yaml")
VALID_PROFILES = {"slm", "api"}
REQUIRED_MODEL_KEYS = {"provider", "profile", "model", "price_in", "price_out"}


def load_models_config(path: Path = DEFAULT_CONFIG_PATH) -> dict[str, Any]:
    """Charge et valide le catalogue YAML des modèles."""
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Le fichier models.yaml doit contenir un objet YAML racine.")

    defaults = data.get("defaults")
    models = data.get("models")
    if not isinstance(defaults, dict) or not isinstance(models, dict) or not models:
        raise ValueError("Les sections 'defaults' et 'models' (non vide) sont obligatoires.")

    for name, entry in models.items():
        if not isinstance(entry, dict):
            raise ValueError(f"L'entrée '{name}' doit être un dictionnaire.")
        missing = REQUIRED_MODEL_KEYS - set(entry.keys())
        if missing:
            raise ValueError(f"Clés manquantes pour '{name}' : {sorted(missing)}")
        if entry["profile"] not in VALID_PROFILES:
            raise ValueError(
                f"Profil invalide pour '{name}' : {entry['profile']!r} "
                f"(attendu : {sorted(VALID_PROFILES)})"
            )
        if entry["profile"] == "slm":
            if entry["price_in"] != 0.0 or entry["price_out"] != 0.0:
                raise ValueError(f"Un modèle local ('{name}') doit avoir un coût nul.")
            if not entry.get("quantization"):
                raise ValueError(f"Le champ 'quantization' est requis pour le SLM '{name}'.")

    return data