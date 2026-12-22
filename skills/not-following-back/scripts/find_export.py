#!/usr/bin/env python3
"""Find the follower export you just downloaded. Looks in Downloads (and Desktop) for Instagram, Threads,
TikTok and X data exports, newest first, and says which platform each one is for. Use it after the export
was downloaded in the browser, so nobody has to hunt for the zip.

  python3 scripts/find_export.py                      # markdown table of exports found, newest first
  python3 scripts/find_export.py --newest             # print only the path of the newest one
  python3 scripts/find_export.py --newest --platform instagram --since-hours 2
  python3 scripts/find_export.py ~/Downloads/other-folder --json

Only file names and the list of names inside each zip are read; nothing is uploaded.
"""
import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import zipfile

# zip/file name patterns the apps use for their downloads
NAME_HINTS = [
    (re.compile(r"^instagram[-_].*\.zip$", re.I), "instagram"),
    (re.compile(r"^meta[-_].*\.zip$", re.I), "instagram"),
    (re.compile(r"^threads[-_].*\.zip$", re.I), "threads"),
    (re.compile(r"^tiktok[-_ ]?data.*\.zip$|^user_data(_tiktok)?\.json$", re.I), "tiktok"),
    (re.compile(r"^twitter[-_].*\.zip$|^x[-_]archive.*\.zip$", re.I), "x"),
]
# list files inside an export, by platform
INSIDE = [
    (re.compile(r"(^|/)your_instagram_activity/threads/follow(ers|ing)\.(json|html?)$", re.I), "threads"),
    (re.compile(r"(^|/)followers_and_following/(followers(_\d+)?|following)\.(json|html?)$", re.I), "instagram"),
    (re.compile(r"(^|/)user_data(_tiktok)?\.json$|(^|/)(follower|following)(list)?\.txt$", re.I), "tiktok"),
    (re.compile(r"(^|/)data/follow(er|ing)\.js$", re.I), "x"),
]
NAMES = {"instagram": "Instagram", "threads": "Threads", "tiktok": "TikTok", "x": "X"}
PARTIAL = (".crdownload", ".part", ".download", ".partial", ".opdownload")
LOOSE = re.compile(r"^(followers(_\d+)?|following)( \(\d+\))?\.(json|html?)$", re.I)


def default_dirs():
    home = os.path.expanduser("~")
    out = []
    for d in ("Downloads", "Desktop", os.path.join("OneDrive", "Downloads"), os.path.join("OneDrive", "Desktop")):
        p = os.path.join(home, d)
        if os.path.isdir(p):
            out.append(p)
    return out


def platforms_in_zip(path):
    try:
        with zipfile.ZipFile(path) as z:
            names = z.namelist()
    except (zipfile.BadZipFile, OSError, EOFError, RuntimeError, NotImplementedError):
        return None
    found = set()
    for n in names:
        for rx, plat in INSIDE:
            if rx.search(n.replace("\\", "/")):
                found.add(plat)
                break
    return found


def scan(dirs, since=None, depth=1):
    """Return export candidates, newest first. `since` is a unix time; older files are skipped."""
    seen, out = set(), []
    for top in dirs:
        top = os.path.abspath(os.path.expanduser(top))
        if not os.path.isdir(top):
            raise ValueError(f"Not a folder: {top}")
        base_depth = top.rstrip(os.sep).count(os.sep)
        for root, dirnames, files in os.walk(top):
            if root.rstrip(os.sep).count(os.sep) - base_depth >= depth:
                dirnames[:] = []
            dirnames[:] = [d for d in dirnames if not d.startswith(".")]
            for f in files:
                p = os.path.join(root, f)
                if p in seen or f.startswith("."):
                    continue
                seen.add(p)
                try:
                    st = os.stat(p)
                except OSError:
                    continue
                if since and st.st_mtime < since:
                    continue
                low = f.lower()
                if low.endswith(PARTIAL):
                    stem = f[: f.lower().rfind(".")]
                    if any(rx.search(stem) for rx, _ in NAME_HINTS) or stem.lower().endswith(".zip"):
                        out.append({"path": p, "platforms": [], "status": "still downloading",
                                    "modified": st.st_mtime, "size": st.st_size})
                    continue
                hint = next((plat for rx, plat in NAME_HINTS if rx.search(f)), None)
                if low.endswith(".zip"):
                    plats = platforms_in_zip(p)
                    if plats is None:
                        if hint:
                            out.append({"path": p, "platforms": [hint], "status": "damaged or incomplete zip",
                                        "modified": st.st_mtime, "size": st.st_size})
                        continue
                    if not plats:
                        if hint:  # a real export with no follower lists in it
                            out.append({"path": p, "platforms": [hint], "status": "no follower lists inside",
                                        "modified": st.st_mtime, "size": st.st_size})
                        continue
                    out.append({"path": p, "platforms": sorted(plats), "status": "ready",
                                "modified": st.st_mtime, "size": st.st_size})
                elif hint == "tiktok" or LOOSE.match(f):
                    out.append({"path": p, "platforms": [hint or "instagram"], "status": "ready (single list file)",
                                "modified": st.st_mtime, "size": st.st_size})
    out.sort(key=lambda r: r["modified"], reverse=True)
    return out


def _when(ts):
    return dt.datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M")


def _size(n):
    return f"{n / 1_000_000:.1f} MB" if n >= 1_000_000 else f"{max(1, n // 1000)} KB"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__)
    ap.add_argument("folders", nargs="*", help="folders to look in (default: Downloads and Desktop)")
    ap.add_argument("--platform", choices=["instagram", "threads", "tiktok", "x"], help="only exports for this app")
    ap.add_argument("--since-hours", type=float, help="only files changed in the last N hours")
    ap.add_argument("--depth", type=int, default=1, help="how many subfolder levels to look into (default 1)")
    ap.add_argument("--newest", action="store_true", help="print only the path of the newest ready export")
    ap.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    a = ap.parse_args(argv)

    dirs = a.folders or default_dirs()
    if not dirs:
        print("No Downloads or Desktop folder found. Pass the folder the browser saves downloads to.", file=sys.stderr)
        return 1
    since = time.time() - a.since_hours * 3600 if a.since_hours else None
    try:
        rows = scan(dirs, since, max(0, a.depth))
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 1
    if a.platform:
        rows = [r for r in rows if a.platform in r["platforms"] or r["status"] == "still downloading"]

    if a.newest:
        ready = [r for r in rows if r["status"].startswith("ready")]
        if not ready:
            waiting = [r for r in rows if r["status"] == "still downloading"]
            msg = ("A download is still in progress: " + waiting[0]["path"] + ". Wait for it to finish."
                   if waiting else "No follower export found in " + ", ".join(dirs) + ".")
            print(msg, file=sys.stderr)
            return 1
        print(ready[0]["path"])
        return 0

    if a.json:
        print(json.dumps({"folders": dirs, "exports": [dict(r, modified=_when(r["modified"])) for r in rows]},
                         indent=2))
        return 0
    print("# Follower exports found\n")
    print("Looked in: " + ", ".join(dirs) + "\n")
    if not rows:
        print("None yet. If the app said the export is ready, download it first; if the browser saves "
              "somewhere else, pass that folder.")
        return 0
    print("| Downloaded | App | Status | Size | File |\n|---|---|---|---|---|")
    for r in rows:
        apps = ", ".join(NAMES.get(p, p) for p in r["platforms"]) or "?"
        print(f"| {_when(r['modified'])} | {apps} | {r['status']} | {_size(r['size'])} | `{r['path']}` |")
    print("\nNext: `python3 scripts/check.py \"PATH\"` on the newest ready one.")
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
