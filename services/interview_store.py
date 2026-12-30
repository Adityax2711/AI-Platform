"""Persistent Interview Session Store with multi-environment support.

Storage hierarchy (automatic):
  1. Upstash Redis / Vercel KV REST API (when UPSTASH_REDIS_REST_URL + UPSTASH_REDIS_REST_TOKEN
     or KV_REST_API_URL + KV_REST_API_TOKEN are set) — shared across all Vercel serverless instances.
  2. SQLite database (local `data/hireai_interviews.db`, or `/tmp/hireai_interviews.db` on read-only
     serverless filesystems) — survives local server restarts and warm serverless invocations.
  3. HMAC-signed session token (`itsdangerous.URLSafeTimedSerializer`) — tamper-proof, owner-bound
     state token allowing seamless cross-instance continuity on Vercel serverless even before
     attaching an external Redis/KV store.
"""

import hashlib
import json
import os
import sqlite3
import tempfile
import time
from typing import Any, Dict, List, Optional

import httpx
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

SESSION_TTL_SECONDS = 60 * 60 * 24 * 7  # 7 days for completed reports / history
ACTIVE_TOKEN_MAX_AGE = 60 * 60 * 4      # 4 hours for active signed session tokens
_BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def get_stable_secret_key() -> str:
    """Return a stable secret key across serverless instances.

    Prefers FLASK_SECRET_KEY. If unset, derives a deterministic HMAC key from
    server-side environment variables so signed cookies/tokens remain valid across
    Vercel serverless cold starts.
    """
    explicit = (os.getenv("FLASK_SECRET_KEY") or "").strip()
    if explicit:
        return explicit
    seed = "|".join([
        os.getenv("VERCEL_PROJECT_ID", ""),
        os.getenv("GEMINI_API_KEY", ""),
        os.getenv("GROQ_API_KEY", ""),
        _BASE_DIR,
        "hireai-session-v1",
    ])
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()


def _serializer() -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(get_stable_secret_key(), salt="hireai-interview-session-v1")


def sign_session_snapshot(session_obj: Dict[str, Any]) -> str:
    """Create a tamper-proof, owner-bound server-signed snapshot token."""
    return _serializer().dumps(session_obj)


def verify_session_snapshot(token: Optional[str], expected_owner_id: str) -> Optional[Dict[str, Any]]:
    """Verify signature, expiration, and owner_id of a server-signed session token."""
    if not token or not isinstance(token, str):
        return None
    try:
        data = _serializer().loads(token, max_age=ACTIVE_TOKEN_MAX_AGE)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(data, dict):
        return None
    if data.get("owner_id") != expected_owner_id:
        return None
    return data


def _redis_config() -> Optional[tuple[str, str]]:
    url = (os.getenv("UPSTASH_REDIS_REST_URL") or os.getenv("KV_REST_API_URL") or "").strip().rstrip("/")
    token = (os.getenv("UPSTASH_REDIS_REST_TOKEN") or os.getenv("KV_REST_API_TOKEN") or "").strip()
    if url and token:
        return url, token
    return None


def _redis_cmd(command: List[Any]) -> Any:
    cfg = _redis_config()
    if not cfg:
        return None
    url, token = cfg
    try:
        with httpx.Client(timeout=5.0) as client:
            resp = client.post(
                url,
                headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                json=command,
            )
            if resp.status_code == 200:
                return resp.json().get("result")
    except Exception:
        return None
    return None


def _resolve_sqlite_path() -> str:
    custom = (os.getenv("INTERVIEW_DB_PATH") or "").strip()
    if custom:
        return custom
    if os.getenv("VERCEL"):
        return os.path.join(tempfile.gettempdir(), "hireai_interviews.db")
    data_dir = os.path.join(_BASE_DIR, "data")
    try:
        os.makedirs(data_dir, exist_ok=True)
        return os.path.join(data_dir, "hireai_interviews.db")
    except OSError:
        return os.path.join(tempfile.gettempdir(), "hireai_interviews.db")


def _init_sqlite(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS interview_sessions (
            session_id TEXT PRIMARY KEY,
            owner_id TEXT NOT NULL,
            status TEXT NOT NULL,
            created_ts REAL NOT NULL,
            payload_json TEXT NOT NULL
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_interview_owner ON interview_sessions (owner_id, created_ts DESC)"
    )
    conn.commit()


def _get_sqlite_conn() -> sqlite3.Connection:
    db_path = _resolve_sqlite_path()
    conn = sqlite3.connect(db_path, timeout=10)
    _init_sqlite(conn)
    return conn


def get_storage_backend_name() -> str:
    if _redis_config():
        return "upstash_redis_rest"
    return f"sqlite ({_resolve_sqlite_path()})"


def save_session(session_obj: Dict[str, Any]) -> None:
    """Persist an interview session to Redis (if configured) and SQLite."""
    sid = session_obj["session_id"]
    owner_id = session_obj["owner_id"]
    status = session_obj.get("status", "active")
    created_ts = float(session_obj.get("created_ts") or time.time())
    raw_json = json.dumps(session_obj, ensure_ascii=False)

    # 1. Redis / Vercel KV (if configured)
    if _redis_config():
        _redis_cmd(["SET", f"hireai:iv:{sid}", raw_json, "EX", SESSION_TTL_SECONDS])
        _redis_cmd(["SADD", f"hireai:iv_owner:{owner_id}", sid])
        _redis_cmd(["EXPIRE", f"hireai:iv_owner:{owner_id}", SESSION_TTL_SECONDS])

    # 2. SQLite persistent local store
    conn = _get_sqlite_conn()
    try:
        conn.execute(
            """
            INSERT INTO interview_sessions (session_id, owner_id, status, created_ts, payload_json)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(session_id) DO UPDATE SET
                status = excluded.status,
                payload_json = excluded.payload_json
            """,
            (sid, owner_id, status, created_ts, raw_json),
        )
        # Prune expired rows cleanly
        cutoff = time.time() - SESSION_TTL_SECONDS
        conn.execute("DELETE FROM interview_sessions WHERE created_ts < ?", (cutoff,))
        conn.commit()
    finally:
        conn.close()


def load_session(session_id: str) -> Optional[Dict[str, Any]]:
    """Load an interview session by ID from Redis (if configured) or SQLite."""
    if not session_id:
        return None

    if _redis_config():
        raw = _redis_cmd(["GET", f"hireai:iv:{session_id}"])
        if isinstance(raw, str) and raw:
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                pass

    conn = _get_sqlite_conn()
    try:
        row = conn.execute(
            "SELECT payload_json, created_ts FROM interview_sessions WHERE session_id = ?",
            (session_id,),
        ).fetchone()
        if not row:
            return None
        payload_json, created_ts = row
        if time.time() - float(created_ts) > SESSION_TTL_SECONDS:
            conn.execute("DELETE FROM interview_sessions WHERE session_id = ?", (session_id,))
            conn.commit()
            return None
        return json.loads(payload_json)
    finally:
        conn.close()


def list_owner_completed_sessions(owner_id: str) -> List[Dict[str, Any]]:
    """Return all completed interview sessions belonging strictly to owner_id."""
    sessions_by_id: Dict[str, Dict[str, Any]] = {}

    if _redis_config():
        sids = _redis_cmd(["SMEMBERS", f"hireai:iv_owner:{owner_id}"])
        if isinstance(sids, list):
            for sid in sids:
                s = load_session(str(sid))
                if s and s.get("owner_id") == owner_id and s.get("status") == "completed" and s.get("report"):
                    sessions_by_id[s["session_id"]] = s

    conn = _get_sqlite_conn()
    try:
        rows = conn.execute(
            "SELECT payload_json FROM interview_sessions WHERE owner_id = ? AND status = 'completed' ORDER BY created_ts DESC LIMIT 50",
            (owner_id,),
        ).fetchall()
        for (payload_json,) in rows:
            try:
                s = json.loads(payload_json)
                if s.get("owner_id") == owner_id and s.get("report"):
                    sessions_by_id.setdefault(s["session_id"], s)
            except json.JSONDecodeError:
                continue
    finally:
        conn.close()

    ordered = sorted(sessions_by_id.values(), key=lambda x: x.get("created_at", ""), reverse=True)
    return ordered
