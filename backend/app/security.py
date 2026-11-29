import base64
import hashlib
import hmac
import os
from datetime import timedelta

import jwt
from cryptography.fernet import Fernet

from .config import get_settings
from .database import utcnow

_ALGO = "HS256"


# ---- passwords (stdlib scrypt: no extra dependency, memory-hard) ----
def hash_password(password: str) -> str:
    salt = os.urandom(16)
    n, r, p = 2**14, 8, 1
    dk = hashlib.scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=32)
    return f"scrypt${n}${r}${p}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        scheme, n, r, p, salt, digest = stored.split("$")
        if scheme != "scrypt":
            return False
        dk = hashlib.scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=32)
        return hmac.compare_digest(dk.hex(), digest)
    except Exception:
        return False


# ---- JWT (access tokens, OAuth state, signed media links) ----
def create_token(subject: str, minutes: int, purpose: str = "access", **extra) -> str:
    payload = {"sub": subject, "purpose": purpose, "exp": utcnow() + timedelta(minutes=minutes), **extra}
    return jwt.encode(payload, get_settings().secret_key, algorithm=_ALGO)


def decode_token(token: str, purpose: str = "access") -> dict:
    """Raises jwt.PyJWTError if invalid/expired or issued for another purpose."""
    data = jwt.decode(token, get_settings().secret_key, algorithms=[_ALGO])
    if data.get("purpose") != purpose:
        raise jwt.InvalidTokenError("wrong token purpose")
    return data


# ---- encryption of stored YouTube refresh tokens ----
def _fernet() -> Fernet:
    s = get_settings()
    key = s.encryption_key.encode() if s.encryption_key else base64.urlsafe_b64encode(
        hashlib.sha256(s.secret_key.encode()).digest()
    )
    return Fernet(key)


def encrypt(plain: str) -> str:
    return _fernet().encrypt(plain.encode()).decode()


def decrypt(token: str) -> str:
    return _fernet().decrypt(token.encode()).decode()
