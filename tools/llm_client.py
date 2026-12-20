"""Thin wrapper around an OpenAI-compatible chat API.

Returns None when no API key is configured, so callers can fall back
to deterministic logic without branching on configuration everywhere.
"""

import json
import logging
import os

import requests
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)


def _get_config() -> tuple[str | None, str, str]:
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1").rstrip("/")
    model_id = os.getenv("MODEL_ID", "gpt-4o-mini")
    return api_key, base_url, model_id


def chat_completion(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.2,
    max_tokens: int = 1024,
) -> str | None:
    """Send a chat completion request. Returns the assistant text, or None on failure."""
    api_key, base_url, model_id = _get_config()
    if not api_key:
        logger.debug("LLM call skipped: no OPENAI_API_KEY configured.")
        return None

    try:
        response = requests.post(
            f"{base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_id,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_message},
                ],
                "temperature": temperature,
                "max_tokens": max_tokens,
            },
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        return data["choices"][0]["message"]["content"]
    except Exception as exc:
        logger.warning("LLM call failed (%s): %s", type(exc).__name__, exc)
        return None


def chat_completion_json(
    system_prompt: str,
    user_message: str,
    temperature: float = 0.1,
    max_tokens: int = 1024,
) -> dict | None:
    """Like chat_completion but parses the response as JSON."""
    raw = chat_completion(system_prompt, user_message, temperature, max_tokens)
    if raw is None:
        return None
    cleaned = raw.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        logger.warning("LLM returned non-JSON response: %.200s", raw)
        return None
