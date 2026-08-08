"""Ollama local chat client."""

from __future__ import annotations

import os
from typing import Any

import httpx

from spine.llm.base import BaseLLMClient

DEFAULT_OLLAMA_HOST = "http://localhost:11434"


class OllamaClient(BaseLLMClient):
    def __init__(
        self,
        model: str,
        host: str | None = None,
        timeout: float = 300.0,
    ) -> None:
        self.provider = "ollama"
        self.model = model
        self.host = (host or os.getenv("OLLAMA_HOST") or DEFAULT_OLLAMA_HOST).rstrip("/")
        self.timeout = timeout

    def complete(
        self,
        prompt: str,
        system: str = "",
        *,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        messages: list[dict[str, str]] = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})

        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
        }
        options: dict[str, Any] = {}
        if temperature is not None:
            options["temperature"] = temperature
        if max_tokens is not None:
            options["num_predict"] = max_tokens
        if options:
            body["options"] = options

        response = httpx.post(
            f"{self.host}/api/chat",
            headers={"Content-Type": "application/json"},
            json=body,
            timeout=self.timeout,
        )
        response.raise_for_status()
        payload = response.json()

        return {
            "text": payload["message"]["content"],
            "prompt_tokens": int(payload.get("prompt_eval_count", 0)),
            "completion_tokens": int(payload.get("eval_count", 0)),
            "model": payload.get("model", self.model),
        }
