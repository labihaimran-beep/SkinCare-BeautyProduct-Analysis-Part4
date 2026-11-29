from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from ..config import get_settings
from ..database import get_db
from ..deps import get_current_user
from ..models import Project, ProjectImage, User, Video
from ..schemas import ImageOut, ImageUpdate, ProjectIn, ProjectOut, ProjectUpdate
from ..storage import get_storage
from ..utils import IMAGE_TYPES, file_url, new_key, read_upload

router = APIRouter(prefix="/projects", tags=["projects"])
MAX_IMAGES = 20


def image_out(img: ProjectImage, request: Request) -> ImageOut:
    return ImageOut(id=img.id, filename=img.filename, angle=img.angle, size=img.size,
                    url=file_url(request, img.key, img.content_type))


def project_out(p: Project, db: Session, request: Request) -> ProjectOut:
    count = db.scalar(select(func.count(Video.id)).where(Video.project_id == p.id)) or 0
    return ProjectOut(id=p.id, name=p.name, brand=p.brand, category=p.category, product_url=p.product_url,
                      title=p.title, description=p.description, tags=p.tags or [],
                      images=[image_out(i, request) for i in p.images], video_count=count,
                      created_at=p.created_at, updated_at=p.updated_at)


def get_owned(db: Session, user: User, project_id: int) -> Project:
    p = db.get(Project, project_id)
    if not p or p.user_id != user.id:
        raise HTTPException(404, "Project not found")
    return p


@router.get("", response_model=list[ProjectOut])
def list_projects(request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    rows = db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc()))
    return [project_out(p, db, request) for p in rows]


@router.post("", response_model=ProjectOut, status_code=201)
def create_project(data: ProjectIn, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    p = Project(user_id=user.id, **data.model_dump())
    db.add(p)
    db.commit()
    return project_out(p, db, request)


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, request: Request, db: Session = Depends(get_db),
                user: User = Depends(get_current_user)):
    return project_out(get_owned(db, user, project_id), db, request)


@router.patch("/{project_id}", response_model=ProjectOut)
def update_project(project_id: int, data: ProjectUpdate, request: Request, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    p = get_owned(db, user, project_id)
    for k, v in data.model_dump(exclude_unset=True).items():
        if v is not None:
            setattr(p, k, v)
    db.commit()
    return project_out(p, db, request)


@router.delete("/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    p = get_owned(db, user, project_id)
    storage = get_storage()
    for img in p.images:
        storage.delete(img.key)
    # videos are kept (they just become unassigned) so scheduled posts are not affected
    db.execute(update(Video).where(Video.project_id == p.id).values(project_id=None))
    db.delete(p)
    db.commit()


@router.post("/{project_id}/images", response_model=List[ImageOut], status_code=201)
def upload_images(project_id: int, request: Request, files: List[UploadFile] = File(...),
                  angle: str = Form("other"), db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    p = get_owned(db, user, project_id)
    if len(p.images) + len(files) > MAX_IMAGES:
        raise HTTPException(422, f"A project can hold at most {MAX_IMAGES} images")
    s, storage = get_settings(), get_storage()
    checked = [(f, *read_upload(f, IMAGE_TYPES, s.max_image_mb, "image")) for f in files]  # validate all first
    angle = (angle.strip() or "other")[:60]
    pos = max((i.position for i in p.images), default=-1) + 1
    created = []
    for f, ext, size in checked:
        key = new_key(user.id, "images", ext)
        storage.save(key, f.file, f.content_type)
        img = ProjectImage(project_id=p.id, user_id=user.id, key=key, filename=(f.filename or "image")[:255],
                           content_type=f.content_type, size=size, angle=angle, position=pos)
        pos += 1
        db.add(img)
        created.append(img)
    db.commit()
    return [image_out(i, request) for i in created]


def _own_image(db, user, project_id, image_id) -> ProjectImage:
    img = db.get(ProjectImage, image_id)
    if not img or img.project_id != project_id or img.user_id != user.id:
        raise HTTPException(404, "Image not found")
    return img


@router.patch("/{project_id}/images/{image_id}", response_model=ImageOut)
def update_image(project_id: int, image_id: int, data: ImageUpdate, request: Request,
                 db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    img = _own_image(db, user, project_id, image_id)
    img.angle = data.angle.strip()
    db.commit()
    return image_out(img, request)


@router.delete("/{project_id}/images/{image_id}", status_code=204)
def delete_image(project_id: int, image_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    img = _own_image(db, user, project_id, image_id)
    get_storage().delete(img.key)
    db.delete(img)
    db.commit()
