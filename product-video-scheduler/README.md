# Product Video Scheduler: automated YouTube publishing platform (Big Data course, Project 4)

Users register, store product details and photos, upload finished promotional videos (made with any external tool),
connect their YouTube channel through Google OAuth, pick a date and time, and the server publishes the video **by itself**
at that moment. A dashboard tracks scheduled, pending, successful and failed uploads with the YouTube link.

**Stack:** FastAPI + SQLAlchemy + APScheduler (backend), Next.js 14 + TypeScript + Tailwind (frontend),
Cloudflare R2 (storage), YouTube Data API v3 + Google OAuth 2.0.
Video *generation* is out of scope, as the project brief says.

> **Scope note:** the code can run in **demo mode** (fake YouTube, local disk) with no accounts at all. Real YouTube and real
> R2 are implemented but were **not run against the live services** while building (no credentials/network in the dev
> sandbox); see "What was and was not verified".

## Requirements covered
| Brief | Where |
|---|---|
| 1. Website: register/login, projects, multi-angle image upload, product details | `frontend/src/app/(auth)`, `projects/`, `backend/app/routers/auth.py, projects.py` |
| 2. YouTube OAuth 2.0, secure token handling | `routers/youtube.py`, `services/youtube.py` (`RealYouTube`), tokens encrypted (Fernet) |
| 3. Upload external videos, store on Cloudflare R2, preview/manage | `routers/videos.py`, `storage/r2.py`, Videos page |
| 4. Pick date/time; background scheduler, no manual step | `services/scheduler.py`, `services/publisher.py`, Schedule modal |
| 5. Auto-publish with title, description, tags, thumbnail, visibility; return link + status | `RealYouTube.upload_video`, `thumbnail` endpoints, post `youtube_url` |
| 6. Dashboard: manage, preview, schedule, edit/delete, track statuses, view published links | Dashboard + Schedule pages, `routers/dashboard.py, posts.py` |

## Quick start (demo mode, about 5 minutes)
Needs Python 3.11+ and Node 18+.

```bash
# terminal 1: API
cd backend
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                      # defaults = demo mode, local storage
uvicorn app.main:app --reload --port 8000                 # API docs: http://localhost:8000/docs

# terminal 2: website
cd frontend
npm install
cp .env.local.example .env.local
npm run dev                                               # http://localhost:3000
```
Demo walk-through: sign up -> **Projects** (create one, add photos from several angles) -> **YouTube -> Connect** (creates a
fake "Demo Channel") -> **Videos -> Upload** any small MP4 -> **Schedule** it 2 minutes ahead -> watch **Schedule**/**Dashboard**
flip to *Published* with a link. To see retries, give a video a title containing `[fail-retry]` (temporary error, retried
with back-off) or `[fail-permanent]` (fails immediately with a reason, then press **Retry**). These markers work in mock mode only.

## Going real
- Cloudflare R2: `docs/SETUP_R2.md` (then `python -m scripts.check_r2` verifies your keys).
- Google OAuth / YouTube: `docs/SETUP_GOOGLE_OAUTH.md` (includes current quota and policy notes).
- Design, post lifecycle, security, deployment: `docs/ARCHITECTURE.md`.

## API (all under `/api`, Bearer token except where noted; full interactive docs at `/docs`)
| Area | Endpoints |
|---|---|
| Auth | `POST /auth/register`, `POST /auth/login`, `GET /auth/me` |
| Projects | `GET/POST /projects`, `GET/PATCH/DELETE /projects/{id}`, `POST /projects/{id}/images` (multi-file), `PATCH/DELETE /projects/{id}/images/{iid}` |
| Videos | `GET/POST /videos`, `GET/PATCH/DELETE /videos/{id}`, `POST/DELETE /videos/{id}/thumbnail`, `POST /videos/{id}/thumbnail/from-image/{iid}` |
| Schedule | `GET/POST /posts` (`?status=`), `GET/PATCH/DELETE /posts/{id}`, `POST /posts/{id}/publish-now`, `POST /posts/{id}/retry` |
| YouTube | `GET /youtube/status`, `GET /youtube/connect`, `GET /youtube/callback` (browser redirect from Google), `DELETE /youtube/disconnect` |
| Other | `GET /dashboard`, `GET /media/{signed-token}` (local storage only), `GET /health` |

## Tests
```bash
cd backend && pip install -r requirements-dev.txt && python -m pytest -q       # 36 tests
cd frontend && npm run typecheck && npm run build
```
Backend tests cover: auth and token purposes, per-user data isolation, upload validation and size limits, HTTP Range
playback, thumbnail conversion, timezone handling, scheduling rules, the OAuth flow (mock), token encryption, atomic claim
(no double publish), retry/back-off/max attempts, permanent failure, reconnect-required, stuck-post recovery, history kept
after video deletion, dashboard counts, R2 client (against a fake S3 via moto), path-traversal guard.

## What was and was not verified
- Verified: 36 backend tests pass; the real server plus real scheduler thread published a post on time in an end-to-end
  run (mock YouTube, local storage); the frontend type-checks, builds, and every page is served; browser-style CORS preflight is accepted.
- **Not verified:** real Google OAuth + real `videos.insert`/`thumbnails.set` calls; real Cloudflare R2 (use `scripts.check_r2`);
  the UI in an actual browser (no UI automation tests; click through the demo walk-through once).

## Known limitations
- One YouTube channel per user; no Shorts-specific handling, playlists, or paid-promotion declaration field (see Google setup doc).
- Uploads go browser -> API -> R2 (simple and validated, but big files pass through the API server).
- If the server dies after YouTube accepted a video but before the database was updated, the post is re-queued after 60 minutes
  and could upload a duplicate.
- Scheduler granularity is its poll interval (15 s). A post due while the server is down is published when it starts.
- No email verification, password reset, or rate limiting; no database migrations (tables via `create_all`); JWT kept in `localStorage`.
