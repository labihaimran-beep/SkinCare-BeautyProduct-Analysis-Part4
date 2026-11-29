import io
import os
import uuid

from fastapi import HTTPException, Request, UploadFile
from PIL import Image, ImageFilter, ImageOps

from .config import get_settings
from .security import create_token
from .storage import get_storage

VIDEO_TYPES = {
    "video/mp4": ".mp4", "video/quicktime": ".mov", "video/webm": ".webm",
    "video/x-matroska": ".mkv", "video/x-msvideo": ".avi",
}
IMAGE_TYPES = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}


def new_key(user_id: int, kind: str, ext: str) -> str:
    return f"u{user_id}/{kind}/{uuid.uuid4().hex}{ext}"


def normalize_tags(tags) -> list[str]:
    seen, out = set(), []
    for t in tags or []:
        t = str(t).strip().lstrip("#")
        if t and t.lower() not in seen:
            seen.add(t.lower())
            out.append(t)
    return out


def parse_tags(raw: str | None) -> list[str]:
    return normalize_tags((raw or "").split(","))


def read_upload(file: UploadFile, allowed: dict[str, str], max_mb: int, label: str):
    """Validate type + size of an upload. Returns (ext, size). Leaves the file rewound."""
    ctype = (file.content_type or "").lower()
    ext = os.path.splitext(file.filename or "")[1].lower()
    if ctype not in allowed:
        raise HTTPException(415, f"Unsupported {label} type '{ctype or 'unknown'}'. Allowed: {', '.join(sorted(allowed))}")
    f = file.file
    f.seek(0, os.SEEK_END)
    size = f.tell()
    f.seek(0)
    if size == 0:
        raise HTTPException(422, f"The {label} file is empty")
    if size > max_mb * 1024 * 1024:
        raise HTTPException(413, f"The {label} is larger than the {max_mb} MB limit")
    return (ext if ext in allowed.values() else allowed[ctype]), size


def file_url(request: Request, key: str | None, content_type: str = "application/octet-stream") -> str | None:
    """A time-limited URL the browser can load directly (R2 presigned, or a signed API link for local storage)."""
    if not key:
        return None
    storage = get_storage()
    url = storage.presigned_url(key, 3600)
    if url:
        return url
    s = get_settings()
    base = (s.api_public_url or str(request.base_url)).rstrip("/")
    token = create_token(key, 60, purpose="media", ct=content_type)
    return f"{base}/api/media/{token}"


def make_youtube_thumbnail(data: bytes) -> bytes:
    """Fit any product photo onto a 1280x720 JPEG (<2 MB) with a blurred backdrop, as YouTube expects."""
    try:
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("RGB")
    except Exception:
        raise HTTPException(422, "Could not read the image")
    W, H = 1280, 720
    bg = img.resize((W, H)).filter(ImageFilter.GaussianBlur(28))
    fg = img.copy()
    fg.thumbnail((W, H))
    bg.paste(fg, ((W - fg.width) // 2, (H - fg.height) // 2))
    for q in (92, 85, 75, 65, 50):
        buf = io.BytesIO()
        bg.save(buf, "JPEG", quality=q, optimize=True)
        if buf.tell() <= 2 * 1024 * 1024:
            break
    return buf.getvalue()
