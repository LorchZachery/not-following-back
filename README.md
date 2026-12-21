# Not Following Back: See Who Doesn't Follow You Back on Instagram, Threads, TikTok and X (No Login)

An open-source **AI agent skill for Claude, ChatGPT and Codex** that reads the data export Instagram, Threads, TikTok or X gives you and lists who doesn't follow you back, who you don't follow back, your mutuals and your pending follow requests. Compare two exports and it shows **who unfollowed you**. Give your AI assistant the zip you downloaded and ask in plain words: who doesn't follow me back on Instagram? who unfollowed me since last month? make me a list I can work through.

"Unfollower" apps ask for your password or log in as you, which breaks Instagram's and TikTok's rules and gets accounts limited, and some of them steal logins. This skill never logs in. It only reads the file the app gave you, with **tested Python scripts** that handle every export layout (Instagram changed its format again in 2026), JSON and HTML exports, renamed fields and deactivated accounts.

[Guide and FAQ on lorchlabs.com](https://lorchlabs.com/skills/not-following-back)

Works with **Claude Code, Claude.ai, ChatGPT, OpenAI Codex, Cursor, GitHub Copilot, Gemini CLI** and any agent that supports the open [Agent Skills](https://agentskills.io) format. The scripts are plain Python 3.9+ with no dependencies, and work offline. Not affiliated with Instagram, Meta, TikTok or X.

## Questions it answers

### How do I see who doesn't follow me back on Instagram?
Download your export (Accounts Center > Your information and permissions > Export your information > Followers and following, JSON, All time), then `check.py instagram-export.zip`. You get the accounts you follow that don't follow you back, oldest follows first, with links. `-o not-following-back.html` makes a page with a tick box for each account so you can work through them over a few days.

### How do I find out who unfollowed me on Instagram?
One export only shows who follows you now. Keep it, download another one later, and run `compare.py old.zip new.zip`: it lists who stopped following you (and which of those you still follow), your new followers, and who you followed or unfollowed in between.

### Is there a free Instagram not following back checker that doesn't need my password?
Yes. That's the point: the lists come from your own data download. Nothing logs in, nothing is uploaded.

### What's in followers_1.json and following.json?
They're the lists in Instagram's export (`connections/followers_and_following/`). Big accounts get `followers_2.json` and more. The scripts read them all, plus pending follow requests, recently unfollowed and the Threads lists, whether the username is stored as `value`, `title` or the 2026 `label_values` layout.

### Can my AI assistant download the Instagram data for me?
Yes, if it can use a browser you're already signed in to (Claude in Chrome, the Claude desktop app's browser, or another browser agent). Say "get my followers data for me": it opens Instagram's own **Export your information** page, picks only Followers and following, All time, JSON, and starts the export once you say yes. When Instagram says it's ready, it presses Download (you type your password if Instagram asks to confirm it's you), finds the zip with `find_export.py` and runs the check. It never asks for or types your password, never scrolls your followers list and never unfollows anyone. Instagram's terms don't allow automated access even when you're signed in, so it only presses the same export buttons you would, at a normal pace; you can always click them yourself instead. TikTok and X work the same way.

### Does it work for TikTok, Threads and X?
TikTok (`user_data_tiktok.json` or `Follower.txt`/`Following.txt`), Threads (inside the Instagram export) and X (`follower.js`/`following.js`; X only exports account IDs, so rows link to the profile).

### Can I leave out celebrities and brands?
`--ignore keep.txt` with one username or profile link per line.

A **not following back checker**, **Instagram unfollowers tracker** and **followers and following comparer** your AI assistant runs on your own export, with no login and nothing uploaded.

## Example output

`check.py instagram-export.zip --limit 3`:

```text
# Instagram: who doesn't follow you back

| | Accounts |
|---|---|
| Followers | 24 |
| Following | 8 |
| **Don't follow you back** | **4** |
| You don't follow back (fans) | 20 |
| Mutuals | 4 |
| Your follow requests still pending | 1 |
| You unfollowed recently | 1 |

## Don't follow you back (4)

You follow them; they don't follow you.

- [celebrity.example](https://www.instagram.com/celebrity.example), followed 2023-11-17
- [brand_example](https://www.instagram.com/brand_example), followed 2023-11-18
- [old_friend_x](https://www.instagram.com/old_friend_x), followed 2023-11-19
- ... and 1 more (write them all with `-o report.html` or `-o list.csv`)
```

## Install

### Claude Code

```text
/plugin marketplace add LorchZachery/not-following-back
/plugin install not-following-back@not-following-back
```

### Codex, Cursor, GitHub Copilot, Gemini CLI and other agents

```bash
npx skills add LorchZachery/not-following-back
```

This uses the open-source [`skills`](https://github.com/vercel-labs/skills) installer (needs Node.js) and asks which agents to install for.

### Claude.ai and the Claude desktop app

1. Download `not-following-back.zip` from this repo's [Releases](https://github.com/LorchZachery/not-following-back/releases) page.
2. In Claude, open **Customize > Skills** (on some plans and versions this is under **Settings**), choose **Add**, then **Upload skill**, and select the zip.
3. Turn the skill on. Skills need code execution enabled; on Team and Enterprise plans an admin may need to allow uploads.

### ChatGPT

1. Download `not-following-back.zip` from [Releases](https://github.com/LorchZachery/not-following-back/releases).
2. In ChatGPT, open **Skills** (at the time of writing: **Plugins** in the sidebar, then the **Skills** tab), choose **Add**, then **Upload from your computer**.
3. Skills in ChatGPT are currently available on Business, Enterprise, Healthcare and Edu workspaces, and a workspace admin may need to enable skill uploads. Menu names change; check OpenAI's help center if yours differ.

### Remote MCP server: ChatGPT, Claude and other apps, nothing to install

The same scripts also run as a free remote MCP server. No account, no sign-in:

```text
https://followers-mcp.lorchlabs.com/mcp
```

- **ChatGPT**: open **Plugins**, choose **+**, then **Add custom MCP server**, paste the URL and pick **No authentication**.
- **Claude**: **Customize > Connectors > Add custom connector**, paste the URL, choose **No sign-in**.
- **Claude Code**: `claude mcp add --transport http not-following-back https://followers-mcp.lorchlabs.com/mcp`
- **Codex**: `codex mcp add not-following-back --url https://followers-mcp.lorchlabs.com/mcp`

Files are processed in memory and deleted when the tool finishes. Setup for VS Code, Cursor and other clients: [lorchlabs.com/mcp](https://lorchlabs.com/mcp).

### Manual install

Copy the `skills/not-following-back` folder into your agent's skills folder (for example `~/.claude/skills/` for Claude Code).

## How to use it

Attach or point to your export and just ask, for example:

- "Who doesn't follow me back on Instagram? Leave out the celebrities."
- "Make me a checklist page of everyone who doesn't follow back."
- "Who unfollowed me since my January export?"
- "Who on TikTok do I follow that doesn't follow me?"
- "Put my Instagram fans I don't follow back in a spreadsheet."

## The scripts

All in `skills/not-following-back/scripts/`, Python 3.9+ standard library only, each with `--help`, a markdown report by default and `--json`:

| Script | What it does |
|---|---|
| `check.py` | Don't follow back, fans, mutuals, pending requests and recent unfollows for each platform in the export; `-o` .html checklist, .csv or .xlsx |
| `compare.py` | Two exports: who stopped following you, new followers, who you followed or unfollowed |

Run the tests with `python3 -m unittest discover -s tests` (or `python3 -m pytest -q`); `tests/make_fixtures.py` builds synthetic exports for every platform and layout.

## FAQ

**Why doesn't the count match my profile?**
Profile numbers include deactivated and restricted accounts and are cached. Exports leave out deleted accounts. Small differences are normal.

**Someone's listed but they follow me.**
They followed after you downloaded the export, changed username, or the follow is still a request to your private account. Download a fresh export.

**How fast can I unfollow?**
Instagram limits accounts that unfollow too quickly. Spread it out; the checklist page remembers your ticks.

**Is my data uploaded?**
No. The scripts run on your computer (or in your AI tool's sandbox) and make no network requests. The checklist page loads nothing from the internet.

## License

[MIT](LICENSE)

More free skills from Lorch Labs: [Wrapped for any app (Instagram, Netflix, TikTok and more)](https://github.com/LorchZachery/wrapped-anything) · [Spotify all-time stats](https://github.com/LorchZachery/spotify-all-time-stats) · [Photo date fixer](https://github.com/LorchZachery/photo-date-fixer) · [VCF contacts converter](https://github.com/LorchZachery/vcf-contacts-converter) · [MBOX viewer](https://github.com/LorchZachery/mbox-viewer) · [CSV to ICS converter](https://github.com/LorchZachery/csv-to-ics-converter)

<sub>Made by Lorch Labs LLC · [lorchlabs.com](https://lorchlabs.com) · [admin@lorchlabs.com](mailto:admin@lorchlabs.com)</sub>
