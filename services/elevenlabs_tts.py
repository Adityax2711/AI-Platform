"""ElevenLabs Text-to-Speech Service (Server-Side Proxy).

Reads ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, and ELEVENLABS_MODEL_ID strictly
from environment variables. Never hardcodes credentials, never silently
substitutes unconfigured voice/model IDs, and never exposes API keys to clients.
"""

import os
from typing import Dict, Tuple

import httpx
from dotenv import load_dotenv

ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
OUTPUT_FORMAT = "mp3_44100_128"
MAX_TTS_CHARS = 1800
TTS_TIMEOUT = httpx.Timeout(20.0, connect=8.0)


class ElevenLabsTTSError(Exception):
    """Safe domain error carrying HTTP status and non-secret error code."""

    def __init__(self, message: str, status_code: int = 502, error_code: str = "tts_error") -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code


def _read_config() -> Tuple[str, str, str]:
    """Load ElevenLabs credentials/settings strictly from environment variables."""
    load_dotenv()
    api_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip()
    voice_id = (os.getenv("ELEVENLABS_VOICE_ID") or "").strip()
    model_id = (os.getenv("ELEVENLABS_MODEL_ID") or "").strip()
    return api_key, voice_id, model_id


def get_elevenlabs_status() -> Dict[str, object]:
    """Return safe configuration diagnostics without exposing secrets."""
    api_key, voice_id, model_id = _read_config()
    return {
        "api_key_set": bool(api_key),
        "voice_id_set": bool(voice_id),
        "model_id_set": bool(model_id),
        "voice_id": voice_id or None,
        "model_id": model_id or None,
        "output_format": OUTPUT_FORMAT,
        "configured": bool(api_key and voice_id and model_id),
    }


def is_elevenlabs_configured() -> bool:
    api_key, voice_id, model_id = _read_config()
    return bool(api_key and voice_id and model_id)


def _extract_error_detail(resp: httpx.Response) -> Tuple[str, str]:
    """Safely parse ElevenLabs JSON error code & message without logging headers/keys."""
    try:
        payload = resp.json()
        detail = payload.get("detail") if isinstance(payload, dict) else None
        if isinstance(detail, dict):
            code = str(detail.get("code") or detail.get("status") or "").strip()
            msg = str(detail.get("message") or "").strip()
            return code, msg
        if isinstance(detail, str):
            return "", detail.strip()
    except Exception:
        pass
    return "", ""


def synthesize_speech(text: str) -> Tuple[bytes, str]:
    """Synthesize interview speech via ElevenLabs and return (audio_bytes, mime_type)."""
    api_key, voice_id, model_id = _read_config()
    if not api_key:
        raise ElevenLabsTTSError(
            "ELEVENLABS_API_KEY is not configured on the server.",
            status_code=503,
            error_code="missing_api_key",
        )
    if not voice_id:
        raise ElevenLabsTTSError(
            "ELEVENLABS_VOICE_ID is not configured on the server.",
            status_code=503,
            error_code="missing_voice_id",
        )
    if not model_id:
        raise ElevenLabsTTSError(
            "ELEVENLABS_MODEL_ID is not configured on the server.",
            status_code=503,
            error_code="missing_model_id",
        )

    cleaned = " ".join((text or "").split()).strip()
    if not cleaned:
        raise ElevenLabsTTSError(
            "Text is required for speech synthesis.",
            status_code=400,
            error_code="empty_text",
        )

    if len(cleaned) > MAX_TTS_CHARS:
        cleaned = cleaned[:MAX_TTS_CHARS].rsplit(" ", 1)[0] + "..."

    url = f"{ELEVENLABS_API_BASE}/{voice_id}?output_format={OUTPUT_FORMAT}"
    headers = {
        "xi-api-key": api_key,
        "Content-Type": "application/json",
        "Accept": "audio/mpeg",
    }
    payload = {
        "text": cleaned,
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.48,
            "similarity_boost": 0.78,
            "style": 0.15,
            "use_speaker_boost": True,
        },
    }

    try:
        with httpx.Client(timeout=TTS_TIMEOUT) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise ElevenLabsTTSError(
            "ElevenLabs voice synthesis timed out. Using browser voice fallback.",
            status_code=504,
            error_code="timeout",
        )
    except Exception:
        raise ElevenLabsTTSError(
            "Unable to reach ElevenLabs voice service. Using browser voice fallback.",
            status_code=502,
            error_code="network_error",
        )

    if resp.status_code >= 400:
        err_code, err_msg = _extract_error_detail(resp)
        if resp.status_code == 401:
            if err_code == "missing_permissions":
                raise ElevenLabsTTSError(
                    "ElevenLabs API key lacks Text-to-Speech permission.",
                    status_code=503,
                    error_code="missing_permissions",
                )
            raise ElevenLabsTTSError(
                "ElevenLabs authentication failed. Check ELEVENLABS_API_KEY.",
                status_code=503,
                error_code="invalid_api_key",
            )
        if resp.status_code == 402:
            if "library" in err_msg.lower() or err_code == "paid_plan_required":
                raise ElevenLabsTTSError(
                    "Configured ElevenLabs voice requires a paid plan (library voice). Switch ELEVENLABS_VOICE_ID to a premade default voice.",
                    status_code=402,
                    error_code="paid_plan_required",
                )
            raise ElevenLabsTTSError(
                "ElevenLabs quota or billing limit reached for this account.",
                status_code=402,
                error_code="quota_exhausted",
            )
        if resp.status_code == 404:
            raise ElevenLabsTTSError(
                "Configured ELEVENLABS_VOICE_ID was not found in ElevenLabs.",
                status_code=404,
                error_code="invalid_voice_id",
            )
        if resp.status_code == 422:
            raise ElevenLabsTTSError(
                "Invalid ElevenLabs model ID or synthesis parameter.",
                status_code=422,
                error_code="invalid_model_or_params",
            )
        if resp.status_code == 429:
            raise ElevenLabsTTSError(
                "ElevenLabs rate limit or character quota exceeded.",
                status_code=429,
                error_code="rate_limited",
            )
        raise ElevenLabsTTSError(
            f"ElevenLabs returned HTTP {resp.status_code}. Using browser voice fallback.",
            status_code=502,
            error_code=err_code or f"http_{resp.status_code}",
        )

    content_type = (resp.headers.get("content-type") or "").lower()
    if "audio/" not in content_type or len(resp.content) < 256:
        raise ElevenLabsTTSError(
            "ElevenLabs returned an unexpected non-audio response.",
            status_code=502,
            error_code="invalid_audio_response",
        )

    return resp.content, "audio/mpeg"
