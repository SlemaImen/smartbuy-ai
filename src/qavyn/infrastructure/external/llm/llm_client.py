"""Language models for the agents: Claude, or any OpenAI-compatible API.

Every failure is reported as LLMUnavailable, so callers can fall back to deterministic logic.
"""

import logging
import os
from functools import lru_cache
from typing import Any
from urllib.parse import urlparse

import anthropic
import openai
from dotenv import load_dotenv
from smolagents import ChatMessage, MessageRole, Model, OpenAIModel, TokenUsage
from smolagents.models import ChatMessageToolCall, ChatMessageToolCallFunction

from qavyn.infrastructure import demo

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_MODEL = "claude-opus-5-6"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENAI_BASE = "https://api.openai.com/v1"
LLM_TIMEOUT = 60.0


class LLMUnavailable(Exception):
    """No model can answer. `reason` is a stable code the UI can translate."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@lru_cache(maxsize=1)
def get_client() -> anthropic.Anthropic:
    client = anthropic.Anthropic(timeout=LLM_TIMEOUT)
    if not (client.api_key or client.auth_token or client.credentials):
        raise LLMUnavailable("no_credentials")
    return client


def create_message(**params: Any):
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
        if demo.enabled():
            raise LLMUnavailable("no_credentials")
        return get_client().beta.messages.create(**params)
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


def _strict_schema(function: dict[str, Any]) -> dict[str, Any]:
    """Convert a SmolAgents tool schema to a strict Claude tool."""
    properties = {}
    for name, field in function["parameters"]["properties"].items():
        field = dict(field)
        if field.pop("nullable", False):
            field = {
                "anyOf": [{k: v for k, v in field.items() if k != "description"}, {"type": "null"}],
                "description": field.get("description", ""),
            }
        properties[name] = field
    return {
        "name": function["name"],
        "description": function["description"],
        "strict": True,
        "input_schema": {
            "type": "object", "properties": properties,
            "required": list(properties), "additionalProperties": False,
        },
    }


class ClaudeModel(Model):
    """Claude as a SmolAgents model, through the official Anthropic SDK."""

    def __init__(self, effort: str = "low"):
        super().__init__(model_id=os.getenv("ANTHROPIC_MODEL") or DEFAULT_MODEL)
        self.effort = effort

    def generate(self, messages, stop_sequences=None, response_format=None, tools_to_call_from=None, **kwargs):
        prepared = self._prepare_completion_kwargs(messages, tools_to_call_from=tools_to_call_from)
        texts = {"system": [], "other": []}
        for message in prepared["messages"]:
            role = MessageRole(message["role"]).value
            if role == "system":
                texts["system"] += [block["text"] for block in message["content"]]
            else:
                texts["other"].append({"role": role, "content": message["content"]})
        params: dict[str, Any] = {}
        if prepared.get("tools"):
            params["tools"] = [_strict_schema(tool["function"]) for tool in prepared["tools"]]
            # This model rejects a forced tool choice; the prompts ask for the tool instead.
            params["tool_choice"] = {"type": "auto", "disable_parallel_tool_use": True}
        response = create_message(
            model=self.model_id, system="\n\n".join(texts["system"]), messages=texts["other"],
            output_config={"effort": self.effort}, **params,
        )
        if response.stop_reason == "refusal":
            raise LLMUnavailable("refusal")
        if response.stop_reason not in ("tool_use", "end_turn"):
            logger.warning("Claude stopped early: %s", response.stop_reason)
            raise LLMUnavailable("api_error")
        return ChatMessage(
            role=MessageRole.ASSISTANT,
            content="\n".join(b.text for b in response.content if b.type == "text"),
            tool_calls=[
                ChatMessageToolCall(
                    id=b.id, type="function",
                    function=ChatMessageToolCallFunction(name=b.name, arguments=b.input),
                )
                for b in response.content if b.type == "tool_use"
            ],
            token_usage=TokenUsage(response.usage.input_tokens, response.usage.output_tokens),
        )


class OpenAICompatibleModel(OpenAIModel):
    """SmolAgents' OpenAI model, with failures reported as LLMUnavailable."""

    def generate(self, *args, **kwargs):
        try:
            return super().generate(*args, **kwargs)
        except (openai.AuthenticationError, openai.PermissionDeniedError):
            raise LLMUnavailable("auth") from None
        except openai.RateLimitError:
            raise LLMUnavailable("rate_limit") from None
        except openai.APIStatusError as exc:
            logger.warning("Model API error %s: %s", exc.status_code, type(exc).__name__)
            raise LLMUnavailable("api_error") from None
        except openai.APIConnectionError:
            raise LLMUnavailable("connection") from None


def _openai_base() -> str:
    base = (os.getenv("OPENAI_API_BASE") or DEFAULT_OPENAI_BASE).rstrip("/")
    return base if urlparse(base).path else f"{base}/v1"


def get_model(effort: str = "low") -> Model:
    """Model used by the agents. Claude wins when both are configured, unless LLM_PROVIDER says otherwise."""
    if demo.enabled():  # strangers must not spend the owner's credit
        raise LLMUnavailable("no_credentials")
    provider = (os.getenv("LLM_PROVIDER") or "").lower()
    if provider != "openai":
        try:
            get_client()
            return ClaudeModel(effort)
        except (LLMUnavailable, anthropic.AnthropicError):
            if provider == "anthropic":
                raise LLMUnavailable("no_credentials") from None
    key = os.getenv("OPENAI_API_KEY")
    if not key or key.lower().startswith("your"):  # the placeholder of an example file
        raise LLMUnavailable("no_credentials")
    return OpenAICompatibleModel(
        model_id=os.getenv("MODEL_ID") or DEFAULT_OPENAI_MODEL, api_base=_openai_base(), api_key=key,
        # The SDK already retries; SmolAgents would wait a minute between attempts.
        retry=False, client_kwargs={"timeout": LLM_TIMEOUT},
    )
