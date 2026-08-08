"""LLM provider clients for maker/checker roles."""

from typing import Any

__all__ = ["BaseLLMClient", "get_llm_client"]


def __getattr__(name: str) -> Any:
    if name == "BaseLLMClient":
        from spine.llm.base import BaseLLMClient

        return BaseLLMClient
    if name == "get_llm_client":
        from spine.llm.client import get_llm_client

        return get_llm_client
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
