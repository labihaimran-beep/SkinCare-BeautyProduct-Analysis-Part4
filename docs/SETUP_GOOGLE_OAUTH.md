# Connecting real YouTube (Google OAuth 2.0)

Demo mode (`YOUTUBE_MODE=mock`) needs none of this. Do this only to publish to a real channel.

1. **Google Cloud Console** -> create a project -> **APIs & Services -> Library** -> enable **YouTube Data API v3**.
2. **OAuth consent screen** -> User type **External** -> fill app name/email.
   - Add scopes: `.../auth/youtube.upload` and `.../auth/youtube.readonly`.
   - While the app is in **Testing**, add your own Google account under **Test users**.
3. **Credentials -> Create credentials -> OAuth client ID -> Web application**.
   - Authorised redirect URI: `http://localhost:8000/api/youtube/callback` (must match `GOOGLE_REDIRECT_URI` exactly; use your HTTPS API URL in production).
4. Put the client id/secret in `backend/.env`:
   ```
   YOUTUBE_MODE=real
   GOOGLE_CLIENT_ID=...apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=...
   GOOGLE_REDIRECT_URI=http://localhost:8000/api/youtube/callback
   ```
5. Restart the API. In the app: **YouTube -> Connect YouTube channel**, pick the Google account that owns the channel, tick every permission box.

## Things to know (checked against Google's docs, November 2026; they change, so re-check)
- **The Google account must have a YouTube channel**, otherwise the connect step reports "no channel".
- **Testing mode tokens expire.** Google documents that refresh tokens for external apps left in *Testing* expire after about 7 days; the app then shows "Access expired, reconnect". Publishing the consent screen to *Production* avoids this, but `youtube.upload` is a sensitive scope, so Google verification is needed before many outside users can use it. For a course demo, reconnecting is fine.
- **Upload quota.** Google moved `videos.insert` to its own quota bucket (revision history, 1 June 2026); the quota calculator lists a default of roughly 100 uploads per day. Check the Quotas page in your Cloud console for your project's actual number. A quota error is reported on the post as a permanent failure with a clear message; press **Retry** after the quota resets (midnight Pacific Time).
- **Private-lock for unverified projects was lifted** on 2 November 2026 (earlier, uploads from unverified projects created after 28 July 2020 were forced private). Uploads can now be public; if a video still arrives private, check the channel's own default-visibility settings.
- **Paid promotion declaration.** From 16 November 2026 the API no longer defaults `paidProductPlacementDetails.hasPaidProductPlacement` to `false`; if you omit it, the video is not declared as free of paid placement. This app does **not** send that field yet. Product-promotion videos may need it, so check how your uploads appear in YouTube Studio and, if needed, add the field to `RealYouTube.upload_video` (and add `paidProductPlacementDetails` to the `part` parameter).
- **Custom thumbnails** need a verified channel (phone verification). If YouTube refuses, the video is still published and the post shows a warning.
- Revoke access any time at myaccount.google.com/permissions.
