import jwt
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from ..security import decode_token
from ..storage import get_storage

router = APIRouter(tags=["media"])


@router.get("/media/{token}")
def media(token: str):
    """Serves local-storage files through a short-lived signed link (supports HTTP Range for video seeking).
    Not used with R2, which hands out its own presigned URLs."""
    try:
        data = decode_token(token, "media")
    except jwt.PyJWTError:
        raise HTTPException(403, "Link expired or invalid")
    path = get_storage().local_path(data["sub"])
    if path is None or not path.exists():
        raise HTTPException(404, "File not found")
    return FileResponse(path, media_type=data.get("ct") or "application/octet-stream")
