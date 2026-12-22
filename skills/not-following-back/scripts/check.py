#!/usr/bin/env python3
"""Who doesn't follow you back? Read your own Instagram, Threads, TikTok or X data export and list:
accounts you follow that don't follow you back, fans you don't follow back, mutuals, follow requests
still pending, and accounts you recently unfollowed. No login, no password, no app that can get your
account flagged: only the files you downloaded.

  python3 scripts/check.py instagram-export.zip                  # markdown report
  python3 scripts/check.py instagram-export.zip -o report.html   # clickable checklist page
  python3 scripts/check.py export.zip -o not-following-back.csv --only not-following-back
  python3 scripts/check.py tiktok.zip --platform tiktok --sort oldest
  python3 scripts/check.py export.zip --ignore keep.txt          # skip celebrities, brands, friends you choose
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # works with python3 -I too
from fbkit import PLATFORM_NAMES, ExportError, load
from report_html import render
from tablekit import write_csv, write_xlsx

LISTS = {
    "not-following-back": ("Don't follow you back", "You follow them; they don't follow you."),
    "fans": ("You don't follow back", "They follow you; you don't follow them."),
    "mutuals": ("Mutuals", "You follow each other."),
    "pending": ("Requests pending", "Follow requests you sent that haven't been accepted (private accounts)."),
    "unfollowed": ("You unfollowed", "Accounts you unfollowed recently, from your own export."),
}


def _sort(accs, how):
    if how == "name":
        return sorted(accs, key=lambda a: a.username.lower())
    far = "9999" if how == "oldest" else "0000"
    key = lambda a: (a.followed_at.isoformat() if a.followed_at else far, a.username.lower())  # noqa: E731
    return sorted(accs, key=key, reverse=(how == "newest"))


def read_ignore(path):
    if not path:
        return set()
    out = set()
    try:
        with open(path, encoding="utf-8-sig") as f:
            lines = f.read().splitlines()
    except (OSError, UnicodeDecodeError) as e:
        raise ExportError(f"Can't read the --ignore file {path} ({getattr(e, 'strerror', None) or e}).")
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        x = re.search(r"(?:x|twitter)\.com/i/user/(\d+)", line)
        if x:  # X rows are keyed by account ID
            out.add(x.group(1))
            continue
        m = re.search(r"(?:instagram\.com|threads\.(?:net|com)|tiktok\.com)/(?:_u/)?@?([A-Za-z0-9._]+)", line)
        u = (m.group(1) if m else line.split(",")[0].lstrip("@")).lower()
        out.add(u[3:] if u.startswith("id:") else u)
    return out


def analyze(exp, ignore=(), sort="oldest"):
    fol, ing = exp.get("followers"), exp.get("following")
    ign = {i.lower() for i in ignore}
    skip = lambda a: a.username.lower() in ign or a.key in ign  # noqa: E731
    nfb = [a for k, a in ing.items() if k not in fol and not skip(a)]
    fans = [a for k, a in fol.items() if k not in ing and not skip(a)]
    mut = [a for k, a in ing.items() if k in fol]
    pend = [a for k, a in exp.get("pending").items() if k not in ing]
    # someone you unfollowed and then followed again is not "unfollowed" any more
    unf = [a for k, a in exp.get("unfollowed").items() if k not in ing]
    ignored = sum(1 for k, a in ing.items() if k not in fol and skip(a)) + \
        sum(1 for k, a in fol.items() if k not in ing and skip(a))
    return {"not-following-back": _sort(nfb, sort), "fans": _sort(fans, sort), "mutuals": _sort(mut, "name"),
            "pending": _sort(pend, sort), "unfollowed": _sort(unf, "newest"), "_ignored": ignored}


def build(a):
    exports = load(a.inputs)
    if a.platform:
        if a.platform not in exports:
            raise ExportError(f"No {PLATFORM_NAMES[a.platform]} lists in the inputs (found: "
                              f"{', '.join(PLATFORM_NAMES[p] for p in exports)}).")
        exports = {a.platform: exports[a.platform]}
    ignore = read_ignore(a.ignore)
    results = []
    wanted = [o.strip() for o in a.only.split(",") if o.strip()] if a.only else list(LISTS)
    if {"not-following-back", "fans", "mutuals"} & set(wanted):  # these compare two lists, so both must be there
        half = {p: [k for k in ("followers", "following") if k not in e.lists] for p, e in exports.items()}
        half = {p: k for p, k in half.items() if k}
        if len(half) == len(exports):
            plat, kinds = next(iter(half.items()))
            raise ExportError(f"No {' or '.join(kinds)} list in this {PLATFORM_NAMES[plat]} export, so who follows back "
                              "can't be worked out. Download the export again with 'Followers and following' "
                              "selected and the date range set to All time. (Lists that don't need it: "
                              "--only pending,unfollowed.)")
        for p, kinds in half.items():
            del exports[p]
            for e in exports.values():
                e.warnings.append(f"{PLATFORM_NAMES[p]} was left out: its export has no {' or '.join(kinds)} list.")
    for plat, exp in exports.items():
        res = analyze(exp, ignore, a.sort)
        results.append((plat, exp, res))
    only = [o.strip() for o in a.only.split(",") if o.strip()] if a.only else list(LISTS)
    for o in only:
        if o not in LISTS:
            raise ExportError(f"--only takes {', '.join(LISTS)}")
    written = []
    if a.output:
        out = a.output
        if os.path.exists(out) and not a.overwrite:
            raise ExportError(f"{out} already exists; pass --overwrite or choose another -o.")
        if os.path.dirname(out):
            os.makedirs(os.path.dirname(out), exist_ok=True)
        ext = os.path.splitext(out)[1].lower()
        if ext in (".html", ".htm"):
            tabs = []
            multi = len(results) > 1
            for plat, exp, res in results:
                for key in only:
                    if key in ("pending", "unfollowed") and not res[key]:
                        continue
                    label, note = LISTS[key]
                    tabs.append((f"{plat}-{key}", (PLATFORM_NAMES[plat] + ": " if multi else "") + label, note, res[key]))
            plats = " + ".join(PLATFORM_NAMES[p] for p, _, _ in results)
            sub = " · ".join(f"{PLATFORM_NAMES[p]}: {len(e.get('followers')):,} followers, "
                             f"{len(e.get('following')):,} following" for p, e, _ in results)
            page_id = "-".join(p for p, _, _ in results)  # stable, so ticks carry over to a newer export
            with open(out, "w", encoding="utf-8") as f:
                f.write(render(f"{plats} followers check", sub, tabs, page_id))
        elif ext in (".csv", ".xlsx"):
            headers = ["Platform", "List", "Username", "Profile link", "Followed or requested on"]
            rows = []
            for plat, exp, res in results:
                for key in only:
                    for acc in res[key]:
                        rows.append([PLATFORM_NAMES[plat], LISTS[key][0], acc.username, acc.href,
                                     acc.followed_at.date() if acc.followed_at else None])
            if ext == ".csv":
                write_csv(out, headers, rows)
            else:
                sheets = []
                for key in only:
                    rr = [r for r in rows if r[1] == LISTS[key][0]]
                    if rr or key in ("not-following-back", "fans"):
                        sheets.append((LISTS[key][0][:31], headers, rr, [12, 22, 26, 44, 14]))
                write_xlsx(out, sheets)
        else:
            raise ExportError("-o must end in .html, .csv or .xlsx")
        written.append(out)
    return results, only, written


def to_json(results, only, written):
    return {"files": written, "platforms": [{
        "platform": PLATFORM_NAMES[p], "followers": len(e.get("followers")), "following": len(e.get("following")),
        "format": sorted(e.fmt), "files_read": e.files,
        "counts": {k: len(r[k]) for k in LISTS}, "ignored": r["_ignored"],
        "lists": {k: [x.as_dict() for x in r[k]] for k in only}, "warnings": e.warnings} for p, e, r in results]}


def to_markdown(results, only, written, limit):
    L = []
    for plat, exp, res in results:
        name = PLATFORM_NAMES[plat]
        L += [f"# {name}: who doesn't follow you back", "",
              "| | Accounts |", "|---|---|",
              f"| Followers | {len(exp.get('followers')):,} |", f"| Following | {len(exp.get('following')):,} |",
              f"| **Don't follow you back** | **{len(res['not-following-back']):,}** |",
              f"| You don't follow back (fans) | {len(res['fans']):,} |", f"| Mutuals | {len(res['mutuals']):,} |"]
        if res["pending"]:
            L.append(f"| Your follow requests still pending | {len(res['pending']):,} |")
        if res["unfollowed"]:
            L.append(f"| You unfollowed recently | {len(res['unfollowed']):,} |")
        if res["_ignored"]:
            L.append(f"| On your ignore list (left out) | {res['_ignored']:,} |")
        for key in only:
            if key == "mutuals":
                continue
            rows = res[key]
            if not rows:
                continue
            label, note = LISTS[key]
            L += ["", f"## {label} ({len(rows):,})", "", note, ""]
            for acc in rows[:limit]:
                verb = {"fans": "since", "pending": "requested", "unfollowed": "unfollowed"}.get(key, "followed")
                when = f", {verb} {acc.followed_at:%Y-%m-%d}" if acc.followed_at else ""
                L.append(f"- [{acc.username}]({acc.href}){when}")
            if len(rows) > limit:
                L.append(f"- ... and {len(rows) - limit:,} more (write them all with `-o report.html` or `-o list.csv`)")
        if exp.warnings:
            L += ["", "Warnings:"] + [f"- {w}" for w in exp.warnings]
        L.append("")
    if written:
        L.append("Written: " + ", ".join(f"`{w}`" for w in written))
    L.append("The export can't say WHO unfollowed you; compare an older export with a new one: `compare.py OLD NEW`.")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("inputs", nargs="+", help="data export .zip, unzipped folder, or the list files themselves")
    ap.add_argument("--platform", choices=list(PLATFORM_NAMES), help="only this platform (when an export has several)")
    ap.add_argument("--only", help="comma list of: " + ", ".join(LISTS))
    ap.add_argument("--sort", choices=["oldest", "newest", "name"], default="oldest",
                    help="order by follow date (oldest first, default) or name")
    ap.add_argument("--ignore", help="text file of usernames or profile links to leave out (one per line)")
    ap.add_argument("--limit", type=int, default=50, help="names listed per section in the report (default 50)")
    ap.add_argument("-o", "--output", help="write a .html checklist page, .csv or .xlsx")
    ap.add_argument("--overwrite", action="store_true", help="replace an existing output file")
    ap.add_argument("--json", action="store_true", help="print JSON instead of markdown")
    a = ap.parse_args(argv)
    try:
        results, only, written = build(a)
    except OSError as e:
        print(f"Error: can't write the output ({e.strerror or e}).", file=sys.stderr)
        return 1
    except ExportError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(json.dumps(to_json(results, only, written), indent=2, ensure_ascii=False) if a.json
          else to_markdown(results, only, written, a.limit))
    return 0


if __name__ == "__main__":
    for _s in (sys.stdout, sys.stderr):  # Windows pipes default to cp1252, which can't print emoji
        if hasattr(_s, "reconfigure"):
            _s.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
