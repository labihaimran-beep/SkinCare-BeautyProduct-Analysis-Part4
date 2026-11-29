# Cloudflare R2 storage

Local development uses `STORAGE_BACKEND=local` (files in `backend/data/storage`). For R2:

1. Cloudflare dashboard -> **R2 Object Storage** -> create a bucket (e.g. `product-videos`).
2. **Manage R2 API tokens** -> create a token with **Object Read & Write**, scoped to that bucket. Copy the **Access Key ID** and **Secret Access Key** (shown once). Your **Account ID** is on the R2 overview page.
3. `backend/.env`:
   ```
   STORAGE_BACKEND=r2
   R2_ACCOUNT_ID=...
   R2_ACCESS_KEY_ID=...
   R2_SECRET_ACCESS_KEY=...
   R2_BUCKET=product-videos
   ```
4. **Verify your credentials live** (the automated tests only use a fake S3):
   ```
   cd backend && python -m scripts.check_r2
   ```
   It uploads, reads, presigns, downloads and deletes a tiny test object.

## How R2 is used
- Browser -> API -> R2: uploads go through the API (so size/type checks and ownership are enforced), no R2 CORS setup needed.
- Preview: the API returns a **presigned GET URL** (1 hour) that the `<video>`/`<img>` tag loads straight from R2 (supports seeking).
- Publishing: the scheduler downloads the object to a temp file, uploads it to YouTube in resumable 8 MB chunks, then deletes the temp file.
- The bucket stays **private**; nothing is publicly listable.
- Check Cloudflare's current free-tier limits for storage and operations before uploading large libraries.
