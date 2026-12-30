"""Configurable AI provider abstraction (Gemini primary + optional Groq backup).

Uses:
  - Primary: Official Google Gen AI Python SDK (google-genai)
  - Optional Backup: Official Groq Python SDK (groq)

All API keys and model names are loaded strictly from environment variables via
python-dotenv. Never exposes provider credentials, stack traces, or private resume data.
"""

import json
import os
import re
import time
from typing import Any, Dict, Tuple, Type

from dotenv import load_dotenv
from google import genai
from google.genai import types
from groq import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    Groq,
    RateLimitError,
)
from pydantic import BaseModel, ValidationError

load_dotenv()

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL = "openai/gpt-oss-20b"
DEFAULT_TIMEOUT_MS = 45_000


class AIProviderError(Exception):
    """Safe, user-facing exception for AI provider and validation errors."""

    def __init__(
        self,
        message: str,
        status_code: int = 502,
        provider: str = "gemini",
        fallback_eligible: bool = False,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.provider = provider
        self.fallback_eligible = fallback_eligible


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
            fallback_eligible=True,
        )

    json_str = _strip_code_fences(raw_text)
    try:
        parsed = json.loads(json_str)
    except (json.JSONDecodeError, TypeError):
        raise AIProviderError(
            "AI returned a malformed response that could not be parsed as JSON.",
            status_code=502,
            provider=provider,
            fallback_eligible=False,
        )

    if not isinstance(parsed, dict):
        raise AIProviderError(
            "AI returned an unexpected data structure.",
            status_code=502,
            provider=provider,
            fallback_eligible=False,
        )

    try:
        validated = response_model.model_validate(parsed)
    except ValidationError:
        raise AIProviderError(
            "AI response failed structured schema validation.",
            status_code=502,
            provider=provider,
            fallback_eligible=False,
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
            fallback_eligible=False,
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
                    fallback_eligible=True,
                )
            return raw_output
        except AIProviderError:
            raise
        except Exception as exc:
            last_exc = exc
            err_str = str(exc).lower()
            # Never retry or fall back on authentication / invalid API configuration errors
            if any(tok in err_str for tok in ("401", "403", "api key", "api_key", "permission", "invalid argument", "unauthenticated")):
                raise AIProviderError(
                    "AI service authentication or configuration failed. Please check server settings.",
                    status_code=503,
                    provider="gemini",
                    fallback_eligible=False,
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
            fallback_eligible=True,
        )
    if any(tok in err_str for tok in ("429", "rate", "quota", "resource_exhausted")):
        raise AIProviderError(
            "AI provider rate limit reached. Please wait a moment and try again.",
            status_code=429,
            provider="gemini",
            fallback_eligible=True,
        )
    raise AIProviderError(
        "AI service is temporarily unavailable. Please try again.",
        status_code=502,
        provider="gemini",
        fallback_eligible=True,
    )


def _is_groq_backup_enabled() -> bool:
    """Groq backup is ONLY enabled when GROQ_API_KEY is explicitly configured
    and ENABLE_GROQ_BACKUP is not disabled."""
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
    """Call Groq via the official Groq Python SDK requesting strict JSON output."""
    load_dotenv()
    api_key = (os.getenv("GROQ_API_KEY") or "").strip()
    if not api_key:
        raise AIProviderError(
            "Backup AI provider is not configured.",
            status_code=503,
            provider="groq",
            fallback_eligible=False,
        )

    model_name = (os.getenv("GROQ_MODEL") or DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    timeout_sec = _get_timeout_ms() / 1000.0
    schema_hint = json.dumps(response_model.model_json_schema())

    client = Groq(api_key=api_key, timeout=timeout_sec, max_retries=1)

    try:
        completion = client.chat.completions.create(
            model=model_name,
            temperature=temperature,
            response_format={"type": "json_object"},
            messages=[
                {
                    "role": "system",
                    "content": (
                        f"{system_prompt}\n\n"
                        f"Return strictly valid JSON conforming to this JSON Schema:\n{schema_hint}"
                    ),
                },
                {"role": "user", "content": user_prompt},
            ],
        )
    except APITimeoutError:
        raise AIProviderError(
            "Backup AI provider timed out. Please try again.",
            status_code=504,
            provider="groq",
        )
    except RateLimitError:
        raise AIProviderError(
            "Backup AI provider rate limit reached. Please wait a moment and try again.",
            status_code=429,
            provider="groq",
        )
    except AuthenticationError:
        raise AIProviderError(
            "Backup AI provider authentication failed.",
            status_code=503,
            provider="groq",
        )
    except APIConnectionError:
        raise AIProviderError(
            "Backup AI provider could not be reached.",
            status_code=502,
            provider="groq",
        )
    except APIStatusError as exc:
        code = getattr(exc, "status_code", 502) or 502
        if code == 429:
            raise AIProviderError(
                "Backup AI provider rate limit reached.",
                status_code=429,
                provider="groq",
            )
        if code in (401, 403):
            raise AIProviderError(
                "Backup AI provider authentication failed.",
                status_code=503,
                provider="groq",
            )
        raise AIProviderError(
            "Backup AI provider failed to process the request.",
            status_code=502,
            provider="groq",
        )
    except Exception:
        raise AIProviderError(
            "Backup AI provider encountered an unexpected error.",
            status_code=502,
            provider="groq",
        )

    try:
        content = completion.choices[0].message.content
    except (AttributeError, IndexError, TypeError):
        content = None

    if not content or not isinstance(content, str):
        raise AIProviderError(
            "Backup AI provider returned an empty response.",
            status_code=502,
            provider="groq",
        )
    return content


def _has_gemini_key() -> bool:
    load_dotenv()
    return bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip())


def generate_structured_json(
    system_prompt: str,
    user_prompt: str,
    response_model: Type[BaseModel],
    temperature: float = 0.0,
) -> Tuple[Dict[str, Any], str]:
    """Generate and Pydantic-validate structured JSON using Gemini primary (optional Groq backup).

    - When GEMINI_API_KEY is configured: Gemini runs as primary, and Groq is ONLY invoked on
      eligible transient errors, rate limits, timeouts, or temporary unavailability (never on
      Gemini authentication or invalid API configuration errors).
    - When GEMINI_API_KEY is not configured on the server, but GROQ_API_KEY IS explicitly
      configured: Groq runs directly as the configured provider.

    Returns:
        (validated_dict, provider_name)
    """
    if not _has_gemini_key():
        if _is_groq_backup_enabled():
            raw_groq = _call_groq_raw(system_prompt, user_prompt, response_model, temperature=temperature)
            return _parse_and_validate(raw_groq, response_model, provider="groq"), "groq"
        raise AIProviderError(
            "AI extraction service is not configured on the server. Set GEMINI_API_KEY or GROQ_API_KEY in environment variables and redeploy.",
            status_code=503,
            provider="gemini",
            fallback_eligible=False,
        )

    primary_error = None
    try:
        raw_gemini = _call_gemini_raw(system_prompt, user_prompt, response_model, temperature=temperature)
        return _parse_and_validate(raw_gemini, response_model, provider="gemini"), "gemini"
    except AIProviderError as exc:
        primary_error = exc

    if primary_error.fallback_eligible and _is_groq_backup_enabled():
        try:
            raw_groq = _call_groq_raw(system_prompt, user_prompt, response_model, temperature=temperature)
            return _parse_and_validate(raw_groq, response_model, provider="groq"), "groq"
        except AIProviderError as backup_error:
            combined_status = (
                429
                if (primary_error.status_code == 429 and backup_error.status_code == 429)
                else 504
                if (primary_error.status_code == 504 and backup_error.status_code == 504)
                else 503
            )
            raise AIProviderError(
                "Both primary and backup AI providers are currently unavailable. "
                "Your input has been preserved—please try again shortly.",
                status_code=combined_status,
                provider="groq",
                fallback_eligible=False,
            )

    raise primary_error


DEFAULT_WHISPER_MODEL = "whisper-large-v3-turbo"


def transcribe_audio(audio_bytes: bytes, filename: str = "answer.webm", mime_type: str = "audio/webm") -> str:
    """Transcribe spoken interview audio using Groq Whisper (primary for audio) or Gemini fallback.

    Audio is processed strictly in-memory and never saved permanently.
    """
    if not audio_bytes:
        raise AIProviderError("Recorded audio is empty. Please speak into your microphone and try again.", status_code=400)

    load_dotenv()
    groq_key = (os.getenv("GROQ_API_KEY") or "").strip()
    gemini_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()

    if groq_key:
        whisper_model = (os.getenv("GROQ_WHISPER_MODEL") or DEFAULT_WHISPER_MODEL).strip() or DEFAULT_WHISPER_MODEL
        try:
            client = Groq(api_key=groq_key, timeout=30.0, max_retries=1)
            result = client.audio.transcriptions.create(
                file=(filename, audio_bytes, mime_type),
                model=whisper_model,
                language="en",
            )
            text = (getattr(result, "text", None) or "").strip()
            if text:
                return text
        except Exception:
            if not gemini_key:
                raise AIProviderError(
                    "Voice transcription failed. Please try speaking again or type your answer below.",
                    status_code=502,
                    provider="groq",
                )

    if gemini_key:
        model_name = (os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        try:
            client = genai.Client(api_key=gemini_key, http_options=types.HttpOptions(timeout=30_000))
            response = client.models.generate_content(
                model=model_name,
                contents=[
                    types.Part.from_bytes(data=audio_bytes, mime_type=mime_type),
                    "Transcribe this spoken interview answer accurately into plain text. Return only the spoken words with no commentary.",
                ],
            )
            text = (getattr(response, "text", None) or "").strip()
            if text:
                return text
        except Exception:
            pass

    raise AIProviderError(
        "Voice transcription service is unavailable. Please type your answer directly below.",
        status_code=503,
    )
