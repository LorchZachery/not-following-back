# FAQ

**Why doesn't the count match the number on my profile?**
Profile counts include accounts that are deactivated or restricted and are cached. Exports leave out deleted accounts and sometimes list a deactivated one with no username (the script counts those as left out). Small differences are normal.

**Someone shows as "doesn't follow back" but I'm sure they do.**
They may have followed you after the export was made, changed their username, or their account is private and the follow is still a request. Download a fresh export. Usernames are compared ignoring capitals.

**Who unfollowed me?**
Compare two exports from different dates with `compare.py OLD NEW`. An account in the old followers list but not the new one unfollowed or removed you, renamed, or deactivated. The export alone can't tell which.

**Are unfollower apps safe?**
Apps that ask for your password or log in for you break Instagram's and TikTok's terms; accounts get limited or locked, and some of those apps steal logins. This skill never logs in: it only reads the file the app gave you.

**How fast can I unfollow?**
Instagram doesn't publish a number but limits accounts that unfollow quickly. Spread it out (a few dozen an hour, a couple of hundred a day at most). The checklist page saves your ticks, so you can come back later.

**Does it work for business and creator accounts?**
Yes, the export is the same.

**What about X usernames?**
X's archive only has account IDs for followers and following. Open the link to see who it is.

## Can the agent download my export for me? Why won't it take my password?

If it can use a browser you're already signed in to, yes: it opens the app's own export page, requests Followers and following (JSON, All time) after you say yes, and downloads the zip when it's ready (see `browser-collect.md`). It won't take a username and password. Instagram's terms forbid apps that "request or collect Instagram usernames, passwords", a script logging in from a new place triggers "suspicious login" locks and two-factor prompts, and a password typed into a chat ends up in chat logs. Signing in yourself in your own browser avoids all three. It also won't read your followers list off your profile page: that's scraping, which Instagram limits and can lock accounts for.
