This folder holds OAuth client credentials and refresh tokens for the
self-hosted poster. Files here are chmod 600 and gitignored.

Put client credentials here (or use environment variables — see SETUP.md).
Never paste client secrets or tokens into chat. Hand them back in a
secure form.

Expected files, after you create the developer apps and run auth.py:

- youtube-client.json   (the Desktop OAuth client JSON from Google Cloud)
- youtube-token.json    (written by: python auth.py youtube)
- tiktok-client.json    ({"client_key": "...", "client_secret": "..."})
- tiktok-token.json     (written by: python auth.py tiktok)
- meta-client.json      ({"app_id": "...", "app_secret": "..."})
- instagram-token.json  (written by: python auth.py instagram)

Optional in tiktok-client.json after TikTok has audited the app:
  "audited": true

This lets the poster request a public privacy level instead of SELF_ONLY.
