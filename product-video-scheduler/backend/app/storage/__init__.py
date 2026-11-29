"""Object storage abstraction: local disk for development, Cloudflare R2 (S3 API) for production."""
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO, Protocol

from ..config import get_settings


class Storage(Protocol):
    name: str

    def save(self, key: str, fileobj: BinaryIO, content_type: str) -> None: ...
    def delete(self, key: str) -> None: ...
    def exists(self, key: str) -> bool: ...
    def download_to_path(self, key: str, dest: Path) -> None: ...
    def local_path(self, key: str) -> Path | None: ...
    def presigned_url(self, key: str, expires: int = 3600) -> str | None: ...


@lru_cache
def get_storage() -> Storage:
    s = get_settings()
    if s.storage_backend == "r2":
        from .r2 import R2Storage
        return R2Storage(s)
    from .local import LocalStorage
    return LocalStorage(s.local_storage_dir)
