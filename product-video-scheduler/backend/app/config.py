"""Application settings, read from environment variables / a .env file."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEV_SECRET = "dev-secret-change-me"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_env: str = "development"  # development | production
    secret_key: str = DEV_SECRET
    encryption_key: str = ""  # Fernet key for YouTube tokens; derived from SECRET_KEY if empty
    database_url: str = "sqlite:///./data/app.db"
    frontend_url: str = "http://localhost:3000"
    api_public_url: str = ""  # e.g. https://api.example.com ; derived from the request if empty
    cors_origins: str = ""  # comma separated; defaults to FRONTEND_URL
    access_token_minutes: int = 60 * 24 * 7

    # Storage: "local" (dev) or "r2" (Cloudflare R2, S3-compatible)
    storage_backend: str = "local"
    local_storage_dir: str = "./data/storage"
    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = ""
    r2_endpoint_url: str = ""  # optional override; default https://<account>.r2.cloudflarestorage.com

    max_video_mb: int = 500
    max_image_mb: int = 10

    # YouTube: "mock" (no Google account needed, fake uploads) or "real"
    youtube_mode: str = "mock"
    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8000/api/youtube/callback"

    # Scheduler
    scheduler_enabled: bool = True
    scheduler_poll_seconds: int = 15
    publish_max_attempts: int = 3
    publish_retry_minutes: str = "5,15"  # delay after failed attempt 1, 2, ...
    stuck_after_minutes: int = 60  # 'pending' posts older than this are re-queued
    min_schedule_lead_seconds: int = 60

    @property
    def cors_origin_list(self) -> list[str]:
        raw = self.cors_origins or self.frontend_url
        return [o.strip().rstrip("/") for o in raw.split(",") if o.strip()]

    @property
    def retry_delays(self) -> list[int]:
        out = []
        for part in self.publish_retry_minutes.split(","):
            part = part.strip()
            if part.isdigit():
                out.append(int(part))
        return out or [5]

    def validate_for_runtime(self) -> None:
        if self.app_env == "production" and self.secret_key == DEV_SECRET:
            raise RuntimeError("SECRET_KEY must be set in production")
        if self.storage_backend == "r2":
            missing = [n for n in ("r2_account_id", "r2_access_key_id", "r2_secret_access_key", "r2_bucket")
                       if not getattr(self, n)]
            if missing:
                raise RuntimeError(f"R2 storage selected but missing: {', '.join(m.upper() for m in missing)}")
        if self.youtube_mode == "real" and not (self.google_client_id and self.google_client_secret):
            raise RuntimeError("YOUTUBE_MODE=real needs GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET")


@lru_cache
def get_settings() -> Settings:
    return Settings()
