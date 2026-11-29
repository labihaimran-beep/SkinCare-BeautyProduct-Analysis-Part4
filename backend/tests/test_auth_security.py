import jwt
import pytest
from app.security import (create_token, decode_token, decrypt, encrypt, hash_password, verify_password)
from .conftest import signup


def test_register_login_me(client):
    h = signup(client)
    assert client.get("/api/auth/me", headers=h).json()["email"] == "a@example.com"
    r = client.post("/api/auth/login", json={"email": "A@Example.com", "password": "password123"})
    assert r.status_code == 200 and r.json()["access_token"]


def test_duplicate_wrong_password_and_validation(client):
    signup(client)
    dup = client.post("/api/auth/register", json={"email": "a@example.com", "name": "x", "password": "password123"})
    assert dup.status_code == 409
    assert client.post("/api/auth/login", json={"email": "a@example.com", "password": "nope"}).status_code == 401
    assert client.post("/api/auth/register", json={"email": "b@example.com", "name": "x", "password": "short"}).status_code == 422
    assert client.post("/api/auth/register", json={"email": "not-an-email", "name": "x", "password": "password123"}).status_code == 422


def test_requires_token(client):
    assert client.get("/api/projects").status_code == 401
    assert client.get("/api/projects", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_password_hash_and_token_purpose():
    h = hash_password("secret-pass")
    assert h != "secret-pass" and verify_password("secret-pass", h) and not verify_password("other", h)
    t = create_token("1", 5, purpose="media")
    with pytest.raises(jwt.PyJWTError):
        decode_token(t, "access")  # a media link can never be used as a login token
    assert decode_token(t, "media")["sub"] == "1"
    with pytest.raises(jwt.PyJWTError):
        decode_token(create_token("1", -1), "access")  # expired


def test_token_encryption_roundtrip():
    enc = encrypt("refresh-token-123")
    assert enc != "refresh-token-123" and decrypt(enc) == "refresh-token-123"
