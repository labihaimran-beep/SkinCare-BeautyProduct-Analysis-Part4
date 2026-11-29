import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .database import init_db
from .routers import auth, dashboard, media, posts, projects, videos, youtube
from .services.scheduler import start_scheduler
from .services.youtube import get_youtube

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI):
    s = get_settings()
    s.validate_for_runtime()
    init_db()
    sched = start_scheduler() if s.scheduler_enabled else None
    yield
    if sched:
        sched.shutdown(wait=False)


app = FastAPI(title="Product Video Scheduler API", version="1.0.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=get_settings().cors_origin_list,
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

for r in (auth, projects, videos, media, posts, youtube, dashboard):
    app.include_router(r.router, prefix="/api")


@app.get("/api/health", tags=["meta"])
def health():
    s = get_settings()
    return {"status": "ok", "storage": s.storage_backend, "youtube_mode": get_youtube().mode,
            "scheduler": s.scheduler_enabled}
