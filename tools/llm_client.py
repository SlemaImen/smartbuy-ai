"""Access to Claude through the official Anthropic SDK.

Every helper reports "unavailable" instead of raising when no credentials are
configured, so callers can fall back to deterministic logic.
"""

import logging
import os
from functools import lru_cache
from typing import Any, TypeVar

import anthropic
from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-6"
ModelT = TypeVar("ModelT", bound=BaseModel)


class LLMUnavailable(Exception):
    """Claude cannot answer. `reason` is a stable code the UI can translate."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@lru_cache(maxsize=1)
def get_client() -> anthropic.Anthropic:
    client = anthropic.Anthropic(timeout=120.0)
    if not (client.api_key or client.auth_token or client.credentials):
        raise LLMUnavailable("no_credentials")
    return client


def create_message(parse_as: type[BaseModel] | None = None, **params: Any):
    """Send one request to Claude. Raises LLMUnavailable on any failure."""
    params = {
        "model": os.getenv("ANTHROPIC_MODEL") or DEFAULT_MODEL,
        "max_tokens": 16000,
        # A request declined by a safety classifier is retried on another model.
        "betas": ["server-side-fallback-2026-07-01"],
        "fallbacks": "default",
        **params,
    }
    try:
        messages = get_client().beta.messages
        if parse_as is not None:
            return messages.parse(output_format=parse_as, **params)
        return messages.create(**params)
    except (anthropic.AuthenticationError, anthropic.PermissionDeniedError):
        raise LLMUnavailable("auth") from None
    except anthropic.RateLimitError:
        raise LLMUnavailable("rate_limit") from None
    except anthropic.APIStatusError as exc:
        logger.warning("Claude API error %s: %s", exc.status_code, exc.message)
        raise LLMUnavailable("api_error") from None
    except anthropic.APIConnectionError:
        raise LLMUnavailable("connection") from None
    except anthropic.AnthropicError as exc:
        logger.info("Claude is not configured: %s", type(exc).__name__)
        raise LLMUnavailable("no_credentials") from None


def parse_structured(system: str, user_message: str, schema: type[ModelT]) -> ModelT | None:
    """Extract structured data with Claude, or None when it is unavailable."""
    try:
        response = create_message(
            parse_as=schema,
            system=system,
            messages=[{"role": "user", "content": user_message}],
            output_config={"effort": "low"},
        )
    except LLMUnavailable as exc:
        logger.info("Structured extraction skipped: %s", exc.reason)
        return None
    except ValidationError:
        logger.warning("Claude returned output that does not match the schema.")
        return None
    if response.stop_reason != "end_turn":
        logger.warning("Structured extraction stopped early: %s", response.stop_reason)
        return None
    return response.parsed_output
