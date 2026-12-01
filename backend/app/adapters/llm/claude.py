"""Language model served by the Anthropic API.

Options:
  model        model id, default "claude-opus-5-5"
  max_tokens   maximum reply tokens, default 2048
  temperature  optional; left out of the request when not set
  timeout      seconds for one call, default 120

The API key is read from the environment variable ANTHROPIC_API_KEY at
call time. Without it the model is simply unavailable; the app still
starts. The schema is enforced by forcing a call of one tool whose input
schema is the reply schema.

Only synthetic data may be sent here (decision G3), and every prompt has
had names replaced by placeholders before it gets here (G10).
"""

from __future__ import annotations

import json
import logging
import os
from typing import Any

from app.adapters.llm._structured import Answer, structured_reply
from app.ports.language_model import ModelError, ModelReply, ModelRequest, ModelUnavailable

log = logging.getLogger("app.adapters.llm.claude")

KEY_VARIABLE = "ANTHROPIC_API_KEY"
DEFAULT_MODEL = "claude-opus-5-5"
TOOL_NAME = "reply"


class ClaudeLanguageModel:
    def __init__(self, options: dict[str, Any], client: Any = None) -> None:
        self.model = str(options.get("model", DEFAULT_MODEL))
        self.name = self.model
        self.max_tokens = int(options.get("max_tokens", 2048))
        self.temperature = options.get("temperature")
        self.timeout = float(options.get("timeout", 120))
        self._client = client  # tests pass a stand-in

    def available(self) -> bool:
        return self._client is not None or bool(os.environ.get(KEY_VARIABLE))

    def generate(self, request: ModelRequest) -> ModelReply:
        if not self.available():
            raise ModelUnavailable(f"{KEY_VARIABLE} is not set, so '{self.name}' is switched off")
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

    def _api(self) -> Any:
        if self._client is None:
            import anthropic

            self._client = anthropic.Anthropic(
                api_key=os.environ[KEY_VARIABLE], timeout=self.timeout, max_retries=2
            )
        return self._client

    def _ask(self, request: ModelRequest) -> Answer:
        import anthropic

        schema = {k: v for k, v in request.schema.items() if k != "title"}
        args: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": request.system,
            "messages": [{"role": "user", "content": request.prompt}],
            "tools": [
                {
                    "name": TOOL_NAME,
                    "description": f"Return the {request.schema.get('title', 'result')}.",
                    "input_schema": schema,
                }
            ],
            "tool_choice": {"type": "tool", "name": TOOL_NAME},
        }
        if self.temperature is not None:
            args["temperature"] = self.temperature
        try:
            response = self._api().messages.create(**args)
        except (anthropic.AuthenticationError, anthropic.PermissionDeniedError) as exc:
            raise ModelUnavailable("the Anthropic API refused the key") from exc
        except anthropic.APIConnectionError as exc:
            raise ModelUnavailable("the Anthropic API cannot be reached") from exc
        except anthropic.NotFoundError as exc:
            raise ModelUnavailable(f"the model '{self.model}' was not found") from exc
        except anthropic.APIError as exc:
            raise ModelError(f"the Anthropic API failed: {type(exc).__name__}") from exc

        text = ""
        for block in response.content:
            if getattr(block, "type", None) == "tool_use":
                text = json.dumps(block.input, ensure_ascii=False)
                break
        usage = getattr(response, "usage", None)
        return Answer(
            text=text,
            input_tokens=getattr(usage, "input_tokens", None),
            output_tokens=getattr(usage, "output_tokens", None),
        )


def build(options: dict[str, Any]) -> ClaudeLanguageModel:
    return ClaudeLanguageModel(options)
