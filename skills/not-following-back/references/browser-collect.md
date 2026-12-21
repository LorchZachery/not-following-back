# Getting the export with the user's signed-in browser

When you (the agent) can drive a browser the user is already signed in to, such as Claude in Chrome, the Claude desktop app's built-in browser, or another browser tool, you can do the "download your data" step for the user instead of reading them menu directions. The user asks "who doesn't follow me back on Instagram?" and you request the export, wait for it, download it and run the check.

This uses only the app's own **Export your information** feature, the same files the user would get by tapping through the menus. It does not read the followers list off the profile page, scroll follower dialogs or call private APIs.

## Rules

- **The user signs in. Never ask for, accept or type a password**, a one-time code, a backup code or a security answer. Instagram's terms forbid apps that "request or collect Instagram usernames, passwords", and password apps are how accounts get stolen or locked. If a page asks for any of these (Instagram usually asks for the password again before the download), stop and say: "Instagram wants your password to confirm it's you. Please type it in the browser yourself, then tell me to carry on." If the user pastes a password into the chat anyway, don't use it, and suggest they change it.
- **Ask before you submit.** Tell the user what you are about to request (Followers and following only, All time, JSON) and wait for a yes before pressing the final **Start export** / **Request data** button, and before downloading. One yes covers the request and the download for that app.
- **Only the export pages.** Open only the pages named below, on the app's own domain. Don't open the followers or following lists on the profile, don't scroll or copy them, and don't follow, unfollow, like or message anyone. Unfollowing stays with the user, by hand, from the checklist page.
- **Don't change anything else**: no settings, privacy choices, linked accounts, or "Delete" / "Deactivate" buttons (they sit on the same pages: never press them).
- **One request at a time.** Don't start a second export while one is pending, and don't re-request the same day. Many requests in a row look automated.
- **Go at a person's pace.** Click one thing at a time and let each page load. If you see a CAPTCHA, a "suspicious activity" or "try again later" message, or a "confirm it's you" check, stop and hand the browser to the user. Never try to get past one.
- **If the page doesn't match these steps** (Meta changes the labels often), look for the same words (Export / Download your information, Followers and following, JSON). If you can't find them, give the user the manual steps from `getting-your-export.md` instead of guessing.
- **Keep it local.** The zip goes to the user's computer and the scripts read it there. Don't upload it or paste the lists into the chat.

Tell the user once, plainly: "Instagram's terms don't allow automated access, even when you're signed in. I'll only press the same export buttons you would, on your request, at a normal pace. If you'd rather click them yourself, I'll tell you each step." Then do what they choose.

## Instagram (and Threads)

Threads follower lists come inside the Instagram export.

1. Open `https://accountscenter.instagram.com/info_and_permissions/dyi/`. If it shows a login page, ask the user to sign in, then reload.
2. Pick **Export your information** (older layout: **Download or transfer information**) > **Create export**. If an export is already in progress or ready, skip to step 6.
3. Choose the Instagram profile (the user picks if there are several). Choose **Export to device** (not to a cloud service).
4. **Customize information**: clear everything, then tick only **Followers and following** (under Connections). Older layout: **Some of your information** > **Followers and following**.
5. **Date range: All time.** **Format: JSON.** Media quality doesn't matter. Read the choices back to the user, get their yes, then press **Start export**.
6. Wait. A followers-only export is often ready in minutes and usually within an hour; big accounts take longer. Instagram emails the user and shows the export as **Ready** on the same page. Check back every 10 to 15 minutes by reloading the page; don't refresh faster. If you can't wait in this session, tell the user what to do when the email comes: open the same page and press Download, or ask you again.
7. When it says Ready, press **Download**. Instagram usually asks for the password again: the user types it. The zip is named like `instagram-USERNAME-2026-12-21-AbC123.zip` (sometimes `meta-...zip`).
8. Find it: `python3 scripts/find_export.py --newest --platform instagram --since-hours 3`. If it says a download is still in progress, wait for it.
9. Run `python3 scripts/check.py "PATH"` and report as SKILL.md says. Offer `-o not-following-back.html`.
10. Suggest keeping the zip (rename it with the date) to compare against a later export for "who unfollowed me".

## TikTok

1. Open `https://www.tiktok.com/setting/download-your-data` (or Settings > Privacy > Download your data). The user signs in if asked.
2. **Request data** tab: choose **Custom** (if offered) with Profile and Activity, or **All data**. **File format: JSON.** Read the choice back, get a yes, press **Request data**.
3. TikTok takes from minutes to a few days. Come back to the **Download data** tab and press **Download** when it shows ready (TikTok may ask the user to confirm it's them: they do that).
4. `python3 scripts/find_export.py --newest --platform tiktok`, then `check.py` on it.

## X (Twitter)

X makes the user type their password and a code from email or SMS before it will even start the request, and the archive takes a day or more. Open `https://x.com/settings/download_your_data`, hand the browser to the user for the password and code, then press **Request archive** after their yes. When X says it's ready (email or the same page), press **Download archive**, then run `find_export.py --platform x` and `check.py`.

## What the agent never does

- Sign in, type or store a password, code or cookie.
- Read follower or following lists from the profile pages or the app's internal API ("scraping"). That is the kind of automated collection that gets accounts rate-limited or locked.
- Follow, unfollow, remove followers or block anyone.
- Request exports on a schedule without the user asking each time.
