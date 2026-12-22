---
name: not-following-back
description: "Instagram not following back checker that runs tested scripts on the user's own data export instead of guessing or logging in. Use it when someone wants to know who doesn't follow them back on Instagram, Threads, TikTok or X (Twitter), who unfollowed them, see Instagram unfollowers, list fans they don't follow back, mutuals or pending follow requests, or open their Instagram data download (followers_1.json, following.json, a connections folder, or the whole zip). Reads Instagram and Threads exports in JSON or HTML (old and new layouts), TikTok user_data_tiktok.json or Follower.txt, and the X archive. Compares an older export with a newer one to show who stopped following, new followers and who the user unfollowed. Writes a clickable checklist page to work through unfollows, plus CSV or Excel. Never asks for or types a password and never scrapes the account, so it can't get it flagged. Also explains how to download the export, or requests and downloads it for the user in a browser they are signed in to."
license: MIT
compatibility: Python 3.9+ standard library. Works offline; no login, no password, no upload.
metadata:
  author: Lorch Labs LLC
  version: "1.1.1"
---

# Not Following Back

Find who doesn't follow you back, and who unfollowed you, from the data export each app gives you. Follower exports are thousands of JSON entries in several layouts (Instagram changed its format again in 2026): **never read the files into the chat or compare lists by hand.** Run the scripts and report what they print.

## Ground rules (always)

- **Never ask for, accept or type a password or login code, and never scrape follower lists or auto-unfollow.** Only the user's own data export is used. Instagram's terms forbid apps that collect usernames and passwords, and login apps get accounts limited or stolen. If the user offers their password, decline, say why, and offer the browser path below instead; if they paste it into the chat, don't use it and suggest changing it. They unfollow by hand (the checklist page tracks progress).
- **Getting the export for them is allowed only through the app's own export page, in a browser the user is already signed in to**, with their yes before you submit the request. See `references/browser-collect.md`.
- **The export can't say who unfollowed you.** One export only shows who follows you now. To find who unfollowed, compare two exports taken at different times (`compare.py`). Say this whenever the user asks "who unfollowed me" with one export, and suggest downloading another export now to compare against later.
- **Missing doesn't always mean unfollowed.** An account gone from the followers list unfollowed or removed you, changed its username, or was deactivated or deleted. Say so; links let the user check.
- **Report every count and warning** the scripts print (entries without a username, HTML exports without dates, a missing followers list). Never summarize a warning away.
- **Lists are private.** Don't paste long lists of usernames into the chat unless asked; point to the report page or file.

## Getting the export

**You have a browser the user is signed in to** (Claude in Chrome, the desktop app's built-in browser, another browser tool)? Offer to get the export for them: read `references/browser-collect.md` and follow it exactly. You open Instagram's (or TikTok's, or X's) export page, pick only Followers and following, All time, JSON, and press Start export after the user says yes. When it's ready you press Download; the user types their password if Instagram asks to confirm. Then `find_export.py --newest` finds the zip and you run `check.py`. Tell the user once that Instagram's terms don't allow automated access even when signed in, so you only press the same export buttons they would, at a normal pace, and that they can click them themselves if they prefer.

**No browser tool?** Give the steps from `references/getting-your-export.md`. Instagram (and Threads): Settings > Accounts Center > Your information and permissions > Export your information > Create export > Export to device > Customize information: only **Followers and following** > Date range **All time** > Format **JSON** > Start export. It usually arrives within an hour. TikTok: Settings and privacy > Account > Download your data (JSON). X: Settings > Your account > Download an archive of your data (can take a day or more).

## Running the scripts

Scripts are in `scripts/` next to this file and need only Python 3.9+. Inputs: the export `.zip` as downloaded, the unzipped folder, or the list files themselves (`followers_1.json`, `following.json`, ...). Every script has `--help`, prints a markdown report by default and JSON with `--json`. Exit code 0 is success; 1 is bad input (the message says why); 2 is a mistyped option. On Windows, use `py` (or `python`) if `python3` isn't found.

| The user says | Run |
|---|---|
| "Who doesn't follow me back on Instagram?", "check my unfollowers", "not following back" | `check.py EXPORT.zip` |
| "Give me a list I can work through", "make it clickable" | `check.py EXPORT.zip -o not-following-back.html` (tabs per list, search, tick boxes saved in the browser, copy list) |
| "As a spreadsheet" | `-o list.xlsx` or `-o list.csv` (add `--only not-following-back`) |
| "Except celebrities / brands / these friends" | `--ignore keep.txt` (one username or profile link per line) |
| "Who doesn't follow back on TikTok / Threads / X?" | same `check.py`; `--platform tiktok` when an export has several |
| "Get my data for me", "download it for me" (browser tool available) | follow `references/browser-collect.md`, then `find_export.py --newest` and `check.py` |
| "I downloaded it, where is it?" | `find_export.py` (looks in Downloads and Desktop, newest first; `--newest` for just the path) |
| "Who unfollowed me?", "who stopped following me since January?" | `compare.py OLD_EXPORT NEW_EXPORT` (`-o changes.html`) |
| "Oldest follows first", "newest first" | `--sort oldest` (default) / `--sort newest` / `--sort name` |

## Workflow

0. **No export yet?** Use the browser path if you can (above), otherwise give the steps and stop until the file arrives. If the user just downloaded it, `find_export.py --newest` finds it.
1. **Check** with `check.py EXPORT` and read the counts and warnings.
2. **Ask only what changes the result**: leave anyone out (`--ignore`)? want the clickable page or a spreadsheet? only one platform?
3. **Report** in this shape:

```markdown
**<Platform>:** <N> accounts you follow don't follow you back

| | Accounts |
|---|---|
| Followers | ... |
| Following | ... |
| Don't follow you back | ... |
| You don't follow back | ... |
| Mutuals | ... |

- <file made>
- <each warning, in plain words>

Next: <one line, e.g. open the page and tick each account as you unfollow it, or keep this export to compare next month>
```

4. For "who unfollowed me", run `compare.py` and lead with "Stopped following you, but you still follow them".
5. Remind the user to unfollow slowly (Instagram limits rapid unfollowing; a few dozen an hour is safer) and that private accounts they requested show under Requests pending.

No code execution available? Explain what the scripts would do and point the user to the repository; don't try to compare follower lists in the chat.

## References

- `references/browser-collect.md`: requesting and downloading the export for the user in their signed-in browser: rules, Instagram/Threads, TikTok and X steps.
- `references/getting-your-export.md`: downloading the export on Instagram, Threads, TikTok and X; what each file holds; layouts the scripts read.
- `references/faq.md`: why the numbers differ from the app, renamed and deactivated accounts, limits, safety of unfollow apps.
