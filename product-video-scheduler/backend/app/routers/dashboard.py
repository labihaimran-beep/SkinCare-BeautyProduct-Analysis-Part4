from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..database import get_db, utcnow
from ..deps import get_current_user
from ..models import FAILED, POST_STATUSES, SCHEDULED, SUCCESS, Project, ProjectImage, ScheduledPost, User, Video
from ..schemas import DashboardOut
from .posts import post_out
from .youtube import status_for

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("", response_model=DashboardOut)
def summary(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    counts = {s: 0 for s in POST_STATUSES}
    for st, n in db.execute(select(ScheduledPost.status, func.count()).where(
            ScheduledPost.user_id == user.id).group_by(ScheduledPost.status)):
        counts[st] = n

    def count(model):
        return db.scalar(select(func.count(model.id)).where(model.user_id == user.id)) or 0

    def posts(*where, order):
        return [post_out(p, request) for p in db.scalars(
            select(ScheduledPost).where(ScheduledPost.user_id == user.id, *where).order_by(order).limit(5))]

    return DashboardOut(
        counts=counts,
        totals={"projects": count(Project), "videos": count(Video), "images": count(ProjectImage)},
        youtube=status_for(db, user),
        upcoming=posts(ScheduledPost.status == SCHEDULED, order=ScheduledPost.scheduled_at.asc()),
        recent_published=posts(ScheduledPost.status == SUCCESS, order=ScheduledPost.published_at.desc()),
        recent_failed=posts(ScheduledPost.status == FAILED, order=ScheduledPost.updated_at.desc()),
    )
