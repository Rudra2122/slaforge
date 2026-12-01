"""API key generation and digests.

Keys are 256-bit random tokens, so a fast keyed hash (HMAC-SHA256 with a server-side
pepper) is appropriate; slow password hashes (bcrypt/argon2) exist to protect
*low-entropy* secrets and would add ~50-100 ms per request for no benefit here.
The plaintext key is returned exactly once at creation/rotation and never stored,
logged, cached or used as a Redis key (V1 used f"tenant_auth:{api_key}").
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

from app.config import settings

PREFIX = "sf2_"


def generate_key() -> str:
    return PREFIX + secrets.token_urlsafe(32)


def digest(key: str, pepper: str | None = None) -> str:
    return hmac.new((pepper or settings.api_key_pepper).encode(), key.encode(), hashlib.sha256).hexdigest()


def display_prefix(key: str) -> str:
    return key[:8]


def constant_time_equals(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode(), b.encode())
