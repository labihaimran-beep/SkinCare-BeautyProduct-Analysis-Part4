from datetime import timedelta
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db, utcnow
from ..deps import get_current_user
from ..models import FAILED, PENDING, POST_STATUSES, SCHEDULED, ScheduledPost, User, Video, YouTubeAccount
from ..schemas import PostCreate, PostOut, PostUpdate
from ..services.publisher import effective_meta, publish_post
from ..utils import file_url

router = APIRouter(prefix="/posts", tags=["schedule"])


def post_out(p: ScheduledPost, request: Request) -> PostOut:
    v = p.video
    if v:
        m = effective_meta(p, v)
    else:  # video deleted: fall back to the snapshot
        m = {"title": p.title or p.video_title, "description": p.description or "",
             "tags": p.tags or [], "privacy": p.privacy or "public"}
    return PostOut(
        id=p.id, video_id=p.video_id, video_title=p.video_title, title=m["title"], description=m["description"],
        tags=m["tags"], privacy=m["privacy"], status=p.status, scheduled_at=p.scheduled_at,
        next_run_at=p.next_run_at, attempts=p.attempts, max_attempts=get_settings().publish_max_attempts,
        last_error=p.last_error, warning=p.warning, youtube_video_id=p.youtube_video_id,
        youtube_url=p.youtube_url, published_at=p.published_at,
        thumbnail_url=file_url(request, v.thumbnail_key, "image/jpeg") if v else None, created_at=p.created_at)


def _owned(db: Session, user: User, post_id: int) -> ScheduledPost:
    p = db.get(ScheduledPost, post_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Scheduled post not found")
    return p


def _require_future(dt):
    lead = get_settings().min_schedule_lead_seconds
    if dt < utcnow() + timedelta(seconds=lead):
        raise HTTPException(422, f"Choose a time at least {max(lead // 60, 1)} minute(s) in the future")


@router.get("", response_model=list[PostOut])
def list_posts(request: Request, status: Optional[str] = None, db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    q = select(ScheduledPost).where(ScheduledPost.user_id == user.id)
    if status:
        if status not in POST_STATUSES:
            raise HTTPException(422, f"status must be one of {', '.join(POST_STATUSES)}")
        q = q.where(ScheduledPost.status == status)
    rows = db.scalars(q.order_by(ScheduledPost.scheduled_at.desc()))
    return [post_out(p, request) for p in rows]


@router.post("", response_model=PostOut, status_code=201)
def create_post(data: PostCreate, request: Request, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    v = db.get(Video, data.video_id)
    if not v or v.user_id != user.id:
        raise HTTPException(404, "Video not found")
    if not db.scalar(select(YouTubeAccount.id).where(YouTubeAccount.user_id == user.id)):
        raise HTTPException(400, "Connect your YouTube channel (Settings) before scheduling")
    _require_future(data.scheduled_at)
    if db.scalar(select(ScheduledPost.id).where(ScheduledPost.video_id == v.id,
                                                ScheduledPost.status.in_([SCHEDULED, PENDING])).limit(1)):
        raise HTTPException(409, "This video already has an active scheduled post. Edit that one instead.")
    p = ScheduledPost(user_id=user.id, video_id=v.id, video_title=v.title, title=data.title,
                      description=data.description, tags=data.tags, privacy=data.privacy,
                      scheduled_at=data.scheduled_at, next_run_at=data.scheduled_at)
    db.add(p)
    db.commit()
    return post_out(p, request)


@router.get("/{post_id}", response_model=PostOut)
def get_post(post_id: int, request: Request, db: Session = Depends(get_db),
             user: User = Depends(get_current_user)):
    return post_out(_owned(db, user, post_id), request)


@router.patch("/{post_id}", response_model=PostOut)
def update_post(post_id: int, data: PostUpdate, request: Request, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    p = _owned(db, user, post_id)
    if p.status not in (SCHEDULED, FAILED):
        raise HTTPException(409, f"A post that is '{p.status}' cannot be edited")
    fields = data.model_dump(exclude_unset=True)
    when = fields.pop("scheduled_at", None)
    for k, val in fields.items():
        setattr(p, k, val)
    if when is not None:
        _require_future(when)
        p.scheduled_at = p.next_run_at = when
        p.status, p.attempts, p.last_error = SCHEDULED, 0, None  # editing a failed post re-schedules it
    elif p.status == FAILED and fields:
        pass  # metadata edit only; still failed until rescheduled / retried
    db.commit()
    return post_out(p, request)


@router.delete("/{post_id}", status_code=204)
def delete_post(post_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = _owned(db, user, post_id)
    if p.status == PENDING:
        raise HTTPException(409, "The upload is in progress right now and cannot be deleted")
    db.delete(p)  # removes the record only; an already published YouTube video is not touched
    db.commit()


@router.post("/{post_id}/publish-now", response_model=PostOut)
def publish_now(post_id: int, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    p = _owned(db, user, post_id)
    if p.status not in (SCHEDULED, FAILED):
        raise HTTPException(409, f"A post that is '{p.status}' cannot be published now")
    p.status, p.next_run_at = SCHEDULED, utcnow()
    if p.attempts >= get_settings().publish_max_attempts:
        p.attempts = 0
    db.commit()
    tasks.add_task(publish_post, p.id)  # claim is atomic, so the scheduler cannot double-publish
    return post_out(p, request)


@router.post("/{post_id}/retry", response_model=PostOut)
def retry(post_id: int, request: Request, tasks: BackgroundTasks, db: Session = Depends(get_db),
          user: User = Depends(get_current_user)):
    p = _owned(db, user, post_id)
    if p.status != FAILED:
        raise HTTPException(409, "Only failed posts can be retried")
    p.status, p.attempts, p.next_run_at, p.last_error = SCHEDULED, 0, utcnow(), None
    db.commit()
    tasks.add_task(publish_post, p.id)
    return post_out(p, request)
