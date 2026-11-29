from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import PENDING, SCHEDULED, Project, ProjectImage, ScheduledPost, User, Video
from ..schemas import VideoOut, VideoUpdate
from ..storage import get_storage
from ..utils import (VIDEO_TYPES, file_url, make_youtube_thumbnail, new_key, parse_tags, read_upload)

router = APIRouter(prefix="/videos", tags=["videos"])


def video_out(v: Video, db: Session, request: Request) -> VideoOut:
    proj = db.get(Project, v.project_id) if v.project_id else None
    active = db.scalar(select(ScheduledPost.status).where(
        ScheduledPost.video_id == v.id, ScheduledPost.status.in_([SCHEDULED, PENDING])).limit(1))
    return VideoOut(
        id=v.id, project_id=v.project_id, project_name=proj.name if proj else None, title=v.title,
        description=v.description, tags=v.tags or [], privacy=v.privacy, category_id=v.category_id,
        made_for_kids=v.made_for_kids, filename=v.filename, content_type=v.content_type, size=v.size,
        playback_url=file_url(request, v.storage_key, v.content_type),
        thumbnail_url=file_url(request, v.thumbnail_key, "image/jpeg"),
        active_post_status=active, created_at=v.created_at)


def get_owned_video(db: Session, user: User, video_id: int) -> Video:
    v = db.get(Video, video_id)
    if not v or v.user_id != user.id:
        raise HTTPException(404, "Video not found")
    return v


def _check_project(db, user, project_id):
    if project_id is not None:
        p = db.get(Project, project_id)
        if not p or p.user_id != user.id:
            raise HTTPException(422, "Project not found")
        return p


@router.get("", response_model=list[VideoOut])
def list_videos(request: Request, project_id: Optional[int] = None, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    q = select(Video).where(Video.user_id == user.id).order_by(Video.created_at.desc())
    if project_id is not None:
        q = q.where(Video.project_id == project_id)
    return [video_out(v, db, request) for v in db.scalars(q)]


@router.post("", response_model=VideoOut, status_code=201)
def upload_video(request: Request, file: UploadFile = File(...), title: str = Form(...),
                 description: str = Form(""), tags: str = Form(""), privacy: str = Form("public"),
                 category_id: str = Form("22"), made_for_kids: bool = Form(False),
                 project_id: Optional[int] = Form(None), db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    # reuse the schema validators for metadata
    from pydantic import ValidationError
    from ..schemas import VideoUpdate as V
    try:
        meta = V(title=title.strip(), description=description, tags=parse_tags(tags), privacy=privacy)
    except ValidationError as e:
        raise HTTPException(422, e.errors()[0]["msg"])
    _check_project(db, user, project_id)
    ext, size = read_upload(file, VIDEO_TYPES, get_settings().max_video_mb, "video")
    key = new_key(user.id, "videos", ext)
    get_storage().save(key, file.file, file.content_type)
    v = Video(user_id=user.id, project_id=project_id, title=meta.title, description=meta.description,
              tags=meta.tags, privacy=meta.privacy, category_id=category_id[:10], made_for_kids=made_for_kids,
              storage_key=key, filename=(file.filename or "video")[:255], content_type=file.content_type, size=size)
    db.add(v)
    db.commit()
    return video_out(v, db, request)


@router.get("/{video_id}", response_model=VideoOut)
def get_video(video_id: int, request: Request, db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    return video_out(get_owned_video(db, user, video_id), db, request)


@router.patch("/{video_id}", response_model=VideoOut)
def update_video(video_id: int, data: VideoUpdate, request: Request, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    v = get_owned_video(db, user, video_id)
    fields = data.model_dump(exclude_unset=True)
    clear = fields.pop("clear_project", False)
    pid = fields.pop("project_id", None)
    if clear:
        v.project_id = None
    elif pid is not None:
        _check_project(db, user, pid)
        v.project_id = pid
    for k, val in fields.items():
        if val is not None:
            setattr(v, k, val)
    db.commit()
    return video_out(v, db, request)


@router.delete("/{video_id}", status_code=204)
def delete_video(video_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    v = get_owned_video(db, user, video_id)
    if db.scalar(select(ScheduledPost.id).where(ScheduledPost.video_id == v.id,
                                                ScheduledPost.status.in_([SCHEDULED, PENDING])).limit(1)):
        raise HTTPException(409, "This video has an active scheduled post. Delete or reschedule that post first.")
    storage = get_storage()
    storage.delete(v.storage_key)
    if v.thumbnail_key:
        storage.delete(v.thumbnail_key)
    # keep publishing history: posts remain, with their title snapshot
    db.execute(update(ScheduledPost).where(ScheduledPost.video_id == v.id).values(video_id=None))
    db.delete(v)
    db.commit()


def _set_thumbnail(db, v: Video, jpeg: bytes, user_id: int):
    import io
    storage = get_storage()
    old = v.thumbnail_key
    key = new_key(user_id, "thumbs", ".jpg")
    storage.save(key, io.BytesIO(jpeg), "image/jpeg")
    v.thumbnail_key = key
    db.commit()
    if old:
        storage.delete(old)


@router.post("/{video_id}/thumbnail", response_model=VideoOut)
def upload_thumbnail(video_id: int, request: Request, file: UploadFile = File(...),
                     db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    from ..utils import IMAGE_TYPES
    v = get_owned_video(db, user, video_id)
    read_upload(file, IMAGE_TYPES, get_settings().max_image_mb, "image")
    _set_thumbnail(db, v, make_youtube_thumbnail(file.file.read()), user.id)
    return video_out(v, db, request)


@router.post("/{video_id}/thumbnail/from-image/{image_id}", response_model=VideoOut)
def thumbnail_from_image(video_id: int, image_id: int, request: Request, db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    import tempfile
    from pathlib import Path
    v = get_owned_video(db, user, video_id)
    img = db.get(ProjectImage, image_id)
    if not img or img.user_id != user.id:
        raise HTTPException(404, "Image not found")
    storage = get_storage()
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp) / "img"
        storage.download_to_path(img.key, dest)
        data = dest.read_bytes()
    _set_thumbnail(db, v, make_youtube_thumbnail(data), user.id)
    return video_out(v, db, request)


@router.delete("/{video_id}/thumbnail", response_model=VideoOut)
def remove_thumbnail(video_id: int, request: Request, db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    v = get_owned_video(db, user, video_id)
    if v.thumbnail_key:
        get_storage().delete(v.thumbnail_key)
        v.thumbnail_key = None
        db.commit()
    return video_out(v, db, request)
