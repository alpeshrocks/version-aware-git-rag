"""A small client for a local Ollama server. It refuses any host that is not this machine."""

import json
from typing import Any
from urllib.parse import urlparse

import httpx

DEFAULT_URL = "http://127.0.0.1:11434"


class OllamaError(RuntimeError):
    """The local model server could not be reached or refused the request."""


class Ollama:
    def __init__(self, model: str, url: str = DEFAULT_URL, timeout: float = 180.0) -> None:
        if urlparse(url).hostname not in {"127.0.0.1", "localhost", "::1"}:
            raise OllamaError("only a model server on this machine is allowed")
        self.model = model
        self._client = httpx.Client(base_url=url, timeout=timeout)

    def chat(
        self,
        system: str,
        user: str,
        schema: dict[str, Any] | None = None,
        max_tokens: int = 160,
        context: int = 4096,
    ) -> tuple[str, dict[str, int]]:
        """One deterministic reply and its token counts."""
        body: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "keep_alive": "2m",
            "options": {
                "temperature": 0,
                "seed": 0,
                "num_predict": max_tokens,
                "num_ctx": context,
            },
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        }
        if schema is not None:
            body["format"] = schema
        try:
            response = self._client.post("/api/chat", json=body)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, json.JSONDecodeError) as error:
            raise OllamaError(f"local model call failed: {error}") from error
        usage = {
            "prompt_tokens": int(data.get("prompt_eval_count", 0)),
            "output_tokens": int(data.get("eval_count", 0)),
        }
        return str(data["message"]["content"]), usage
