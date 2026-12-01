"""Language model served by a local Ollama server.

One adapter serves every Ollama model; the model is an option, so two
config entries can point at `gemma3:27b` and `qwen3.8:27b-mlx`.

Options (all optional except `model`):
  model        Ollama model tag, e.g. "gemma3:27b"
  host         default "http://localhost:11434"
  temperature  default 0
  seed         default 0 (same input, same output where the model allows)
  think        False turns off thinking for models that think (default False)
  allow_remote true lets `host` point at another machine. Without it any host
               except localhost, 127.0.0.1 and ::1 is refused when the model
               is built, so a typo cannot send data off this machine.
  timeout      seconds for one call, default 600
  keep_alive   how long Ollama keeps the model loaded, default "10m"
  num_ctx      context window in tokens, default 8192
  num_predict  maximum reply tokens, default 2048

The schema is sent as Ollama's `format`, so the server constrains the
output to it; the shared loop still validates and retries once.
"""

from __future__ import annotations

import logging
import time
from typing import Any
from urllib.parse import urlparse

from app.adapters.llm._structured import Answer, structured_reply
from app.ports.language_model import ModelError, ModelReply, ModelRequest, ModelUnavailable

log = logging.getLogger("app.adapters.llm.ollama")

LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
AVAILABLE_CACHE_SECONDS = 5.0


def check_host(host: str, allow_remote: bool) -> None:
    name = (urlparse(host if "//" in host else f"//{host}").hostname or "").lower()
    if name not in LOCAL_HOSTS and not allow_remote:
        raise ValueError(
            f"the Ollama host '{name or host}' is not this machine; "
            "set allow_remote: true in the options to allow it"
        )


class OllamaLanguageModel:
    def __init__(self, options: dict[str, Any], name: str | None = None) -> None:
        self.model = str(options.get("model", ""))
        self.name = name or self.model or "ollama"
        self.host = str(options.get("host", "http://localhost:11434")).rstrip("/")
        check_host(self.host, bool(options.get("allow_remote", False)))
        self._checked_at = float("-inf")
        self._checked_value = False
        self.temperature = options.get("temperature", 0)
        self.seed = options.get("seed", 0)
        self.think = options.get("think", False)
        self.timeout = float(options.get("timeout", 600))
        self.keep_alive = options.get("keep_alive", "10m")
        self.num_ctx = int(options.get("num_ctx", 8192))
        self.num_predict = int(options.get("num_predict", 2048))
        self._client: Any = None

    def _http(self) -> Any:
        if self._client is None:
            import httpx

            self._client = httpx.Client(base_url=self.host, timeout=self.timeout)
        return self._client

    def available(self) -> bool:
        """Is Ollama up and the model pulled? The answer is kept for a few seconds,
        so a health check does not wait on a server that is down each time."""
        now = time.monotonic()
        if now - self._checked_at > AVAILABLE_CACHE_SECONDS:
            self._checked_value = self._ask_server()
            self._checked_at = now
        return self._checked_value

    def _ask_server(self) -> bool:
        if not self.model:
            return False
        try:
            import httpx

            response = httpx.get(f"{self.host}/api/tags", timeout=1.5)
            response.raise_for_status()
            names = {m.get("name") for m in response.json().get("models", [])}
        except Exception:
            return False
        return self.model in names or f"{self.model}:latest" in names

    def generate(self, request: ModelRequest) -> ModelReply:
        if not self.model:
            raise ModelUnavailable(f"model entry '{self.name}' has no `model` option")
        reply = structured_reply(self.name, request, self._ask)
        log.info(
            "model=%s seconds=%.1f attempts=%d in=%s out=%s",
            self.name,
            reply.info.seconds,
            reply.info.attempts,
            reply.info.input_tokens,
            reply.info.output_tokens,
        )
        return reply

    def _ask(self, request: ModelRequest) -> Answer:
        import httpx

        body: dict[str, Any] = {
            "model": self.model,
            "stream": False,
            "format": request.schema,
            "keep_alive": self.keep_alive,
            "messages": [
                {"role": "system", "content": request.system},
                {"role": "user", "content": request.prompt},
            ],
            "options": {
                "temperature": self.temperature,
                "seed": self.seed,
                "num_ctx": self.num_ctx,
                "num_predict": self.num_predict,
            },
        }
        if self.think is not None:
            body["think"] = self.think
        try:
            response = self._http().post("/api/chat", json=body)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            raise ModelUnavailable(f"Ollama is not reachable at {self.host}") from exc
        except httpx.TimeoutException as exc:
            raise ModelError(f"model '{self.name}' did not answer in {self.timeout:.0f} s") from exc
        except httpx.HTTPError as exc:
            raise ModelError(f"Ollama request failed: {type(exc).__name__}") from exc
        if response.status_code == 404:
            raise ModelUnavailable(f"Ollama does not have the model '{self.model}'")
        if response.status_code >= 400:
            raise ModelError(f"Ollama answered with status {response.status_code}")
        data = response.json()
        return Answer(
            text=(data.get("message") or {}).get("content", ""),
            input_tokens=data.get("prompt_eval_count"),
            output_tokens=data.get("eval_count"),
        )


def build(options: dict[str, Any]) -> OllamaLanguageModel:
    return OllamaLanguageModel(options)
