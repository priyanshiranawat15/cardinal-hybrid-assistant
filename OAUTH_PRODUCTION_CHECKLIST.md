# Gmail OAuth production checklist

This deployment uses Google OAuth/XOAUTH2 for the dedicated synthetic Gmail
account. The grader receives the mailbox login separately, but never receives
the OAuth client secret or refresh token.

## Required before submission

1. In Google Auth Platform, select project `cardinal-assignment-3-513817`.
2. Open **Audience** and choose **Publish app** / **In production**.
3. Keep the app external and keep the dedicated synthetic Gmail account as the
   only account that authorizes it. An unverified-app warning is acceptable for
   a personal/class project under 100 users; continue only with this synthetic
   account.
4. After publishing, revoke the app's old grant from the synthetic account and
   run the local authorization helper again. This ensures the stored refresh
   token was issued after the production transition and is not subject to the
   seven-day Testing expiry.
5. Add new Secret Manager versions for `gmail-oauth-client-id`,
   `gmail-oauth-client-secret`, and `gmail-oauth-refresh-token`; never paste
   these values into source, Brightspace comments, or the video.
6. Redeploy/restart the Instance and use the scheduler run-now briefing. Verify
   that Telegram reports real unread synthetic mail.
7. In Brightspace comments, provide the dedicated Gmail address and its normal
   mailbox password as requested by the course, plus the dedicated Calendar
   account credentials. Keep two-step verification off only because the course
   explicitly requested direct grader login. Do not provide OAuth secrets.

## Evidence to retain

- Screenshot of Google Auth Platform showing **Publishing status: In production**.
- Secret Manager screenshot showing secret names and current version numbers,
  with values hidden.
- Telegram screenshot showing a new briefing with unread synthetic email.
- Never include passwords, refresh tokens, client secrets, API keys, or private
  calendar URLs in screenshots or the ZIP.
