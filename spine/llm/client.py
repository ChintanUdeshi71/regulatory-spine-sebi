"""Factory for role-based LLM clients (maker / checker)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from dotenv import load_dotenv

from spine.llm.base import BaseLLMClient
from spine.llm.ollama_client import OllamaClient
from spine.llm.openrouter_client import OpenRouterClient

SUPPORTED_PROVIDERS = frozenset({"openrouter", "ollama"})
STUB_PROVIDERS = frozenset({"openai", "anthropic", "mistral"})
VALID_ROLES = frozenset({"maker", "checker"})


def _project_root() -> Path:
    return _ROOT


def _load_env() -> None:
    load_dotenv(_project_root() / ".env")


def _env_role_prefix(role: str) -> str:
    normalized = role.strip().lower()
    if normalized not in VALID_ROLES:
        raise ValueError(f"Unknown LLM role {role!r}. Expected one of: {', '.join(sorted(VALID_ROLES))}")
    return normalized.upper()


def _provider_stub_error(provider: str) -> ValueError:
    return ValueError(
        f"Provider {provider!r} is not implemented yet. "
        f"Supported providers: {', '.join(sorted(SUPPORTED_PROVIDERS))}. "
        f"Stubs reserved for: {', '.join(sorted(STUB_PROVIDERS))}."
    )


def get_llm_client(role: str) -> BaseLLMClient:
    """Return an LLM client for *role* ('maker' or 'checker') from .env settings."""
    _load_env()

    prefix = _env_role_prefix(role)
    provider = os.getenv(f"{prefix}_PROVIDER", "").strip().lower()
    model = os.getenv(f"{prefix}_MODEL", "").strip()

    if not provider:
        raise ValueError(
            f"{prefix}_PROVIDER is not set. Add it to .env "
            f"(e.g. {prefix}_PROVIDER=openrouter)."
        )
    if not model:
        raise ValueError(
            f"{prefix}_MODEL is not set. Add it to .env "
            f"(e.g. {prefix}_MODEL=deepseek/deepseek-chat-v3.2)."
        )

    if provider in STUB_PROVIDERS:
        raise _provider_stub_error(provider)

    if provider not in SUPPORTED_PROVIDERS:
        all_known = sorted(SUPPORTED_PROVIDERS | STUB_PROVIDERS)
        raise ValueError(
            f"Unknown provider {provider!r} for role {role!r}. "
            f"Known providers: {', '.join(all_known)}."
        )

    if provider == "openrouter":
        return OpenRouterClient(model=model)
    if provider == "ollama":
        return OllamaClient(model=model)

    raise _provider_stub_error(provider)


def _one_line(text: str) -> str:
    return text.strip().splitlines()[0] if text.strip() else ""


if __name__ == "__main__":
    for role in ("maker", "checker"):
        client = get_llm_client(role)
        result = client.complete(
            "Reply with exactly one short sentence confirming you are ready.",
            system="Be concise.",
        )
        print(
            f"{role}: provider={client.provider} model={result['model']} "
            f"tokens={result['prompt_tokens']}+{result['completion_tokens']} "
            f"-> {_one_line(result['text'])[:120]}"
        )
