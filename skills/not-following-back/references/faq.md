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
