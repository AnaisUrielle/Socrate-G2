"""Provider registry for eval.run: `fake` + every model of gateway/config/models.yaml.

`--provider all` runs the providers that are AVAILABLE (Ollama reachable and
model pulled, API key present). The others are listed as skipped, with the
reason, in the report. Naming a provider explicitly that is unavailable is an
error, so that CI never silently skips what it was asked to measure.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional, Sequence

import httpx

from contracts import FakeProvider, Message, Provider, ProviderResponse

from .config import ConfigError

FAKE = "fake"


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    kind: str  # "fake" | "ollama" | "api"
    profile: str  # "slm" | "api"
    entry: dict[str, Any] = field(default_factory=dict)
    defaults: dict[str, Any] = field(default_factory=dict)

    @property
    def baseline(self) -> bool:
        return self.kind == "fake"


def load_specs(models_config: Path | None = None) -> dict[str, ProviderSpec]:
    specs: dict[str, ProviderSpec] = {FAKE: ProviderSpec(FAKE, "fake", "slm")}
    try:
        from gateway.config.loader import DEFAULT_CONFIG_PATH, load_models_config

        data = load_models_config(models_config or DEFAULT_CONFIG_PATH)
    except (OSError, ValueError) as exc:
        if models_config is not None:  # explicitly requested file must be valid
            raise ConfigError(f"cannot load models config: {exc}") from exc
        return specs
    for name, entry in data["models"].items():
        specs[name] = ProviderSpec(name, entry["provider"], entry["profile"], entry,
                                   data.get("defaults", {}))
    return specs


def check_available(spec: ProviderSpec, timeout_s: float = 2.0) -> tuple[bool, str]:
    if spec.kind == "fake":
        return True, "built-in"
    e = spec.entry
    if spec.kind == "ollama":
        host = (os.getenv(e.get("host_env", "OLLAMA_HOST")) or "http://localhost:11434").rstrip("/")
        try:
            tags = httpx.get(f"{host}/api/tags", timeout=timeout_s).json()
        except (httpx.HTTPError, ValueError) as exc:
            return False, f"Ollama unreachable at {host} ({type(exc).__name__})"
        pulled = {m.get("name") for m in tags.get("models", []) if isinstance(m, dict)}
        if e["model"] not in pulled:
            return False, f"model not pulled: ollama pull {e['model']}"
        return True, host
    if spec.kind == "api":
        key_env = e.get("api_key_env", "LLM_API_KEY")
        if not (os.getenv(key_env) or os.getenv("LLM_API_KEY")):
            return False, f"no API key (set {key_env})"
        if not (os.getenv(e.get("base_url_env", "LLM_API_BASE_URL")) or e.get("base_url")):
            return False, f"no base URL (set {e.get('base_url_env', 'LLM_API_BASE_URL')})"
        return True, "api"
    return False, f"unknown provider kind {spec.kind!r}"


def build_provider(spec: ProviderSpec) -> Provider:
    if spec.kind == "fake":
        return FakeProvider(name=FAKE, profile="slm")
    e, d = spec.entry, spec.defaults
    timeout = float(e.get("timeout_s", d.get("timeout_s", 60.0)))
    if spec.kind == "ollama":
        from gateway.providers import OllamaProvider

        return OllamaProvider(e["model"], name=spec.name, timeout_s=timeout,
                              host=os.getenv(e.get("host_env", "OLLAMA_HOST")))
    if spec.kind == "api":
        from gateway.providers import ApiProvider

        return ApiProvider(
            name=spec.name, model=e["model"],
            base_url=os.getenv(e.get("base_url_env", "LLM_API_BASE_URL")) or e.get("base_url"),
            api_key_env=e.get("api_key_env", "LLM_API_KEY"),
            price_in=float(e["price_in"]), price_out=float(e["price_out"]), timeout_s=timeout)
    raise ConfigError(f"unknown provider kind {spec.kind!r}")


def resolve(requested: Sequence[str], specs: dict[str, ProviderSpec]
            ) -> tuple[list[tuple[ProviderSpec, Provider]], list[tuple[str, str]]]:
    """Return (providers to run, [(name, reason) skipped])."""
    names = [n.strip() for r in requested for n in r.split(",") if n.strip()]
    if not names:
        raise ConfigError("no provider requested")
    explicit = "all" not in names
    if not explicit:
        names = list(specs)
    unknown = [n for n in names if n not in specs]
    if unknown:
        raise ConfigError(f"unknown provider(s) {unknown}; known: {sorted(specs)}")
    chosen, skipped = [], []
    for name in dict.fromkeys(names):  # dedupe, keep order
        spec = specs[name]
        ok, reason = check_available(spec)
        if ok:
            chosen.append((spec, build_provider(spec)))
        elif explicit:
            raise ConfigError(f"provider {name!r} is not available: {reason}")
        else:
            skipped.append((name, reason))
    return chosen, skipped


class MeteredProvider:
    """Wraps a provider and records every call (latency, tokens, cost, failures)."""

    def __init__(self, inner: Provider) -> None:
        self._inner = inner
        self.name = inner.name
        self.profile = inner.profile
        self.calls: list[ProviderResponse] = []
        self.failed = 0
        self._lock = threading.Lock()

    def complete(self, messages: list[Message], max_tokens: int = 512,
                 temperature: float = 0.2) -> ProviderResponse:
        try:
            response = self._inner.complete(messages, max_tokens=max_tokens,
                                            temperature=temperature)
        except Exception:
            with self._lock:
                self.failed += 1
            raise
        with self._lock:
            self.calls.append(response)
        return response

    @property
    def model(self) -> Optional[str]:
        return self.calls[-1].model if self.calls else None
