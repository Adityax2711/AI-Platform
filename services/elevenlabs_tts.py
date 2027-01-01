"""ElevenLabs Text-to-Speech Service (Server-Side Proxy).

Reads ELEVENLABS_API_KEY, ELEVENLABS_VOICE_ID, and ELEVENLABS_MODEL_ID strictly
from environment variables. Never exposes API keys to the browser.
Returns structured errors so the frontend can seamlessly fall back to browser
speechSynthesis when ElevenLabs is unavailable or unconfigured.
"""

import os
from typing import Tuple

import httpx
from dotenv import load_dotenv

load_dotenv()

ELEVENLABS_API_BASE = "https://api.elevenlabs.io/v1/text-to-speech"
DEFAULT_VOICE_ID = "bajNon13EdhNMndG3z05"
DEFAULT_MODEL_ID = "eleven_flash_v2_5"
MAX_TTS_CHARS = 1800
TTS_TIMEOUT_SEC = 18.0


class ElevenLabsTTSError(Exception):
    """Safe domain error allowing graceful browser TTS fallback."""

    def __init__(self, message: str, status_code: int = 502) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def is_elevenlabs_configured() -> bool:
    load_dotenv()
    return bool((os.getenv("ELEVENLABS_API_KEY") or "").strip())


def synthesize_speech(text: str) -> Tuple[bytes, str]:
    """Synthesize interview speech via ElevenLabs and return (audio_bytes, mime_type)."""
    load_dotenv()
    api_key = (os.getenv("ELEVENLABS_API_KEY") or "").strip()
    if not api_key:
        raise ElevenLabsTTSError(
            "ElevenLabs TTS is not configured on the server.",
            status_code=503,
        )

    cleaned = " ".join((text or "").split()).strip()
    if not cleaned:
        raise ElevenLabsTTSError("Text is required for speech synthesis.", status_code=400)

    if len(cleaned) > MAX_TTS_CHARS:
        cleaned = cleaned[:MAX_TTS_CHARS].rsplit(" ", 1)[0] + "..."

    voice_id = (os.getenv("ELEVENLABS_VOICE_ID") or DEFAULT_VOICE_ID).strip() or DEFAULT_VOICE_ID
    model_id = (os.getenv("ELEVENLABS_MODEL_ID") or DEFAULT_MODEL_ID).strip() or DEFAULT_MODEL_ID

    url = f"{ELEVENLABS_API_BASE}/{voice_id}"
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
        with httpx.Client(timeout=TTS_TIMEOUT_SEC) as client:
            resp = client.post(url, headers=headers, json=payload)
    except httpx.TimeoutException:
        raise ElevenLabsTTSError("ElevenLabs voice synthesis timed out.", status_code=504)
    except Exception:
        raise ElevenLabsTTSError("Unable to reach ElevenLabs voice service.", status_code=502)

    if resp.status_code in (401, 403):
        raise ElevenLabsTTSError("ElevenLabs authentication failed.", status_code=503)
    if resp.status_code == 429:
        raise ElevenLabsTTSError("ElevenLabs rate limit or quota reached.", status_code=429)
    if resp.status_code >= 400 or not resp.content:
        raise ElevenLabsTTSError("ElevenLabs failed to synthesize audio.", status_code=502)

    return resp.content, "audio/mpeg"
