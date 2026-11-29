from datetime import datetime, timedelta, timezone

from app.database import utcnow
from app.models import ScheduledPost, YouTubeAccount
from app.services.publisher import process_due_posts, publish_post, recover_stuck_posts
from .conftest import connect_youtube, future, upload_video


def schedule(client, h, video_id, minutes=10, **kw):
    return client.post("/api/posts", headers=h, json={"video_id": video_id, "scheduled_at": future(minutes), **kw})


def make_due(db, post_id):
    p = db.get(ScheduledPost, post_id)
    p.next_run_at = utcnow() - timedelta(seconds=5)
    db.commit()


def setup(client, auth, title="Demo"):
    connect_youtube(client, auth)
    v = upload_video(client, auth, title=title)
    r = schedule(client, auth, v["id"])
    assert r.status_code == 201, r.text
    return v, r.json()


# ---------------- scheduling API rules ----------------
def test_requires_connected_channel(client, auth):
    v = upload_video(client, auth)
    r = schedule(client, auth, v["id"])
    assert r.status_code == 400 and "Connect" in r.json()["detail"]


def test_time_validation(client, auth):
    connect_youtube(client, auth)
    v = upload_video(client, auth)
    assert schedule(client, auth, v["id"], minutes=-5).status_code == 422          # past
    assert schedule(client, auth, v["id"], minutes=0).status_code == 422           # too soon
    naive = client.post("/api/posts", headers=auth, json={"video_id": v["id"], "scheduled_at": "2030-01-01T10:00:00"})
    assert naive.status_code == 422                                                # no timezone -> ambiguous


def test_timezone_offsets_are_normalised_to_utc(client, auth):
    connect_youtube(client, auth)
    v = upload_video(client, auth)
    local = (datetime.now(timezone.utc) + timedelta(hours=2)).astimezone(timezone(timedelta(hours=5)))
    r = client.post("/api/posts", headers=auth, json={"video_id": v["id"], "scheduled_at": local.isoformat()})
    assert r.status_code == 201 and r.json()["scheduled_at"].endswith("Z")
    got = datetime.fromisoformat(r.json()["scheduled_at"].replace("Z", "+00:00"))
    assert abs((got - local).total_seconds()) < 1


def test_one_active_post_per_video_and_edit_delete(client, auth):
    v, post = setup(client, auth)
    assert schedule(client, auth, v["id"]).status_code == 409
    new_time = future(120)
    r = client.patch(f"/api/posts/{post['id']}", headers=auth,
                     json={"scheduled_at": new_time, "title": "Override title", "privacy": "private"})
    assert r.status_code == 200 and r.json()["title"] == "Override title" and r.json()["privacy"] == "private"
    assert client.get("/api/posts?status=scheduled", headers=auth).json()[0]["id"] == post["id"]
    assert client.delete(f"/api/videos/{v['id']}", headers=auth).status_code == 409  # active post blocks deletion
    assert client.delete(f"/api/posts/{post['id']}", headers=auth).status_code == 204
    assert client.delete(f"/api/videos/{v['id']}", headers=auth).status_code == 204


def test_posts_are_private_to_their_owner(client, auth):
    from .conftest import signup
    _, post = setup(client, auth)
    other = signup(client, "b@example.com")
    assert client.get(f"/api/posts/{post['id']}", headers=other).status_code == 404
    assert client.delete(f"/api/posts/{post['id']}", headers=other).status_code == 404
    assert client.get("/api/posts", headers=other).json() == []


# ---------------- publisher ----------------
def test_due_post_is_published_automatically(client, auth, db):
    v, post = setup(client, auth)
    assert process_due_posts() == []                         # not due yet -> untouched
    make_due(db, post["id"])
    assert process_due_posts() == [post["id"]]
    p = client.get(f"/api/posts/{post['id']}", headers=auth).json()
    assert p["status"] == "success" and p["youtube_url"].startswith("https://www.youtube.com/watch?v=")
    assert p["published_at"] and p["attempts"] == 1 and p["last_error"] is None
    assert process_due_posts() == []                         # never published twice


def test_claim_is_atomic_second_worker_gets_nothing(client, auth, db):
    _, post = setup(client, auth)
    make_due(db, post["id"])
    assert publish_post(post["id"]) is True
    assert publish_post(post["id"]) is False


def test_retryable_error_is_retried_then_fails_after_max_attempts(client, auth, db):
    _, post = setup(client, auth, title="Flaky [fail-retry]")
    for attempt in (1, 2):
        make_due(db, post["id"])
        process_due_posts()
        db.expire_all()
        p = db.get(ScheduledPost, post["id"])
        assert p.status == "scheduled" and p.attempts == attempt and "Simulated temporary" in p.last_error
        assert p.next_run_at > utcnow()                      # backed off, not hammering YouTube
    make_due(db, post["id"])
    process_due_posts()
    db.expire_all()
    p = db.get(ScheduledPost, post["id"])
    assert p.status == "failed" and p.attempts == 3


def test_permanent_error_fails_immediately_and_retry_endpoint_works(client, auth, db):
    v, post = setup(client, auth, title="Bad [fail-permanent]")
    make_due(db, post["id"])
    process_due_posts()
    p = client.get(f"/api/posts/{post['id']}", headers=auth).json()
    assert p["status"] == "failed" and p["attempts"] == 1 and "permanent" in p["last_error"]
    client.patch(f"/api/videos/{v['id']}", headers=auth, json={"title": "Fixed title"})
    r = client.post(f"/api/posts/{post['id']}/retry", headers=auth)   # background task runs inline in tests
    assert r.status_code == 200
    assert client.get(f"/api/posts/{post['id']}", headers=auth).json()["status"] == "success"


def test_publish_now(client, auth):
    _, post = setup(client, auth)
    assert client.post(f"/api/posts/{post['id']}/publish-now", headers=auth).status_code == 200
    p = client.get(f"/api/posts/{post['id']}", headers=auth).json()
    assert p["status"] == "success"
    assert client.post(f"/api/posts/{post['id']}/publish-now", headers=auth).status_code == 409
    assert client.patch(f"/api/posts/{post['id']}", headers=auth, json={"title": "x"}).status_code == 409


def test_channel_disconnected_after_scheduling_fails_with_clear_message(client, auth, db):
    _, post = setup(client, auth)
    client.delete("/api/youtube/disconnect", headers=auth)
    make_due(db, post["id"])
    process_due_posts()
    p = client.get(f"/api/posts/{post['id']}", headers=auth).json()
    assert p["status"] == "failed" and "No YouTube channel" in p["last_error"]


def test_needs_reauth_account_blocks_publishing(client, auth, db):
    _, post = setup(client, auth)
    db.query(YouTubeAccount).update({"status": "needs_reauth"})
    db.commit()
    make_due(db, post["id"])
    process_due_posts()
    assert "Reconnect" in client.get(f"/api/posts/{post['id']}", headers=auth).json()["last_error"]


def test_stuck_pending_posts_are_requeued(client, auth, db):
    _, post = setup(client, auth)
    p = db.get(ScheduledPost, post["id"])
    p.status, p.started_at = "pending", utcnow() - timedelta(hours=3)
    db.commit()
    assert recover_stuck_posts() == 1
    db.expire_all()
    assert db.get(ScheduledPost, post["id"]).status == "scheduled"


def test_fresh_pending_post_is_not_requeued_or_deletable(client, auth, db):
    _, post = setup(client, auth)
    p = db.get(ScheduledPost, post["id"])
    p.status, p.started_at = "pending", utcnow()
    db.commit()
    assert recover_stuck_posts() == 0
    assert client.delete(f"/api/posts/{post['id']}", headers=auth).status_code == 409


def test_video_deleted_after_publish_keeps_history(client, auth, db):
    v, post = setup(client, auth)
    client.post(f"/api/posts/{post['id']}/publish-now", headers=auth)
    assert client.delete(f"/api/videos/{v['id']}", headers=auth).status_code == 204
    p = client.get(f"/api/posts/{post['id']}", headers=auth).json()
    assert p["status"] == "success" and p["video_id"] is None and p["video_title"] == "Demo"


def test_dashboard_counts(client, auth, db):
    v, post = setup(client, auth)
    d = client.get("/api/dashboard", headers=auth).json()
    assert d["counts"] == {"scheduled": 1, "pending": 0, "success": 0, "failed": 0}
    assert d["totals"]["videos"] == 1 and d["youtube"]["connected"] and len(d["upcoming"]) == 1
    client.post(f"/api/posts/{post['id']}/publish-now", headers=auth)
    d = client.get("/api/dashboard", headers=auth).json()
    assert d["counts"]["success"] == 1 and d["recent_published"][0]["youtube_url"]
