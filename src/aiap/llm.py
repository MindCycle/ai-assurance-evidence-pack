"""Minimal client for any OpenAI-compatible chat endpoint (Ollama, LM Studio, vLLM, LiteLLM)."""

from __future__ import annotations

import json
import urllib.request
from dataclasses import dataclass


@dataclass(frozen=True)
class ModelInfo:
    name: str
    digest: str | None  # Ollama's content digest, when the server reports one


class Chat:
    def __init__(self, base_url: str, model: str, api_key: str = "none", timeout: float = 300):
        if not base_url.startswith(("http://", "https://")):
            raise ValueError("base_url must be an http or https URL")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout = timeout

    def complete(self, messages: list[dict[str, str]], max_tokens: int = 300) -> str:
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": 0,
            "seed": 7,
            "max_tokens": max_tokens,
        }
        req = urllib.request.Request(  # noqa: S310 (scheme checked in __init__)
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.api_key}"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310 (scheme checked in __init__)
            data = json.load(resp)
        return (data["choices"][0]["message"].get("content") or "").strip()

    def info(self) -> ModelInfo:
        """Ask an Ollama server for the model's digest; other servers just give the name."""
        try:
            with urllib.request.urlopen(f"{self.base_url}/api/tags", timeout=10) as resp:  # noqa: S310 (scheme checked)
                for m in json.load(resp).get("models", []):
                    if m.get("name") == self.model or m.get("model") == self.model:
                        return ModelInfo(self.model, m.get("digest"))
        except (OSError, ValueError):
            pass
        return ModelInfo(self.model, None)
