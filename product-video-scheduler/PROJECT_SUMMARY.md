# Product Video Scheduler: project summary

**Question:** how can a small seller publish product videos to YouTube on a schedule without uploading each one by hand?

**What was built:** a full-stack web platform. FastAPI backend (auth, projects + multi-angle images, video library with
preview and thumbnails, scheduling API, dashboard API, Google OAuth, encrypted token storage, YouTube publisher with retry
logic, DB-polling background scheduler, Cloudflare R2 + local storage backends) and a Next.js frontend (login/register,
dashboard, projects, videos with upload progress and preview, schedule manager with edit/publish-now/retry/delete, YouTube
connection page). A mock YouTube mode makes the whole flow demonstrable without Google credentials.

**Key engineering choices**
- Posts move `scheduled -> pending -> success | failed`; the claim is one atomic UPDATE, so a post is never published twice.
- Schedules live in the database and the scheduler polls it, so restarts and crashes lose nothing; stuck uploads are re-queued.
- Errors are classified as temporary (retry with 5 then 15 minute back-off, 3 attempts), permanent (fail with a readable reason),
  or authorisation-lost (channel flagged "reconnect").
- Times are stored in UTC; the browser sends timezone-aware times and shows local time.

**Measured / verified:** 36 backend tests pass; an end-to-end run with the real server and scheduler published a scheduled
post on time; frontend type-checks and builds; all pages are served.
**Not verified:** live Google OAuth/YouTube uploads, live Cloudflare R2, and the UI in a real browser (see README).

**Main caveats:** YouTube quota and policy rules change (checked November 2026 in `docs/SETUP_GOOGLE_OAUTH.md`); the
paid-promotion declaration field is not sent; Google "Testing" mode tokens expire after about a week; one channel per user.
