"""Read follower and following lists from the data exports of Instagram, Threads, TikTok and X (Twitter).

Every account becomes Account(platform, username, href, followed_at). Nothing logs in, nothing is uploaded:
the lists come only from the files the user downloaded from the app ("Download your information").

Instagram  connections/followers_and_following/followers_1.json (2, 3...), following.json, plus
           pending_follow_requests.json and recently_unfollowed_profiles.json. JSON or HTML exports,
           old (username in "value"), new (username in "title") and label_values layouts.
Threads    your_instagram_activity/threads/followers.json, following.json (same entries, wrapped).
TikTok     user_data_tiktok.json (Activity > Follower / Following lists) or Follower.txt / Following.txt.
X          data/follower.js and data/following.js (account IDs only; X doesn't export usernames).
"""
import datetime as dt
import html as htmlmod
import json
import os
import re
import zipfile
import zlib

__all__ = ["Account", "Export", "ExportError", "load", "PLATFORM_NAMES"]

MAX_FILE = 300_000_000
PLATFORM_NAMES = {"instagram": "Instagram", "threads": "Threads", "tiktok": "TikTok", "x": "X (Twitter)"}
USERNAME_RE = re.compile(r"^[A-Za-z0-9._]{1,64}$")
IG_URL_RE = re.compile(r"https?://(?:www\.)?instagram\.com/(?:_u/)?([A-Za-z0-9._]{1,64})/?", re.I)
TH_URL_RE = re.compile(r"https?://(?:www\.)?threads\.(?:net|com)/@?([A-Za-z0-9._]{1,64})/?", re.I)
NOT_USERS = {"accounts", "explore", "p", "reel", "reels", "stories", "direct", "about", "legal", "privacy", "_u"}

# Instagram/Threads file name -> list kind
IG_KINDS = [
    (re.compile(r"(?:^|/)followers(?:_\d+)?\.(json|html?)$", re.I), "followers"),
    (re.compile(r"(?:^|/)following\.(json|html?)$", re.I), "following"),
    (re.compile(r"(?:^|/)pending_follow_requests\.(json|html?)$", re.I), "pending"),
    (re.compile(r"(?:^|/)(?:recently_)?unfollowed_(?:profiles|users)\.(json|html?)$|(?:^|/)recently_unfollowed\.(json|html?)$", re.I), "unfollowed"),
]
TIKTOK_JSON_RE = re.compile(r"(?:^|/)user_data(?:_tiktok)?\.json$", re.I)
TIKTOK_TXT = [(re.compile(r"(?:^|/)(?:follower|followers|fans)(?:[ _]?list)?\.txt$", re.I), "followers"),
              (re.compile(r"(?:^|/)following(?:[ _]?list)?\.txt$", re.I), "following")]
X_JS = [(re.compile(r"(?:^|/)follower\.js$", re.I), "followers"), (re.compile(r"(?:^|/)following\.js$", re.I), "following")]


class ExportError(Exception):
    """Bad input: the message says what to do."""


class Account:
    __slots__ = ("platform", "username", "href", "followed_at", "uid")

    def __init__(self, platform, username, href="", followed_at=None, uid=""):
        self.platform, self.username, self.href, self.followed_at, self.uid = platform, username, href, followed_at, uid

    @property
    def key(self):
        return (self.uid or self.username).lower()

    def as_dict(self):
        return {"username": self.username, "link": self.href,
                "followed": self.followed_at.date().isoformat() if self.followed_at else ""}


class Export:
    """All lists found for one platform."""

    def __init__(self, platform):
        self.platform = platform
        self.lists = {}  # kind -> {key: Account}
        self.files = []
        self.fmt = set()
        self.unreadable = 0
        self.exported_at = None  # when the export was made: HTML <time>, else the zip's file times
        self.dated_by = ""  # "page" or "zip"
        self.newest_entry = None  # newest follow date in the lists (to spot swapped exports)
        self.warnings = []
        self.parts = set()  # followers_N numbers seen
        self.zip_time = None

    def add(self, kind, accounts):
        d = self.lists.setdefault(kind, {})
        for a in accounts:
            if a.key and a.key not in d:
                d[a.key] = a

    def get(self, kind):
        return self.lists.get(kind, {})


def _ts(v):
    if v in (None, "", 0):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        s = str(v).strip()
        m = re.match(r"^(\d{4})-(\d{2})-(\d{2})[ T](\d{2}):(\d{2})(?::(\d{2}))?", s)
        if m:
            return dt.datetime(*(int(x) for x in m.groups(default="0")), tzinfo=dt.timezone.utc)
        return None
    if f <= 0:
        return None
    if f > 1e12:
        f /= 1000
    try:
        return dt.datetime.fromtimestamp(f, dt.timezone.utc)
    except (OverflowError, OSError, ValueError):
        return None


def _user_from_url(url, platform):
    if not url:
        return ""
    rx = TH_URL_RE if platform == "threads" else IG_URL_RE
    m = rx.search(str(url))
    if m and m.group(1).lower() not in NOT_USERS:
        return m.group(1)
    return ""


def _profile_url(platform, username):
    return {"instagram": f"https://www.instagram.com/{username}",
            "threads": f"https://www.threads.com/@{username}",
            "tiktok": f"https://www.tiktok.com/@{username}"}.get(platform, "")


def _meta_entry(e, platform):
    """One Instagram/Threads list entry in any of the known layouts -> Account or None."""
    if not isinstance(e, dict):
        return None
    username, href, ts = "", "", None
    sld = e.get("string_list_data")
    if isinstance(sld, list) and sld and isinstance(sld[0], dict):
        it = sld[0]
        username = str(it.get("value") or "").strip().lstrip("@")
        href = str(it.get("href") or "")
        ts = _ts(it.get("timestamp"))
    if not username and isinstance(e.get("title"), str) and USERNAME_RE.match(e["title"].strip().lstrip("@")):
        username = e["title"].strip().lstrip("@")
    lv = e.get("label_values")
    if isinstance(lv, list):
        vals = [x for x in lv if isinstance(x, dict)]
        for x in vals:  # a URL value anywhere wins (labels are translated)
            u = _user_from_url(x.get("value") or x.get("href"), platform)
            if u:
                href = href or str(x.get("value") or x.get("href"))
                username = username or u
        if not username:
            for x in vals:
                lab = str(x.get("label", "")).lower()
                v = str(x.get("value") or "").strip().lstrip("@")
                if lab in ("username", "user name", "benutzername", "nombre de usuario", "nom d'utilisateur",
                           "nome utente", "nome de usuário", "gebruikersnaam") and USERNAME_RE.match(v):
                    username = v
                    break
        ts = ts or _ts(e.get("timestamp"))
    if not username:
        username = _user_from_url(href, platform)
    if not username:
        # last resort: any profile URL anywhere in the entry
        username = _user_from_url(json.dumps(e), platform)
    if not username or not USERNAME_RE.match(username) or username.lower() in NOT_USERS:
        return None
    # always link the plain profile URL (exports use /_u/ redirects and old domains)
    return Account(platform, username, _profile_url(platform, username), ts)


def _meta_list(data):
    """Find the list of entries in a parsed Instagram/Threads file: a bare list or the one list inside a dict."""
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        lists = [v for v in data.values() if isinstance(v, list)]
        if len(lists) == 1:
            return lists[0]
        for k, v in data.items():
            if isinstance(v, list) and (k.startswith("relationships_") or k.startswith("text_post_app")):
                return v
        return [x for v in lists for x in v]
    return []


_HTML_A = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.I | re.S)
_HTML_DATE = re.compile(r"<div>\s*([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4}),? (\d{1,2}):(\d{2})\s*([ap]m)?\s*</div>", re.I)
_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]


def _meta_html(text, platform):
    out = []
    for m in _HTML_A.finditer(text):
        href = htmlmod.unescape(m.group(1))
        user = _user_from_url(href, platform)
        if not user:
            continue
        ts = None
        tail = text[m.end():m.end() + 400]
        nxt = tail.lower().find("<a ")
        d = _HTML_DATE.search(tail[:nxt] if nxt >= 0 else tail)
        if d and d.group(1).lower()[:3] in _MONTHS:
            h = int(d.group(4)) % 12 + (12 if (d.group(6) or "").lower() == "pm" else 0) if d.group(6) else int(d.group(4))
            try:
                ts = dt.datetime(int(d.group(3)), _MONTHS.index(d.group(1).lower()[:3]) + 1, int(d.group(2)), h,
                                 int(d.group(5)), tzinfo=dt.timezone.utc)
            except ValueError:
                ts = None
        out.append(Account(platform, user, _profile_url(platform, user), ts))
    return out


def _tiktok_json(data):
    lists = {}

    def walk(node, depth=0):
        if depth > 8 or not isinstance(node, dict):
            return
        for k, v in node.items():
            nk = re.sub(r"[\s_-]", "", k.lower())
            kind = ("followers" if nk in ("fanslist", "followerlist", "followers", "follower")
                    else "following" if nk in ("following", "followinglist") else None)
            if isinstance(v, list) and v and isinstance(v[0], dict) and any(
                    re.sub(r"[\s_-]", "", kk.lower()) in ("username", "uniqueid") for kk in v[0]):
                if kind:
                    lists.setdefault(kind, v)
            elif kind and (v is None or v == []) and depth > 0:
                lists.setdefault(kind, [])  # TikTok writes null for an empty list
            elif isinstance(v, dict):
                walk(v, depth + 1)
    walk(data)
    out, bad = {}, 0
    for kind, items in lists.items():
        accs = []
        for it in items:
            if not isinstance(it, dict):
                bad += 1
                continue
            u = d = None
            for k, v in it.items():
                nk = re.sub(r"[\s_-]", "", k.lower())
                if nk in ("username", "uniqueid"):
                    u = str(v).strip().lstrip("@")
                elif nk in ("date", "time", "createtime"):
                    d = _ts(v)
            if u and USERNAME_RE.match(u):
                accs.append(Account("tiktok", u, _profile_url("tiktok", u), d))
            else:
                bad += 1
        out[kind] = accs
    return out, bad


def _tiktok_txt(text):
    accs = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        rec = {}
        for line in block.split("\n"):
            if ":" in line:
                k, v = line.split(":", 1)
                rec[k.strip().lower()] = v.strip()
        u = (rec.get("username") or rec.get("user name") or "").lstrip("@")
        if u and USERNAME_RE.match(u):
            accs.append(Account("tiktok", u, _profile_url("tiktok", u), _ts(rec.get("date"))))
    return accs


def _x_js(text, kind):
    body = text[text.find("=") + 1:] if text.lstrip().startswith("window.") else text
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        return None
    accs, bad = [], 0
    for it in data if isinstance(data, list) else []:
        inner = (it.get("follower") or it.get("following") or {}) if isinstance(it, dict) else {}
        aid = str(inner.get("accountId") or "").strip() if isinstance(inner, dict) else ""
        if aid.isdigit() and len(aid) <= 25:
            # rebuild the link from the numeric ID; never trust userLink from the file
            accs.append(Account("x", f"id:{aid}", f"https://x.com/i/user/{aid}", None, aid))
        else:
            bad += 1
    return accs, bad


def _platform_of(name, text=""):
    low = name.replace("\\", "/").lower()
    head = text[:50000]
    if "/threads/" in "/" + low or "text_post_app" in head or re.search(r"threads\.(?:net|com)/", head):
        return "threads"
    return "instagram"


_COPY_RE = re.compile(r"(?:\s*\(\d+\)|\s+copy(?:\s+\d+)?|-\d+)(?=\.(?:json|html?|js|txt)$)", re.I)


class _Collector:
    def __init__(self):
        self.exports = {}
        self.multi = []  # warnings about folders holding several exports
        self.when = None  # file time of the zip entry being read

    def _took(self, e, name):
        e.files.append(name)
        if self.when and (e.zip_time is None or self.when > e.zip_time):
            e.zip_time = self.when

    def exp(self, platform):
        return self.exports.setdefault(platform, Export(platform))

    def feed(self, name, read):
        # browsers rename a second download "followers_1 (1).json"; read it as followers_1.json
        low = _COPY_RE.sub("", name.replace("\\", "/").lower())
        base = low.rsplit("/", 1)[-1]
        if base.startswith("._"):
            return
        # X
        for rx, kind in X_JS:
            if rx.search(low) and ("/data/" in "/" + low or "twitter" in low or base in ("follower.js", "following.js")):
                got = _x_js(read().decode("utf-8", "replace"), kind)
                if got is not None:
                    accs, bad = got
                    e = self.exp("x")
                    e.unreadable += bad
                    e.add(kind, accs)
                    self._took(e, name)
                    e.fmt.add("js")
                return
        # TikTok
        if TIKTOK_JSON_RE.search(low):
            try:
                data = json.loads(read().decode("utf-8-sig"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                return
            got, bad = _tiktok_json(data)
            e = self.exp("tiktok")
            e.unreadable += bad
            for kind, accs in got.items():
                e.add(kind, accs)
            self._took(e, name)
            e.fmt.add("json")
            return
        for rx, kind in TIKTOK_TXT:
            if rx.search(low) and "followers_and_following" not in low:
                e = self.exp("tiktok")
                e.add(kind, _tiktok_txt(read().decode("utf-8-sig", "replace")))
                self._took(e, name)
                e.fmt.add("txt")
                return
        # Instagram / Threads
        for rx, kind in IG_KINDS:
            if rx.search(low):
                raw = read()
                text = raw.decode("utf-8-sig", "replace")
                plat = _platform_of(name, text)
                if kind in ("followers", "following") and "followers_and_following" not in low and \
                        plat != "threads" and not re.search(r"(^|/)(followers_\d+|following)\.", low):
                    return
                e = self.exp(plat)
                mpart = re.search(r"followers_(\d+)\.", low)
                if kind == "followers" and mpart:
                    e.parts.add(int(mpart.group(1)))
                if low.endswith((".html", ".htm")):
                    accs = _meta_html(text, plat)
                    e.fmt.add("html")
                    m = re.search(r'<time datetime="(\d{4}-\d{2}-\d{2}T[\d:]+Z)"', text)
                    if m:
                        e.exported_at = e.exported_at or _ts(m.group(1).replace("T", " ").rstrip("Z"))
                        e.dated_by = "page"
                else:
                    try:
                        data = json.loads(text)
                    except json.JSONDecodeError:
                        e.warnings.append(f"{name}: not valid JSON; the file may be cut off. Download the export again.")
                        return
                    entries = _meta_list(data)
                    if not entries and not isinstance(data, (list, dict)) or (isinstance(data, dict) and not any(
                            isinstance(v, list) for v in data.values())):
                        e.warnings.append(f"{name}: has no list of accounts in it; the file may be damaged. "
                                          "Download the export again.")
                    accs = []
                    for ent in entries:
                        a = _meta_entry(ent, plat)
                        if a:
                            accs.append(a)
                        else:
                            e.unreadable += 1
                    e.fmt.add("json")
                e.add(kind, accs)
                self._took(e, name)
                if kind in ("followers", "following"):
                    for acc in accs:
                        if acc.followed_at and (e.newest_entry is None or acc.followed_at > e.newest_entry):
                            e.newest_entry = acc.followed_at
                return


def _sniff_name(head):
    """A stand-in path for a list file whose name was lost, from its first bytes."""
    t = head.decode("utf-8-sig", "replace")
    low = t[:200000].lower()
    if re.search(r'"relationships_following"|"text_post_app_text_post_app_following"', t):
        return "connections/followers_and_following/following.json" if "text_post_app" not in t else "threads/following.json"
    if re.search(r'"text_post_app_text_post_app_followers"', t):
        return "threads/followers.json"
    if t.lstrip().startswith("[") and '"string_list_data"' in t:
        return "connections/followers_and_following/followers_1.json"
    if t.lstrip().startswith("window.ytd.follower.") or low.lstrip().startswith("window.ytd.follower."):
        return "data/follower.js"
    if low.lstrip().startswith("window.ytd.following."):
        return "data/following.js"
    if '"fanslist"' in low or '"following list"' in low or '"follower list"' in low:
        return "user_data_tiktok.json"
    if "<html" in low[:2000] and ("followers" in low[:5000] or "following" in low[:5000]):
        if re.search(r"<title>\s*following", low):
            return "connections/followers_and_following/following.html"
        if re.search(r"<title>\s*followers", low):
            return "connections/followers_and_following/followers_1.html"
    return None


def load(paths):
    """Read zips, folders or single files. Returns {platform: Export}."""
    if isinstance(paths, str):
        paths = [paths]
    col = _Collector()
    for p in paths:
        if not os.path.exists(p):
            raise ExportError(f"File not found: {p}")
        if os.path.isdir(p):
            zips_with_lists = []
            for root, _d, files in os.walk(p):
                for f in sorted(files):
                    fp = os.path.join(root, f)
                    if f.lower().endswith(".zip") and zipfile.is_zipfile(fp):
                        before = sum(len(x.files) for x in col.exports.values())
                        _zip(fp, col)
                        if sum(len(x.files) for x in col.exports.values()) > before:
                            zips_with_lists.append(f)
                    elif os.path.getsize(fp) <= MAX_FILE:
                        col.feed(os.path.relpath(fp, p), lambda fp=fp: open(fp, "rb").read())
            if len(zips_with_lists) > 1:
                col.multi.append(f"The folder {os.path.basename(os.path.normpath(p))} holds {len(zips_with_lists)} "
                                 f"exports ({', '.join(zips_with_lists[:4])}); their lists were merged, so anyone who "
                                 "unfollowed between them still counts as a follower. Pass one zip, or compare two "
                                 "with compare.py OLD NEW.")
        elif zipfile.is_zipfile(p):
            _zip(p, col)
        elif p.lower().endswith(".zip"):
            raise ExportError(f"{os.path.basename(p)} is not a complete zip file; the download probably didn't "
                              "finish. Download the export again.")
        else:
            if os.path.getsize(p) > MAX_FILE:
                raise ExportError(f"{p} is larger than 300 MB; that is not a follower list.")
            name = os.path.basename(p)
            if re.match(r"^(followers(_\d+)?|following)\.(json|html?)$", _COPY_RE.sub("", name), re.I):
                name = "connections/followers_and_following/" + name
            else:
                # uploads in chat apps often lose their names: tell followers from following by content
                with open(p, "rb") as fh:
                    guess = _sniff_name(fh.read(200000))
                if guess:
                    name = guess
            col.feed(name, lambda p=p: open(p, "rb").read())
    for e in col.exports.values():
        _finish(e)
        e.warnings = col.multi + e.warnings
    found = {k: v for k, v in col.exports.items() if "followers" in v.lists or "following" in v.lists}
    empty = [k for k, v in found.items() if not v.get("followers") and not v.get("following")]
    if found and len(empty) == len(found):
        raise ExportError("The followers and following lists in this export are empty. If you do have followers, "
                          "the export may have been made for a different account or time range; request it again "
                          "with 'All time' and 'Followers and following' selected.")
    found = {k: v for k, v in found.items() if k not in empty}
    if not found:
        partial = [k for k, v in col.exports.items() if v.files]
        if partial:
            raise ExportError("The export has no followers or following list. When requesting it, choose "
                              "'Followers and following' (Instagram/Threads) or include Profile/Activity (TikTok). "
                              "See references/getting-your-export.md.")
        raise ExportError("No follower lists found. Expected an Instagram, Threads, TikTok or X data export "
                          "(.zip or unzipped folder). See references/getting-your-export.md for how to download one.")
    return found


def _zip(path, col):
    try:
        with zipfile.ZipFile(path) as z:
            for info in z.infolist():
                if info.is_dir() or info.file_size > MAX_FILE:
                    continue
                n = info.filename
                if n.lower().endswith(".zip"):
                    continue
                y = info.date_time[0]
                # zip file times are local and only accurate to a few hours; enough to order two exports
                col.when = dt.datetime(*info.date_time, tzinfo=dt.timezone.utc) if 2010 <= y <= 2100 else None
                col.feed(n, lambda info=info, z=z: z.read(info))
            col.when = None
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError, NotImplementedError) as e:
        raise ExportError(f"{os.path.basename(path)} is damaged or incomplete ({str(e)[:60]}). Download the export "
                          "again and pass the new zip.")


def _finish(e):
    if not e.exported_at and e.zip_time:
        e.exported_at, e.dated_by = e.zip_time, "zip"
    if e.unreadable:
        e.warnings.append(f"{e.unreadable:,} list entr{'y' if e.unreadable == 1 else 'ies'} had no readable username "
                          f"(usually deleted or deactivated accounts) and {'was' if e.unreadable == 1 else 'were'} left out.")
    if e.platform == "x":
        e.warnings.append("X exports list account IDs, not usernames. Each row links to the profile; open it to see "
                          "the name.")
    if e.platform in ("instagram", "threads") and "html" in e.fmt and "json" not in e.fmt:
        main = list(e.get("followers").values()) + list(e.get("following").values())
        undated = sum(1 for a in main if not a.followed_at)
        if main and undated > len(main) / 10:
            e.warnings.append(f"{undated:,} accounts have no follow date in this HTML export. Request the export in "
                              "JSON format for dates.")
    if e.parts and len(e.parts) != max(e.parts):
        missing = sorted(set(range(1, max(e.parts) + 1)) - e.parts)
        e.warnings.append(f"Followers file part {', '.join(f'followers_{n}' for n in missing)} is missing, so some "
                          "followers are not counted. Pass the whole export folder or zip.")
    if e.platform == "tiktok":
        for kind in ("followers", "following"):
            n = len(e.get(kind))
            if n >= 9_800:
                e.warnings.append(f"TikTok {kind} list has {n:,} accounts; TikTok may cut long lists, so it can be "
                                  "incomplete.")
    for kind, other in (("following", "followers"), ("followers", "following")):
        if e.get(other) and kind not in e.lists:
            e.warnings.append(f"No {kind} list found, so 'not following back' can't be worked out. Download the "
                              "export again with 'Followers and following' selected." if kind == "following" else
                              "No followers list found, so every account you follow would look like it doesn't "
                              "follow back. Download the export again with 'Followers and following' selected.")
        elif e.get(other) and not e.get(kind):
            e.warnings.append(f"The {kind} list in the export is empty (0 accounts).")
