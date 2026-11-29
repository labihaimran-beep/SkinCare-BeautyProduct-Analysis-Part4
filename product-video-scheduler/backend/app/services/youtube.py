"""YouTube integration.

Two interchangeable implementations behind one interface:
  * RealYouTube  - Google OAuth 2.0 (web server flow) + YouTube Data API v3 (videos.insert, thumbnails.set)
  * MockYouTube  - no network, fake channel and fake uploads; for development, demos and tests
Selected with YOUTUBE_MODE=real|mock.
"""
import logging
import os
import uuid
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Optional
from urllib.parse import urlencode

from ..config import get_settings

log = logging.getLogger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",    # videos.insert, thumbnails.set
    "https://www.googleapis.com/auth/youtube.readonly",  # channels.list (show which channel is connected)
]
TOKEN_URI = "https://oauth2.googleapis.com/token"


class YouTubeError(Exception):
    def __init__(self, message: str, retryable: bool = False, reauth: bool = False):
        super().__init__(message)
        self.message, self.retryable, self.reauth = message, retryable, reauth


@dataclass
class ChannelInfo:
    channel_id: str
    title: str
    thumbnail: str
    refresh_token: str
    scopes: str = ""


@dataclass
class UploadMeta:
    title: str
    description: str
    tags: list[str]
    privacy: str
    category_id: str = "22"
    made_for_kids: bool = False
    thumbnail_path: Optional[str] = None


@dataclass
class UploadResult:
    video_id: str
    warning: Optional[str] = None
    url: str = field(init=False)

    def __post_init__(self):
        self.url = f"https://www.youtube.com/watch?v={self.video_id}"


# --------------------------------------------------------------------------- real
class RealYouTube:
    mode = "real"

    def _flow(self):
        from google_auth_oauthlib.flow import Flow
        s = get_settings()
        cfg = {"web": {
            "client_id": s.google_client_id, "client_secret": s.google_client_secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth", "token_uri": TOKEN_URI,
            "redirect_uris": [s.google_redirect_uri],
        }}
        # Confidential web client (has a secret) -> PKCE not required, so no verifier needs to survive the redirect.
        return Flow.from_client_config(cfg, scopes=SCOPES, redirect_uri=s.google_redirect_uri,
                                       autogenerate_code_verifier=False)

    def build_auth_url(self, state: str, callback_base: str) -> str:
        url, _ = self._flow().authorization_url(
            access_type="offline",   # we need a refresh token for unattended uploads
            prompt="consent",        # force Google to return the refresh token every time
            state=state,
        )
        return url

    def exchange_code(self, code: str) -> ChannelInfo:
        os.environ.setdefault("OAUTHLIB_RELAX_TOKEN_SCOPE", "1")  # Google may reorder/extend scopes
        flow = self._flow()
        try:
            flow.fetch_token(code=code)
        except Exception as e:
            raise YouTubeError(f"Google rejected the authorization code: {e}")
        creds = flow.credentials
        if not creds.refresh_token:
            raise YouTubeError("Google did not return a refresh token. Remove this app at "
                               "myaccount.google.com/permissions and connect again.")
        granted = set(creds.scopes or [])
        if "https://www.googleapis.com/auth/youtube.upload" not in granted:
            raise YouTubeError("The upload permission was not granted. Please connect again and tick every box.")
        from googleapiclient.discovery import build
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        try:
            items = yt.channels().list(part="snippet", mine=True).execute().get("items", [])
        except Exception as e:
            raise YouTubeError(f"Could not read your YouTube channel: {e}")
        if not items:
            raise YouTubeError("This Google account has no YouTube channel. Create one on youtube.com first.")
        ch = items[0]
        thumbs = ch["snippet"].get("thumbnails", {})
        thumb = (thumbs.get("default") or thumbs.get("medium") or {}).get("url", "")
        return ChannelInfo(ch["id"], ch["snippet"]["title"], thumb, creds.refresh_token, " ".join(granted))

    def _credentials(self, refresh_token: str):
        from google.auth.exceptions import RefreshError, TransportError
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        s = get_settings()
        creds = Credentials(token=None, refresh_token=refresh_token, token_uri=TOKEN_URI,
                            client_id=s.google_client_id, client_secret=s.google_client_secret, scopes=SCOPES)
        try:
            creds.refresh(Request())
        except RefreshError:
            raise YouTubeError("YouTube access was revoked or expired. Reconnect your channel in Settings.",
                               retryable=False, reauth=True)
        except TransportError as e:
            raise YouTubeError(f"Network error talking to Google: {e}", retryable=True)
        return creds

    def upload_video(self, refresh_token: str, file_path: str, meta: UploadMeta) -> UploadResult:
        from googleapiclient.discovery import build
        from googleapiclient.errors import HttpError
        from googleapiclient.http import MediaFileUpload
        creds = self._credentials(refresh_token)
        yt = build("youtube", "v3", credentials=creds, cache_discovery=False)
        body = {
            "snippet": {"title": meta.title, "description": meta.description,
                        "tags": meta.tags, "categoryId": meta.category_id},
            "status": {"privacyStatus": meta.privacy, "selfDeclaredMadeForKids": meta.made_for_kids},
        }
        try:
            media = MediaFileUpload(file_path, chunksize=8 * 1024 * 1024, resumable=True)
            req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
            response = None
            while response is None:
                _, response = req.next_chunk(num_retries=3)
            video_id = response["id"]
        except HttpError as e:
            raise _map_http_error(e)
        except (ConnectionError, TimeoutError, OSError) as e:
            raise YouTubeError(f"Network error during upload: {e}", retryable=True)

        warning = None
        if meta.thumbnail_path:
            try:
                yt.thumbnails().set(videoId=video_id,
                                    media_body=MediaFileUpload(meta.thumbnail_path, mimetype="image/jpeg")).execute()
            except HttpError as e:  # video is already live; do not fail the whole post
                warning = f"Video published, but the thumbnail could not be set: {_map_http_error(e).message}"
        return UploadResult(video_id, warning)

    def revoke(self, refresh_token: str) -> None:
        import requests
        try:
            requests.post("https://oauth2.googleapis.com/revoke", params={"token": refresh_token}, timeout=10)
        except Exception:
            log.warning("token revoke failed (ignored)")


def _map_http_error(e) -> YouTubeError:
    status = getattr(e.resp, "status", 0)
    reason = ""
    try:
        reason = (e.error_details or [{}])[0].get("reason", "") if getattr(e, "error_details", None) else ""
    except Exception:
        pass
    text = f"{reason or status}: {getattr(e, 'reason', '') or e}"
    if status in (500, 502, 503, 504):
        return YouTubeError(f"YouTube temporary error ({text})", retryable=True)
    if status == 401:
        return YouTubeError("YouTube rejected the credentials. Reconnect your channel.", reauth=True)
    if reason in ("quotaExceeded", "dailyLimitExceeded", "rateLimitExceeded"):
        return YouTubeError("YouTube API quota exceeded for today. Use Retry after the quota resets "
                            "(midnight Pacific Time).", retryable=False)
    if reason == "uploadLimitExceeded":
        return YouTubeError("This channel hit YouTube's upload limit. Try again later.", retryable=False)
    if status == 403 and reason in ("forbidden", "insufficientPermissions", "youtubeSignupRequired"):
        return YouTubeError(f"YouTube refused the request ({text}). Check the channel's permissions.", reauth=True)
    return YouTubeError(f"YouTube rejected the request ({text})", retryable=False)


# --------------------------------------------------------------------------- mock
class MockYouTube:
    """Pretends to be YouTube. A title containing [fail-retry] fails once-per-attempt with a retryable error;
    [fail-permanent] fails with a permanent one. This makes retry logic demonstrable without a Google account."""
    mode = "mock"

    def build_auth_url(self, state: str, callback_base: str) -> str:
        return f"{callback_base.rstrip('/')}/api/youtube/callback?{urlencode({'code': 'mock-code', 'state': state})}"

    def exchange_code(self, code: str) -> ChannelInfo:
        return ChannelInfo("UC_MOCK_CHANNEL", "Demo Channel (mock mode)", "", "mock-refresh-token", " ".join(SCOPES))

    def upload_video(self, refresh_token: str, file_path: str, meta: UploadMeta) -> UploadResult:
        if not os.path.exists(file_path):
            raise YouTubeError("Video file missing", retryable=False)
        if "[fail-retry]" in meta.title:
            raise YouTubeError("Simulated temporary YouTube error (503)", retryable=True)
        if "[fail-permanent]" in meta.title:
            raise YouTubeError("Simulated permanent rejection by YouTube", retryable=False)
        return UploadResult("mock" + uuid.uuid4().hex[:8])

    def revoke(self, refresh_token: str) -> None:
        pass


@lru_cache
def get_youtube():
    return RealYouTube() if get_settings().youtube_mode == "real" else MockYouTube()
