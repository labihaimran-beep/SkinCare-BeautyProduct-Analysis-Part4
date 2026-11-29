"""Publishing + scheduling logic (no HTTP). Used by the background scheduler and by the 'publish now' endpoint.

Safety properties
  * A post is *claimed* with a single atomic UPDATE (scheduled -> pending), so two workers / a 'publish now' click
    and the scheduler can never upload the same post twice.
  * Retryable failures go back to 'scheduled' with a back-off; permanent ones become 'failed' with a readable reason.
  * Posts stuck in 'pending' (process crashed mid-upload) are re-queued after STUCK_AFTER_MINUTES.
"""
import logging
import tempfile
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import SessionLocal, utcnow
from ..models import FAILED, PENDING, SCHEDULED, SUCCESS, ScheduledPost, Video, YouTubeAccount
from ..security import decrypt
from ..storage import get_storage
from .youtube import UploadMeta, YouTubeError, get_youtube

log = logging.getLogger("publisher")


def effective_meta(post: ScheduledPost, video: Video) -> dict:
    return {
        "title": post.title or video.title,
        "description": post.description if post.description is not None else video.description,
        "tags": post.tags if post.tags is not None else (video.tags or []),
        "privacy": post.privacy or video.privacy,
    }


def process_due_posts(session_factory=SessionLocal, limit: int = 10) -> list[int]:
    """Publish every post whose time has come. Returns the ids that were attempted."""
    now = utcnow()
    with session_factory() as db:
        ids = list(db.scalars(
            select(ScheduledPost.id)
            .where(ScheduledPost.status == SCHEDULED, ScheduledPost.next_run_at <= now)
            .order_by(ScheduledPost.next_run_at).limit(limit)
        ))
    attempted = []
    for pid in ids:
        if publish_post(pid, session_factory):
            attempted.append(pid)
    return attempted


def recover_stuck_posts(session_factory=SessionLocal) -> int:
    s = get_settings()
    cutoff = utcnow() - timedelta(minutes=s.stuck_after_minutes)
    with session_factory() as db:
        res = db.execute(
            update(ScheduledPost)
            .where(ScheduledPost.status == PENDING, ScheduledPost.started_at < cutoff)
            .values(status=SCHEDULED, next_run_at=utcnow(),
                    last_error="Previous attempt was interrupted; re-queued automatically")
        )
        db.commit()
        if res.rowcount:
            log.warning("re-queued %s stuck post(s)", res.rowcount)
        return res.rowcount


def publish_post(post_id: int, session_factory=SessionLocal) -> bool:
    """Claim and publish one post. Returns False if someone else already claimed it."""
    with session_factory() as db:
        claimed = db.execute(
            update(ScheduledPost)
            .where(ScheduledPost.id == post_id, ScheduledPost.status == SCHEDULED)
            .values(status=PENDING, started_at=utcnow(), attempts=ScheduledPost.attempts + 1)
        ).rowcount
        db.commit()
        if not claimed:
            return False
        post = db.get(ScheduledPost, post_id)
        try:
            _upload(db, post)
        except YouTubeError as e:
            _handle_failure(db, post, e.message, e.retryable, e.reauth)
        except Exception as e:  # unknown problem: treat as temporary, attempts are capped
            log.exception("unexpected error publishing post %s", post_id)
            _handle_failure(db, post, f"Unexpected error: {e}", True, False)
        db.commit()
        return True


def _upload(db: Session, post: ScheduledPost) -> None:
    video = db.get(Video, post.video_id) if post.video_id else None
    if not video:
        raise YouTubeError("The video was deleted before it could be published", retryable=False)
    account = db.scalar(select(YouTubeAccount).where(YouTubeAccount.user_id == post.user_id))
    if not account:
        raise YouTubeError("No YouTube channel is connected. Connect one in Settings, then press Retry.")
    if account.status != "connected":
        raise YouTubeError("YouTube access expired. Reconnect your channel in Settings, then press Retry.")

    meta = effective_meta(post, video)
    storage = get_storage()
    with tempfile.TemporaryDirectory() as tmp:
        local = storage.local_path(video.storage_key)
        if local is not None:
            video_path = str(local)
        else:
            video_path = str(Path(tmp) / "video")
            storage.download_to_path(video.storage_key, Path(video_path))
        thumb_path = None
        if video.thumbnail_key:
            thumb_path = str(Path(tmp) / "thumb.jpg")
            storage.download_to_path(video.thumbnail_key, Path(thumb_path))

        result = get_youtube().upload_video(
            decrypt(account.refresh_token_enc), video_path,
            UploadMeta(title=meta["title"], description=meta["description"], tags=meta["tags"],
                       privacy=meta["privacy"], category_id=video.category_id,
                       made_for_kids=video.made_for_kids, thumbnail_path=thumb_path),
        )
    post.status = SUCCESS
    post.youtube_video_id = result.video_id
    post.youtube_url = result.url
    post.published_at = utcnow()
    post.last_error = None
    post.warning = result.warning
    log.info("post %s published as %s", post.id, result.video_id)


def _handle_failure(db: Session, post: ScheduledPost, message: str, retryable: bool, reauth: bool) -> None:
    s = get_settings()
    post.last_error = message[:1000]
    if reauth:
        acct = db.scalar(select(YouTubeAccount).where(YouTubeAccount.user_id == post.user_id))
        if acct:
            acct.status = "needs_reauth"
    if retryable and post.attempts < s.publish_max_attempts:
        delays = s.retry_delays
        minutes = delays[min(post.attempts - 1, len(delays) - 1)]
        post.status = SCHEDULED
        post.next_run_at = utcnow() + timedelta(minutes=minutes)
        log.warning("post %s attempt %s failed (%s); retry in %s min", post.id, post.attempts, message, minutes)
    else:
        post.status = FAILED
        log.error("post %s failed permanently: %s", post.id, message)
