import jwt
from fastapi import APIRouter, Depends, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import SCHEDULED, ScheduledPost, User, YouTubeAccount
from ..schemas import ChannelOut, YouTubeStatusOut
from ..security import create_token, decode_token, decrypt, encrypt
from ..services.youtube import YouTubeError, get_youtube

router = APIRouter(prefix="/youtube", tags=["youtube"])


def status_for(db: Session, user: User) -> YouTubeStatusOut:
    acct = db.scalar(select(YouTubeAccount).where(YouTubeAccount.user_id == user.id))
    ch = ChannelOut(channel_id=acct.channel_id, title=acct.channel_title, thumbnail=acct.channel_thumbnail,
                    status=acct.status, connected_at=acct.connected_at) if acct else None
    return YouTubeStatusOut(mode=get_youtube().mode, connected=bool(acct and acct.status == "connected"), channel=ch)


@router.get("/status", response_model=YouTubeStatusOut)
def status(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return status_for(db, user)


@router.get("/connect")
def connect(request: Request, user: User = Depends(get_current_user)):
    """Returns the Google consent-screen URL. The frontend sends the browser there."""
    state = create_token(str(user.id), 10, purpose="yt_oauth")  # signed, 10 min: ties the callback to this user (CSRF)
    s = get_settings()
    base = (s.api_public_url or str(request.base_url)).rstrip("/")
    return {"auth_url": get_youtube().build_auth_url(state, base)}


@router.get("/callback", include_in_schema=False)
def callback(code: str = "", state: str = "", error: str = "", db: Session = Depends(get_db)):
    """Google redirects the browser here. Always ends with a redirect back to the frontend."""
    front = get_settings().frontend_url.rstrip("/")

    def back(ok: bool, msg: str = ""):
        from urllib.parse import quote
        return RedirectResponse(f"{front}/settings?youtube={'connected' if ok else 'error'}&message={quote(msg)}")

    if error:
        return back(False, "Authorization was cancelled or denied" if error == "access_denied" else error)
    try:
        user_id = int(decode_token(state, "yt_oauth")["sub"])
    except (jwt.PyJWTError, ValueError, KeyError):
        return back(False, "Invalid or expired authorization request. Please try again.")
    if not code or not db.get(User, user_id):
        return back(False, "Missing authorization code")
    try:
        info = get_youtube().exchange_code(code)
    except YouTubeError as e:
        return back(False, e.message)
    acct = db.scalar(select(YouTubeAccount).where(YouTubeAccount.user_id == user_id))
    if not acct:
        acct = YouTubeAccount(user_id=user_id)
        db.add(acct)
    acct.channel_id, acct.channel_title, acct.channel_thumbnail = info.channel_id, info.title, info.thumbnail
    acct.refresh_token_enc, acct.scopes, acct.status = encrypt(info.refresh_token), info.scopes, "connected"
    db.commit()
    return back(True)


@router.delete("/disconnect", status_code=200)
def disconnect(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    acct = db.scalar(select(YouTubeAccount).where(YouTubeAccount.user_id == user.id))
    affected = db.scalar(select(func.count(ScheduledPost.id)).where(
        ScheduledPost.user_id == user.id, ScheduledPost.status == SCHEDULED)) or 0
    if acct:
        try:
            get_youtube().revoke(decrypt(acct.refresh_token_enc))
        except Exception:
            pass
        db.delete(acct)
        db.commit()
    return {"disconnected": True, "scheduled_posts_affected": affected}
