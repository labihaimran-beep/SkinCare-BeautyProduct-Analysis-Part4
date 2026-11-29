import io
import os
import shutil
import tempfile
from datetime import datetime, timedelta, timezone

_TMP = tempfile.mkdtemp(prefix="pvs-tests-")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_TMP}/test.db", "LOCAL_STORAGE_DIR": f"{_TMP}/storage",
    "SCHEDULER_ENABLED": "false", "YOUTUBE_MODE": "mock", "STORAGE_BACKEND": "local",
    "SECRET_KEY": "test-secret-key-that-is-at-least-32-bytes-long", "FRONTEND_URL": "http://localhost:3000",
})

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from PIL import Image  # noqa: E402

from app.database import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    from app import models  # noqa: F401
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    shutil.rmtree(f"{_TMP}/storage", ignore_errors=True)
    yield


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


def signup(client, email="a@example.com", name="Ann"):
    r = client.post("/api/auth/register", json={"email": email, "name": name, "password": "password123"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def auth(client):
    return signup(client)


def png_bytes(size=(300, 200), color=(200, 40, 40)):
    buf = io.BytesIO()
    Image.new("RGB", size, color).save(buf, "PNG")
    return buf.getvalue()


def connect_youtube(client, headers):
    url = client.get("/api/youtube/connect", headers=headers).json()["auth_url"]
    from urllib.parse import parse_qs, urlparse
    q = parse_qs(urlparse(url).query)
    r = client.get("/api/youtube/callback", params={"code": q["code"][0], "state": q["state"][0]},
                   follow_redirects=False)
    assert r.status_code in (302, 307) and "youtube=connected" in r.headers["location"], r.headers
    return r


def upload_video(client, headers, title="Demo video", **form):
    r = client.post("/api/videos", headers=headers, data={"title": title, **form},
                    files={"file": ("demo.mp4", b"\x00\x00\x00\x18ftypmp42" + b"0" * 2048, "video/mp4")})
    assert r.status_code == 201, r.text
    return r.json()


def future(minutes=10):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()
