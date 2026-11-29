# Architecture

```
Browser (Next.js 14, App Router, Tailwind)
   |  JSON + multipart over HTTPS, Bearer JWT          Google consent screen
   v                                                          ^   |
FastAPI  ----------------------------------------------------+---+  /api/youtube/callback
   |-- routers: auth, projects, videos, posts, youtube, dashboard, media
   |-- SQLAlchemy -> SQLite (dev) / PostgreSQL
   |-- Storage: LocalStorage | R2Storage (boto3, S3 API)
   |-- Scheduler thread (APScheduler, every 15 s) -> publisher.process_due_posts()
                                                       |-> download from storage
                                                       |-> YouTube Data API videos.insert (resumable)
                                                       |-> thumbnails.set
```

## Post lifecycle
```
create --> scheduled --(time reached, atomic claim)--> pending --> success  (youtube_url saved)
              ^                                           |
              |---(retryable error, attempts < 3, back-off 5 then 15 min)
                                                          +--> failed  (permanent error / attempts exhausted)
failed --(Retry or Reschedule)--> scheduled
```
- The dashboard's "pending" = being uploaded right now; a retry waiting for its back-off shows as "Retrying" under Scheduled.
- **Atomic claim**: `UPDATE ... SET status='pending' WHERE id=? AND status='scheduled'`. Only one worker (or the "Publish now" button) can win, so a post is never uploaded twice by the scheduler.
- **Durable**: the scheduler polls the database; nothing lives only in memory, so restarts lose nothing, and overdue posts are published on start-up.
- **Stuck posts**: `pending` for more than `STUCK_AFTER_MINUTES` (60) are re-queued (process died mid-upload).
- **Error classes** (`YouTubeError`): temporary (network, 5xx) -> retry; permanent (bad metadata, quota, upload limit) -> failed with the reason; revoked/expired authorisation -> failed and the channel is flagged "needs reconnect".

## Security
- Passwords: scrypt with per-user salt. API auth: signed JWT (7 days) in the `Authorization` header.
- YouTube refresh tokens are encrypted at rest (Fernet; key from `ENCRYPTION_KEY` or derived from `SECRET_KEY`).
- OAuth `state` is a signed 10-minute JWT bound to the user (CSRF protection); JWT *purpose* claims stop one kind of token (login / OAuth state / media link) being used as another.
- Every query is scoped to the logged-in user; other users get 404.
- Upload validation: MIME type allow-list, size limits, 20 images per project, local-storage path-traversal guard.
- The browser keeps the JWT in `localStorage` (simple; exposed if the site has an XSS bug). A production hardening step is an httpOnly cookie.

## Deploying
- Run **one** API process with the scheduler (`uvicorn app.main:app`), or several processes with `SCHEDULER_ENABLED=true` on only one. (Claims are atomic, so extra schedulers are safe but wasteful.)
- Use PostgreSQL for more than one instance (`pip install "psycopg[binary]"`, `DATABASE_URL=postgresql+psycopg://...`). Tables are created with `create_all`; there is no migration tool (Alembic) yet.
- Set `APP_ENV=production`, a long `SECRET_KEY`, `FRONTEND_URL`, `API_PUBLIC_URL`, and an HTTPS `GOOGLE_REDIRECT_URI`; build the frontend with `NEXT_PUBLIC_API_URL` pointing at the API.
