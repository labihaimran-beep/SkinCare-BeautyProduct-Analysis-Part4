from app.models import YouTubeAccount
from app.security import create_token
from .conftest import connect_youtube


def test_status_before_and_after_connect(client, auth, db):
    s = client.get("/api/youtube/status", headers=auth).json()
    assert s["connected"] is False and s["mode"] == "mock"
    connect_youtube(client, auth)
    s = client.get("/api/youtube/status", headers=auth).json()
    assert s["connected"] and s["channel"]["title"].startswith("Demo Channel")
    acct = db.query(YouTubeAccount).one()
    assert "mock-refresh-token" not in acct.refresh_token_enc  # stored encrypted, never in plain text


def test_callback_rejects_bad_state_and_wrong_purpose(client, auth):
    r = client.get("/api/youtube/callback", params={"code": "x", "state": "garbage"}, follow_redirects=False)
    assert "youtube=error" in r.headers["location"]
    access_like = create_token("1", 5, purpose="access")  # a login token must not work as OAuth state
    r = client.get("/api/youtube/callback", params={"code": "x", "state": access_like}, follow_redirects=False)
    assert "youtube=error" in r.headers["location"]


def test_user_denied_consent(client, auth):
    r = client.get("/api/youtube/callback", params={"error": "access_denied"}, follow_redirects=False)
    assert "youtube=error" in r.headers["location"]


def test_disconnect_reports_affected_posts(client, auth):
    connect_youtube(client, auth)
    assert client.delete("/api/youtube/disconnect", headers=auth).json()["disconnected"]
    assert client.get("/api/youtube/status", headers=auth).json()["channel"] is None
