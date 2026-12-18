# Getting your followers export

Every big app lets you download your own data, including who follows you and who you follow. Ask for JSON when there's a choice; HTML works too but often has no follow dates.

## Instagram (and Threads)

1. Open Instagram > your profile > menu > **Settings and activity** > **Accounts Center**.
2. **Your information and permissions** > **Export your information** (older versions: **Download your information**).
3. **Create export** > choose your Instagram profile > **Export to device**.
4. **Customize information**: clear everything except **Followers and following** (under Connections). This keeps the export small and fast.
5. **Date range**: **All time**. **Format**: **JSON**. **Start export**.
6. Instagram emails a link, usually within an hour (big accounts take longer). Download the zip from the email or from the same screen. Links expire after a few days.

Files used (inside `connections/followers_and_following/`): `followers_1.json` (and `followers_2.json`... for big accounts), `following.json`, `pending_follow_requests.json`, `recently_unfollowed_profiles.json`, `close_friends.json`, `restricted_profiles.json`, `blocked_profiles.json`, `removed_suggestions.json`. Threads lists are in `your_instagram_activity/threads/followers.json` and `following.json` when Threads is included.

Instagram has changed the layout more than once (username under `value`, then under `title`, then a `label_values` list with translated labels in 2026). The scripts read all of them and say how many entries had no username.

Don't request exports many times a day; once a week or month is plenty for comparisons.

## TikTok

Settings and privacy > **Account** > **Download your data** > choose **JSON** and include profile and activity > **Request data**. When it's ready (usually within a day), download it from the **Download data** tab. The file is `user_data_tiktok.json` (or `user_data.json`); older TXT downloads have `Follower.txt` and `Following.txt`.

## X (Twitter)

Settings and privacy > **Your account** > **Download an archive of your data**. It can take a day or more. The archive's `data/follower.js` and `data/following.js` list account IDs only (X doesn't export usernames); each row links to the profile.

## Comparing over time

One export shows who follows you now; it can't show who left. Keep each export (rename it with the date, like `instagram-2026-12-01.zip`) and run `compare.py` on two of them.
