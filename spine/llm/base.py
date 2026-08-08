"""Abstract base for LLM provider clients."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class BaseLLMClient(ABC):
    """Provider-agnostic LLM client interface."""

    provider: str

    @abstractmethod
    def complete(self, prompt: str, system: str = "", **kwargs: Any) -> dict[str, Any]:
        """Run a chat completion and return normalized usage metadata."""
