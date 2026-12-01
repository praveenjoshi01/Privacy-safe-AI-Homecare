"""One place that sets up logging (decision G9: logs hold no text and no names).

Our own code logs ids, model names, counts and timings only. Libraries do
not follow that rule: at debug level the HTTP and model client libraries
log request bodies, which contain prompts. So their loggers are pinned to
WARNING here, whatever the root level is.
"""

from __future__ import annotations

import logging
import os

# Libraries that log request or response content at INFO or DEBUG.
QUIET = ("anthropic", "httpx", "httpcore", "huggingface_hub", "urllib3", "ollama")

_done = False


def configure_logging() -> None:
    global _done
    if _done:
        return
    _done = True
    # Our own level is left alone unless asked for, so that a test can catch
    # text logged at any level.
    level = os.environ.get("APP_LOG_LEVEL")
    if level:
        logging.getLogger("app").setLevel(level.upper())
    for name in QUIET:
        logging.getLogger(name).setLevel(logging.WARNING)
