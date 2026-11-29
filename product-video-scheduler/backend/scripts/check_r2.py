"""Live check of YOUR Cloudflare R2 credentials (the automated tests only use a fake S3).

    cd backend && STORAGE_BACKEND=r2 python -m scripts.check_r2
Writes a tiny object, reads it back, makes a presigned URL, fetches it over HTTPS, deletes it.
"""
import io
import sys
import urllib.request

from app.config import get_settings
from app.storage.r2 import R2Storage


def main() -> int:
    s = get_settings()
    s.storage_backend = "r2"
    try:
        s.validate_for_runtime()
    except RuntimeError as e:
        print("CONFIG ERROR:", e)
        return 2
    st, key = R2Storage(s), "healthcheck/hello.txt"
    try:
        st.save(key, io.BytesIO(b"r2 ok"), "text/plain")
        print("1/4 upload ok")
        assert st.exists(key)
        print("2/4 exists ok")
        with urllib.request.urlopen(st.presigned_url(key, 60), timeout=15) as r:
            assert r.read() == b"r2 ok"
        print("3/4 presigned download ok")
        st.delete(key)
        assert not st.exists(key)
        print("4/4 delete ok\nR2 is configured correctly.")
        return 0
    except Exception as e:
        print("FAILED:", type(e).__name__, e)
        return 1


if __name__ == "__main__":
    sys.exit(main())
