# Setup — official API apps for the self-hosted poster

Do this yourself, in a browser, signed into the accounts that own the Scary Hours Podcast YouTube channel, TikTok account and Instagram professional account. When a step asks you to hand a value back, put it in a **secure form**, not in chat and not in email.

This guide was checked against the official docs on 30 November 2026 (ET). Interface labels in the developer consoles move around; if a button has been renamed, follow the same idea on the current screen.

The finished poster lives in this `social/autopost/` folder. After the values are in `secrets/`, authentication is:

```bash
cd social/autopost
pip install -r requirements.txt
python3 auth.py youtube
python3 auth.py tiktok
python3 auth.py instagram
```

Tokens are stored under `secrets/` with mode 600 and are gitignored.

---

## 1. YouTube (YouTube Data API v3)

Official references:

- Upload guide (Desktop OAuth client, `videos.insert` resumable upload): https://developers.google.com/youtube/data/guides/uploading_a_video
- Resumable upload protocol: https://developers.google.com/youtube/data/guides/using_resumable_upload_protocol
- OAuth for installed / desktop apps: https://developers.google.com/identity/protocols/oauth2/native-app
- Consent / branding screen: https://support.google.com/cloud/answer/10311615
- Quota calculator: https://developers.google.com/youtube/data/determine_quota_cost
- Quota and compliance audits: https://developers.google.com/youtube/data/guides/quota_and_compliance_audits
- `videos.insert` reference (updated 23 November 2026): https://developers.google.com/youtube/data/reference/rest/v3/videos/insert
- Refresh token expiry: https://developers.google.com/identity/protocols/oauth2#expiration

### What is no longer true (older blog posts will be wrong)

- **Uploads from unverified API projects are no longer locked private.** The 28 July 2020 rule was reversed. The `videos.insert` docs and the upload guide (both updated 23 November 2026) say: videos uploaded from unverified API projects are not restricted to private viewing mode, and you do not need an API Compliance Audit to upload public or unlisted videos within the default quota.
- **A video upload no longer costs ~1,600 units of a shared 10,000-unit daily quota.** As of the current quota calculator, `videos.insert` has its own bucket: **100 uploads per day, 1 unit per call**. Other methods still share a default **10,000 units/day**. Daily quotas reset at midnight Pacific Time. A compliance audit is required only if you want more than the default allocation.

### Steps

1. Open https://console.cloud.google.com/ and sign in with the Google account that owns (or is a manager on) the podcast YouTube channel.
2. Click the project picker at the top, then **New Project**. Name it something like `Scary Hours Autopost`. Create it and make sure that project is selected.
3. Enable the API:
   1. Go to https://console.cloud.google.com/apis/library/youtube.googleapis.com
   2. Click **Enable**.
4. Configure the OAuth consent screen (Google Auth Platform). In the left nav this may appear as **APIs & Services > OAuth consent screen**, or as **Google Auth Platform > Branding / Audience / Data access**.
   1. If asked for User type, choose **External** unless this is a Google Workspace org and you want **Internal** (Internal only works for accounts in that org).
   2. App name: use a name that is not just “YouTube” or “Google” (Google rejects those). `Scary Hours Autopost` is fine.
   3. User support email and developer contact: your own address.
   4. App domain / homepage / privacy policy: optional while the publishing status is **Testing**. They are required if you later publish the app and request verification. The podcast site https://scaryhourspodcast.com/ can be the homepage once you have a privacy-policy page on that domain.
   5. Under **Audience** (or the testing / test users section), keep publishing status **Testing** for now and add the Google account that owns the YouTube channel as a **test user**. Only test users can authorize a Testing app.
   6. Under **Data access** / scopes, add `https://www.googleapis.com/auth/youtube`. That scope covers upload, `videos.list` (used by `status.py`) and posting a comment. It is a sensitive scope.
5. Important effect of **Testing** status, from Google's OAuth 2.0 documentation: a project whose consent screen is External and whose publishing status is Testing is issued a **refresh token that expires in 7 days** (this does not apply if the only scopes are OpenID profile/email). Plan to rerun `python3 auth.py youtube` weekly, or later publish the app (see below).
6. Create a Desktop OAuth client:
   1. Open https://console.cloud.google.com/apis/credentials
   2. **Create credentials > OAuth client ID**.
   3. Application type: **Desktop app**. Name it `Autopost desktop`.
   4. Create, then **Download JSON**. That file looks like `{"installed": {"client_id": "….apps.googleusercontent.com", "client_secret": "…", …}}`.
7. **Hand back, in a secure form, not in chat:** the downloaded JSON file, or the `client_id` and `client_secret` from it. They will be stored as `secrets/youtube-client.json` (mode 600). Do not commit this file.
8. After the file is in place, run `python3 auth.py youtube` on this computer. A browser window will open. Sign in as the channel owner / manager, click through the unverified-app warning if you see one (**Advanced > Go to Scary Hours Autopost**), and approve access. A refresh token is written to `secrets/youtube-token.json`.

### Publishing the consent screen, verification, and audits

- Staying in **Testing** is enough for a single-user tool. The only recurring cost is re-authorizing every 7 days.
- If you **Publish** the app (In production) so the refresh token no longer expires after 7 days, Google treats the YouTube scopes as **sensitive**. Unverified production apps show a warning screen. Verification (demo video, privacy policy on a verified domain, and a review) is required for a clean consent screen and for broader use. Google's branding help says verification is not required while publishing status is Testing, or if the user type is Internal or Personal.
- An **API Compliance Audit** (https://developers.google.com/youtube/data/guides/quota_and_compliance_audits) is needed only to raise quota above the default. Official docs do not state how long that audit takes; they say a member of the API Services team will contact you as soon as possible after you submit the Audit and Quota Extension Form.

Default upload privacy is `public` (the official default as of 23 November 2026). For a test upload, set `YOUTUBE_PRIVACY=unlisted` in the environment.

---

## 2. TikTok (Login Kit + Content Posting API)

Official references:

- Register an app: https://developers.tiktok.com/docs/en/getting-started-create-an-app
- App Review FAQ (review length): https://developers.tiktok.com/docs/en/getting-started-faq
- Login Kit for desktop (PKCE, loopback redirect URIs): https://developers.tiktok.com/docs/en/login-kit-desktop
- OAuth token lifetimes and refresh-token rotation: https://developers.tiktok.com/doc/oauth-user-access-token-management
- Direct Post: https://developers.tiktok.com/docs/en/content-posting-api-reference-direct-post
- Get started, Direct Post: https://developers.tiktok.com/docs/en/content-posting-api-get-started
- Media transfer / video specs: https://developers.tiktok.com/docs/en/content-posting-api-media-transfer-guide
- Content Sharing Guidelines (unaudited-client rules): https://developers.tiktok.com/docs/en/content-sharing-guidelines
- Get post status: https://developers.tiktok.com/docs/en/content-posting-api-reference-get-video-status

### Two separate reviews

There are two different gates:

1. **App review**, so the app can use Login Kit and the `video.publish` / `video.upload` scopes in Production. Official FAQ, updated 30 November 2026: “App review may take **several days to two weeks** after submission.”
2. **Content Posting API audit**, which lifts the private-only restriction. Official Direct Post and Content Sharing Guidelines: all content posted by **unaudited** clients is restricted to private viewing mode (`SELF_ONLY`). Unaudited clients can also allow at most 5 users to post in a 24-hour window, and those accounts must be private at the time of posting. To lift this, the API client must undergo an audit for Terms of Service compliance. **Official docs do not state how long that audit takes.** Until it is approved, this poster will send `privacy_level=SELF_ONLY`. After approval, set `"audited": true` in `tiktok-client.json` (or `TIKTOK_AUDITED=1`) so it can request `PUBLIC_TO_EVERYONE`.

You can also use **Sandbox mode** on the app page to try integrations without submitting the Production app for review. Sandbox is a restricted test environment, not a way to publish public posts.

### Steps

1. Open https://developers.tiktok.com/ and create a TikTok developer account with an email you control.
2. Creating or joining an organization is recommended but not required.
3. Click the profile icon > **Manage apps > Connect an app**. Choose an organization (or your individual account) as the owner.
4. Fill in **App details**:
   - App icon: 1024×1024, JPEG/JPG/PNG, up to 5 MB.
   - App name: `Scary Hours Autopost` (this is what the authorization screen shows).
   - Category and a short description of what the app does (posts approved podcast clips to the podcast's own TikTok account).
5. Under **Platforms**, enable **Desktop** (and Web if you want). Desktop and Web require the URL of your official website, for example https://scaryhourspodcast.com/.
6. Click **Add products** and add:
   - **Login Kit**
   - **Content Posting API**
7. In Login Kit settings for Desktop, register a Redirect URI. Official desktop rules: the URI must start with `http` or `https`, must be static, may only use host `localhost` or `127.0.0.1`, and **must include a port**. Wildcard ports are allowed and recommended. Register exactly:

   ```
   http://127.0.0.1:8765/callback/
   ```

   Optionally also register `http://127.0.0.1:*/callback/`.
8. Add the scopes **`video.publish`** and **`video.upload`** (and `user.info.basic` if it is not already included with Login Kit). Direct Post requires `video.publish`.
9. Verify URL properties for the website, terms of service and privacy policy URLs (and for any Pull-from-URL prefixes, which this poster does not need for `FILE_UPLOAD`). On the app page, click **URL properties** and verify by domain or URL prefix as the portal instructs. Official register-app guide: for apps created after 9 September 2024, Terms of Service, Privacy Policy, and the Web or Desktop URL must be verified before submission.
10. **Hand back, in a secure form, not in chat:** the **Client key** and **Client secret** from the Credentials section of the app page. They will be stored as `secrets/tiktok-client.json`:

    ```json
    {"client_key": "…", "client_secret": "…"}
    ```

11. Before Production review, you can run `python3 auth.py tiktok` in Sandbox if the portal lets Sandbox use the same redirect URI, to confirm the login flow. For public posting you still need the Production app approved and, later, the Content Posting audit.
12. Submit the **Production** app for review:
    1. In the App review section, explain in detail how each product and scope is used. Example wording: this is a self-hosted tool that publishes approved vertical clips from the Scary Hours Podcast to the podcast's own TikTok account, using the Content Posting API Direct Post with `FILE_UPLOAD`, only after the host has approved the copy.
    2. Upload at least one demo video (maximum 5 videos, 50 MB each) showing the end-to-end flow (open the tool, approve / run a post, result on the account). A screen recording of a Sandbox or `SELF_ONLY` test post is what they want to see.
    3. Save, then **Submit for review**. Status moves to **In review**. Official review time: **several days to two weeks**.
13. After the app is **Live**, run `python3 auth.py tiktok`. A browser opens the TikTok authorization page. Approve access. A token file is written to `secrets/tiktok-token.json`. Access tokens last about **2 hours**; refresh tokens last about **180 days** and **rotate on every refresh** (the poster replaces the stored refresh token automatically).
14. After you have successfully tested private (`SELF_ONLY`) posts, apply for the **Content Posting API audit** from the app's Content Posting API product area in the developer portal, as directed on that page. Official docs do not give a separate “apply here” URL or a timeline. Once TikTok confirms the audit is complete, tell the poster (via a secure note is fine) so `"audited": true` can be set.

Until the audit is done, posted videos are private. To make an already-posted clip public later, TikTok's guidelines say the account owner must first change the account to public, then change each video's privacy to “Everyone.”

---

## 3. Instagram Reels (Instagram Graph API / Facebook Login for Business)

Official references:

- Content publishing guide: https://developers.facebook.com/documentation/instagram-platform/content-publishing
- IG User media (Reels container, resumable upload, Reel specifications): https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media
- `media_publish`: https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media_publish
- Content publishing limit: https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/content_publishing_limit
- App Review introduction (review length): https://developers.facebook.com/docs/resp-plat-initiatives/app-review/introduction/
- App Review for Instagram: https://developers.facebook.com/docs/instagram-platform/app-review

This poster uses **Instagram API with Facebook Login** so it can call the resumable upload host `rupload.facebook.com`. The official publishing guide lists that path under Facebook Login for Business, with a Page access token, and permissions `instagram_basic`, `instagram_content_publish` and `pages_read_engagement`. The poster also requests `pages_show_list` (to find the Page) and `instagram_manage_comments` (to post the first comment after publish).

### Link the Instagram account to a Facebook Page first

1. The Instagram account must be a **professional** account (Business or Creator). In the Instagram app: Settings > Account type and tools (wording varies) > switch to professional if it is still personal.
2. Link that professional account to a **Facebook Page** you control (the podcast Page). This is done in Instagram's professional / Accounts Center settings, or from the Page's Instagram link settings on Facebook. Publishing will fail until this link exists.
3. Make sure the Facebook user you will log in as can perform **MANAGE** or **CREATE_CONTENT** on that Page.
4. If the Page later requires Page Publishing Authorization (PPA), complete PPA. The official publishing guide recommends doing this preemptively because the API cannot tell you whether PPA will be required.

### Create the Meta app

1. Open https://developers.facebook.com/ and log in.
2. **My Apps > Create App**. Choose a **Business** app type if that option is shown (Meta's app types change; the goal is an app that can use Facebook Login for Business and the Instagram API).
3. Add the products:
   - **Facebook Login for Business** (or Facebook Login, then Facebook Login for Business if it is a separate product).
   - **Instagram** / Instagram Graph API, if listed separately.
4. Under Facebook Login settings, add this Valid OAuth Redirect URI (the poster listens here during `auth.py instagram`):

   ```
   http://127.0.0.1:8766/callback/
   ```

   Meta allows HTTP loopback for this kind of development redirect. If the console rejects 127.0.0.1, try `http://localhost:8766/callback/` and rerun auth with `--redirect-uri` set to whatever you registered.
5. In App Review > Permissions and features (or the Instagram product settings), add / request:
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_show_list`
   - `pages_read_engagement`
   - `instagram_manage_comments` (optional, only needed for the first comment)
   - If the Page role was granted through Business Manager, the official guide also lists `ads_management` or `ads_read` as additionally required. Add those only if a publish attempt fails with a permission error that names them.
6. **App Review is not required if only people who have a role on the app will use it.** That is the official rule in Meta's App Review introduction: unapproved permissions can be requested from app users who have a role on the app. Add your Facebook account as an admin or developer on the app, keep using it that way, and you can publish to the linked Instagram professional account without waiting for review.
7. If you later need **Advanced Access** so people who are not app role-holders can authorize it, submit App Review with a screen recording of the publish flow. Official App Review introduction: “It typically takes us **less than one week** to process your submission, and often takes only **2–3 days**, but may take longer during peak periods.” Meta's other App Review FAQ pages say permission review **can take several weeks** when volume is high. Plan for the longer end if a deadline is tight.
8. **Hand back, in a secure form, not in chat:**
   - the app's **App ID**
   - the **App Secret** (App Settings > Basic)
   - the Facebook Page name (not anyone's personal name) and, if you can see it, the Instagram professional account username, so the poster can confirm it attached to the right Page

   These go in `secrets/meta-client.json`:

   ```json
   {"app_id": "…", "app_secret": "…"}
   ```

9. Run `python3 auth.py instagram`. Sign in as the Page-capable Facebook user, approve the permissions, and pick the podcast Page if asked. The poster exchanges the code for a short-lived user token, then a long-lived user token, then stores the **Page access token** plus the Instagram professional account id in `secrets/instagram-token.json`. Re-run auth if that token is later invalidated.

### Publishing limits (official)

The IG User Content Publishing Limit reference currently documents `config.quota_total` of **50** containers per `quota_duration` of **86400** seconds (24 hours). `status.py` will read the live `quota_usage` when you check an item.

Reel file rules used by `check_specs.py` come from the IG User Media “Reel Specifications” section: MP4 or MOV, moov atom at the front, AAC 48 kHz, H.264 or HEVC, 23–60 FPS, 3 seconds to 15 minutes, 300 MB maximum, 25 Mbps video maximum, recommended 9:16.

---

## What to do after the three apps exist

1. Send the client credentials (YouTube desktop JSON or id+secret; TikTok client key+secret; Meta app id+secret) in a **secure form, not in chat**.
2. Those files will be written under `secrets/` with mode 600.
3. Run the three `auth.py` commands, signing in as the account that owns each destination.
4. Confirm with a `--dry-run` against an `APPROVED` pack file, then a first live post (TikTok will stay `SELF_ONLY` until the audit is done; YouTube can be `unlisted` for a test by setting `YOUTUBE_PRIVACY=unlisted`).

Copy packs should be written to `$AUTOPOST_META_DIR/clip-0N-*.md` (defaults to `packs/` in this folder) with a `Status:` line of `APPROVED` plus the date, and a `Video file:` line, before anything goes out.
