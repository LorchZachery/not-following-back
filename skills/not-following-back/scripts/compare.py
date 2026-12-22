#!/usr/bin/env python3
"""Who unfollowed me? Compare an older data export with a newer one (Instagram, Threads, TikTok or X)
and list who stopped following you, new followers, and who you followed or unfollowed in between.

  python3 scripts/compare.py instagram-january.zip instagram-june.zip
  python3 scripts/compare.py old.zip new.zip -o changes.html
  python3 scripts/compare.py old/followers_1.json new/followers_1.json   # just the followers lists

An account missing from the new export either unfollowed you, removed you, changed its username,
or was deactivated or deleted; the export can't tell these apart. Open the link to check.
"""
import argparse
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # works with python3 -I too
from fbkit import PLATFORM_NAMES, ExportError, load
from report_html import render
from tablekit import write_csv, write_xlsx

SECTIONS = {
    "lost": ("Stopped following you", "In the older export's followers, not in the newer one: unfollowed or removed "
             "you, renamed, or deactivated."),
    "lost_you_follow": ("Stopped following you, but you still follow them", "The ones most people want to know about."),
    "gained": ("New followers", "Follow you now; didn't in the older export."),
    "you_unfollowed": ("You unfollowed", "You followed them in the older export, not in the newer one."),
    "you_followed": ("You started following", "New in your following list."),
}


def has_following(exp):
    return "following" in exp.lists


def diff(old, new):
    """None for a section that can't be worked out (a following list is missing from one export)."""
    of, nf = old.get("followers"), new.get("followers")
    oi, ni = old.get("following"), new.get("following")
    both = has_following(old) and has_following(new)
    by = lambda a: a.username.lower()  # noqa: E731
    lost = [a for k, a in of.items() if k not in nf]
    return {
        "lost": sorted(lost, key=by),
        "lost_you_follow": sorted([a for a in lost if a.key in ni], key=by) if has_following(new) else None,
        "gained": sorted([a for k, a in nf.items() if k not in of], key=by),
        "you_unfollowed": sorted([a for k, a in oi.items() if k not in ni], key=by) if both else None,
        "you_followed": sorted([a for k, a in ni.items() if k not in oi], key=by) if both else None,
    }


def _order(o, n):
    """(swap, note). Swap only on real export dates (HTML page date or zip file times) at least a day apart.
    The newest follow date is no proof: if your newest follower unfollowed, the newer export looks older."""
    if o.exported_at and n.exported_at:
        if o.exported_at - n.exported_at > dt.timedelta(days=1):
            return True, "The second file was the older export, so the two were swapped."
        return False, ""
    if o.newest_entry and n.newest_entry and o.newest_entry > n.newest_entry:
        return False, ("The first export has a newer follow date than the second. If you passed the newer export "
                       "first, run it again with the older one first; the results below are reversed otherwise.")
    return False, ""


def build(a):
    old_all, new_all = load([a.old]), load([a.new])
    plats = [p for p in old_all if p in new_all]
    if a.platform:
        plats = [p for p in plats if p == a.platform]
    if not plats:
        raise ExportError("The two exports have no platform in common (or not the one asked for).")
    out, skipped = [], []
    for p in plats:
        o, n = old_all[p], new_all[p]
        if not o.get("followers") or not n.get("followers"):
            if a.platform or len(plats) == 1:
                raise ExportError(f"{PLATFORM_NAMES[p]}: both exports need a followers list with at least one "
                                  "account.")
            skipped.append(f"{PLATFORM_NAMES[p]} left out: one export has no followers on it.")
            continue
        swapped, note = _order(o, n)
        if swapped:
            o, n = n, o
        if note:
            o.warnings = o.warnings + [note]
        out.append((p, o, n, diff(o, n), swapped))
    if not out:
        raise ExportError("No platform has followers in both exports. " + " ".join(skipped))
    if any(s for *_, s in out):
        names = (os.path.basename(a.new), os.path.basename(a.old))
    else:
        names = (os.path.basename(a.old), os.path.basename(a.new))
    written = []
    if a.output:
        path = a.output
        if os.path.exists(path) and not a.overwrite:
            raise ExportError(f"{path} already exists; pass --overwrite or choose another -o.")
        if os.path.dirname(path):
            os.makedirs(os.path.dirname(path), exist_ok=True)
        ext = os.path.splitext(path)[1].lower()
        if ext in (".html", ".htm"):
            tabs = [(f"{p}-{k}", (PLATFORM_NAMES[p] + ": " if len(out) > 1 else "") + SECTIONS[k][0], SECTIONS[k][1], d[k])
                    for p, _, _, d, _ in out for k in SECTIONS if d[k] is not None]
            with open(path, "w", encoding="utf-8") as f:
                f.write(render("Who unfollowed me", f"{names[0]} → {names[1]}", tabs,
                               "cmp-" + "-".join(p for p, *_ in out)))
        elif ext in (".csv", ".xlsx"):
            headers = ["Platform", "Change", "Username", "Profile link", "You still follow them"]
            rows = []
            for p, _, n, d, _ in out:
                still = n.get("following") if "following" in n.lists else None
                for k in SECTIONS:
                    if k == "lost_you_follow":
                        continue
                    for x in d[k] or []:
                        flag = ("yes" if x.key in still else "no") if (k == "lost" and still is not None) else ""
                        rows.append([PLATFORM_NAMES[p], SECTIONS[k][0], x.username, x.href, flag])
            if ext == ".csv":
                write_csv(path, headers, rows)
            else:
                write_xlsx(path, [("Changes", headers, rows, [12, 30, 26, 44, 12])])
        else:
            raise ExportError("-o must end in .html, .csv or .xlsx")
        written.append(path)
    return out, written, skipped


def _count(exp, kind):
    return f"{len(exp.get(kind)):,}" if kind in exp.lists else "not in export"


def _warnings(o, n):
    out = []
    for w in o.warnings:
        out.append(f"Both exports: {w}" if w in n.warnings else f"Older export: {w}")
    out += [f"Newer export: {w}" for w in n.warnings if w not in o.warnings]
    return out


def to_markdown(out, written, limit, skipped=()):
    L = [s + "\n" for s in skipped]
    for p, o, n, d, swapped in out:
        L += [f"# {PLATFORM_NAMES[p]}: what changed", "",
              "| | Older | Newer |", "|---|---|---|",
              f"| Followers | {len(o.get('followers')):,} | {len(n.get('followers')):,} |",
              f"| Following | {_count(o, 'following')} | {_count(n, 'following')} |", ""]
        if swapped:
            L.append("The second file was the older export, so the two were swapped.\n")
        warns = _warnings(o, n)
        if warns:
            L += ["Warnings:"] + [f"- {w}" for w in warns] + [""]
        for k, (label, note) in SECTIONS.items():
            rows = d[k]
            if rows is None:
                L += [f"## {label}", "", "Can't tell: a following list is missing from one of the exports.", ""]
                continue
            L += [f"## {label} ({len(rows):,})", "", note, ""]
            for x in rows[:limit]:
                L.append(f"- [{x.username}]({x.href})")
            if len(rows) > limit:
                L.append(f"- ... and {len(rows) - limit:,} more (use `-o changes.html`)")
            L.append("")
    if written:
        L.append("Written: " + ", ".join(f"`{w}`" for w in written))
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("old", help="the older export (.zip, folder, or followers file)")
    ap.add_argument("new", help="the newer export")
    ap.add_argument("--platform", choices=list(PLATFORM_NAMES))
    ap.add_argument("--limit", type=int, default=100, help="names listed per section (default 100)")
    ap.add_argument("-o", "--output", help="write a .html page, .csv or .xlsx")
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    a = ap.parse_args(argv)
    try:
        out, written, skipped = build(a)
    except OSError as e:
        print(f"Error: can't write the output ({e.strerror or e}).", file=sys.stderr)
        return 1
    except ExportError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    if a.json:
        print(json.dumps({"files": written, "skipped": skipped, "platforms": [{
            "platform": PLATFORM_NAMES[p], "swapped": s,
            "older": {"followers": len(o.get("followers")),
                      "following": len(o.get("following")) if "following" in o.lists else None},
            "newer": {"followers": len(n.get("followers")),
                      "following": len(n.get("following")) if "following" in n.lists else None},
            "warnings": _warnings(o, n),
            **{k: (None if d[k] is None else [x.as_dict() for x in d[k]]) for k in SECTIONS}}
            for p, o, n, d, s in out]}, indent=2, ensure_ascii=False))
    else:
        print(to_markdown(out, written, a.limit, skipped))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
