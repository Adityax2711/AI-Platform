"""Configurable AI provider abstraction (Gemini primary + optional Groq backup).

All API keys and model names are loaded strictly from environment variables.
Never exposes provider credentials, raw stack traces, or private resume data.
"""

import json
import os
import re
import time
from typing import Any, Dict, Tuple, Type

import httpx
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_TIMEOUT_MS = 45_000
GROQ_CHAT_COMPLETIONS_URL = "https://api.groq.com/openai/v1/chat/completions"


class AIProviderError(Exception):
    """Safe, user-facing exception for AI provider and validation errors."""

    def __init__(self, message: str, status_code: int = 502, provider: str = "gemini") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.provider = provider


def _strip_code_fences(raw_text: str) -> str:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    return cleaned.strip()


def _parse_and_validate(raw_text: str, response_model: Type[BaseModel], provider: str) -> Dict[str, Any]:
    if not raw_text or not isinstance(raw_text, str):
        raise AIProviderError(
            "AI service returned an empty response. Please try again.",
            status_code=502,
            provider=provider,
        )

    json_str = _strip_code_fences(raw_text)
    try:
        parsed = json.loads(json_str)
    except (json.JSONDecodeError, TypeError):
        raise AIProviderError(
            "AI returned a malformed response that could not be parsed as JSON.",
            status_code=502,
            provider=provider,
        )

    if not isinstance(parsed, dict):
        raise AIProviderError(
            "AI returned an unexpected data structure.",
            status_code=502,
            provider=provider,
        )

    try:
        validated = response_model.model_validate(parsed)
    except ValidationError:
        raise AIProviderError(
            "AI response failed structured schema validation.",
            status_code=502,
            provider=provider,
        )

    return validated.model_dump()


def _get_timeout_ms() -> int:
    try:
        val = int(os.getenv("AI_TIMEOUT_MS", str(DEFAULT_TIMEOUT_MS)))
        return max(5_000, min(120_000, val))
    except ValueError:
        return DEFAULT_TIMEOUT_MS


def _call_gemini_raw(
    system_prompt: str,
    user_prompt: str,
    response_model: Type[BaseModel],
    temperature: float = 0.0,
) -> str:
    load_dotenv()
    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        raise AIProviderError(
            "AI extraction service is not configured on the server. Set GEMINI_API_KEY in environment variables and redeploy.",
            status_code=503,
            provider="gemini",
        )

    model_name = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
    timeout_ms = _get_timeout_ms()
    client = genai.Client(
        api_key=api_key,
        http_options=types.HttpOptions(timeout=timeout_ms),
    )

    max_attempts = 3
    last_exc = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt,
                    response_mime_type="application/json",
                    response_schema=response_model,
                    temperature=temperature,
                ),
            )
            raw_output = getattr(response, "text", None)
            if not raw_output or not isinstance(raw_output, str):
                raise AIProviderError(
                    "AI service returned an empty response. Please try again.",
                    status_code=502,
                    provider="gemini",
                )
            return raw_output
        except AIProviderError:
            raise
        except Exception as exc:
            last_exc = exc
            err_str = str(exc).lower()
            # Never retry authentication/configuration errors
            if any(tok in err_str for tok in ("401", "403", "api key", "permission", "invalid argument")):
                raise AIProviderError(
                    "AI service authentication or configuration failed. Please check server settings.",
                    status_code=503,
                    provider="gemini",
                )
            if attempt < max_attempts:
                time.sleep(1.2 * attempt)
                continue

    err_str = str(last_exc).lower() if last_exc else ""
    err_name = type(last_exc).__name__.lower() if last_exc else ""
    if "timeout" in err_name or "timed out" in err_str or "deadline" in err_str:
        raise AIProviderError(
            "AI analysis timed out. Your data has been preserved—please try again.",
            status_code=504,
            provider="gemini",
        )
    if any(tok in err_str for tok in ("429", "rate", "quota", "resource_exhausted")):
        raise AIProviderError(
            "AI provider rate limit reached. Please wait a moment and try again.",
            status_code=429,
            provider="gemini",
        )
    raise AIProviderError(
        "AI service failed to process the request. Please try again.",
        status_code=502,
        provider="gemini",
    )


def _is_groq_backup_enabled() -> bool:
    """Groq backup is ONLY used if GROQ_API_KEY is explicitly configured and fallback is enabled."""
    load_dotenv()
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    allow_flag = (os.getenv("ENABLE_GROQ_BACKUP", "true") or "true").strip().lower()
    return bool(groq_key) and allow_flag in ("1", "true", "yes")


def _call_groq_raw(
    system_prompt: str,
    user_prompt: str,
    response_model: Type[BaseModel],
    temperature: float = 0.0,
) -> str:
    load_dotenv()
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key:
        raise AIProviderError(
            "Backup AI provider is not configured.",
            status_code=503,
            provider="groq",
        )

    model_name = (os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    timeout_sec = _get_timeout_ms() / 1000.0
    schema_hint = json.dumps(response_model.model_json_schema())

    payload = {
        "model": model_name,
        "temperature": temperature,
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system",
                "content": (
                    f"{system_prompt}\n\n"
                    f"Return strictly valid JSON conforming to this JSON Schema:\n{schema_hint}"
                ),
            },
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        with httpx.Client(timeout=timeout_sec) as client:
            resp = client.post(
                GROQ_CHAT_COMPLETIONS_URL,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
    except httpx.TimeoutException:
        raise AIProviderError(
            "Backup AI provider timed out. Please try again.",
            status_code=504,
            provider="groq",
        )
    except Exception:
        raise AIProviderError(
            "Backup AI provider could not be reached.",
            status_code=502,
            provider="groq",
        )

    if resp.status_code == 429:
        raise AIProviderError(
            "Backup AI provider rate limit reached. Please wait a moment and try again.",
            status_code=429,
            provider="groq",
        )
    if resp.status_code in (401, 403):
        raise AIProviderError(
            "Backup AI provider authentication failed.",
            status_code=503,
            provider="groq",
        )
    if resp.status_code >= 400:
        raise AIProviderError(
            "Backup AI provider failed to process the request.",
            status_code=502,
            provider="groq",
        )

    try:
        body = resp.json()
        return body["choices"][0]["message"]["content"]
    except Exception:
        raise AIProviderError(
            "Backup AI provider returned an unexpected payload.",
            status_code=502,
            provider="groq",
        )


def generate_structured_json(
    system_prompt: str,
    user_prompt: str,
    response_model: Type[BaseModel],
    temperature: float = 0.0,
) -> Tuple[Dict[str, Any], str]:
    """Generate and Pydantic-validate structured JSON using Gemini primary (optional Groq backup).

    Returns:
        (validated_dict, provider_name)
    """
    primary_error = None
    try:
        raw_gemini = _call_gemini_raw(system_prompt, user_prompt, response_model, temperature=temperature)
        return _parse_and_validate(raw_gemini, response_model, provider="gemini"), "gemini"
    except AIProviderError as exc:
        primary_error = exc

    # Optional backup: only engage if explicitly configured via GROQ_API_KEY
    # and primary failed with a transient/rate-limit/unavailable error.
    if _is_groq_backup_enabled() and primary_error.status_code in (429, 502, 503, 504):
        try:
            raw_groq = _call_groq_raw(system_prompt, user_prompt, response_model, temperature=temperature)
            return _parse_and_validate(raw_groq, response_model, provider="groq"), "groq"
        except AIProviderError:
            pass

    raise primary_error
