import json
import shutil
import os
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FX = os.path.join(HERE, "fixtures")
SCRIPTS = os.path.join(os.path.dirname(HERE), "skills", "not-following-back", "scripts")
sys.path.insert(0, SCRIPTS)

import fbkit  # noqa: E402
import check  # noqa: E402

if not os.path.exists(os.path.join(FX, "instagram-old.zip")):
    subprocess.run([sys.executable, os.path.join(HERE, "make_fixtures.py")], check=True)


def fx(n):
    return os.path.join(FX, n)


def run(script, *args):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], capture_output=True, text=True)
    return p.returncode, p.stdout, p.stderr


class TestEntries(unittest.TestCase):
    def test_layouts(self):
        old = {"string_list_data": [{"href": "https://www.instagram.com/a.b", "value": "a.b", "timestamp": 1700000000}]}
        new = {"title": "c_d", "string_list_data": [{"href": "https://www.instagram.com/_u/c_d", "timestamp": 1700000000}]}
        lab = {"timestamp": 1700000000, "label_values": [{"label": "Benutzername", "value": "e.f"},
                                                          {"label": "URL", "value": "https://www.instagram.com/e.f"}]}
        lab_url_only = {"label_values": [{"label": "Profil", "value": "https://www.instagram.com/g_h/"}]}
        self.assertEqual(fbkit._meta_entry(old, "instagram").username, "a.b")
        self.assertEqual(fbkit._meta_entry(new, "instagram").username, "c_d")
        self.assertEqual(fbkit._meta_entry(new, "instagram").href, "https://www.instagram.com/c_d")
        self.assertEqual(fbkit._meta_entry(lab, "instagram").username, "e.f")
        self.assertEqual(fbkit._meta_entry(lab_url_only, "instagram").username, "g_h")
        self.assertIsNone(fbkit._meta_entry({"title": "", "string_list_data": []}, "instagram"))
        self.assertEqual(fbkit._meta_entry(old, "instagram").followed_at.year, 2023)

    def test_bad_href_not_trusted(self):
        e = {"string_list_data": [{"href": "javascript:alert(1)", "value": "ok.user"}]}
        self.assertEqual(fbkit._meta_entry(e, "instagram").href, "https://www.instagram.com/ok.user")
        self.assertIsNone(fbkit._meta_entry({"title": "<script>", "string_list_data": [{}]}, "instagram"))


class TestLoad(unittest.TestCase):
    def test_instagram_zip(self):
        ex = fbkit.load(fx("instagram-old.zip"))
        ig = ex["instagram"]
        self.assertEqual(len(ig.get("followers")), 24)  # two shards, one empty placeholder skipped
        self.assertEqual(len(ig.get("following")), 8)   # hashtags not counted
        self.assertEqual(ig.unreadable, 1)
        self.assertIn("threads", ex)
        self.assertEqual(len(ex["threads"].get("following")), 2)

    def test_html_export(self):
        ig = fbkit.load(fx("instagram-html.zip"))["instagram"]
        self.assertEqual((len(ig.get("followers")), len(ig.get("following"))), (24, 8))
        self.assertTrue(all(a.followed_at for a in ig.get("following").values()))
        self.assertIsNotNone(ig.exported_at)

    def test_loose_files_and_folder(self):
        with tempfile.TemporaryDirectory() as d:
            zipfile.ZipFile(fx("instagram-old.zip")).extractall(d)
            base = os.path.join(d, "connections", "followers_and_following")
            ex = fbkit.load([os.path.join(base, "followers_1.json"), os.path.join(base, "followers_2.json"),
                             os.path.join(base, "following.json")])
            self.assertEqual(len(ex["instagram"].get("followers")), 24)
            ex2 = fbkit.load(d)
            self.assertEqual(len(ex2["instagram"].get("following")), 8)

    def test_tiktok_and_x(self):
        ex = fbkit.load([fx("user_data_tiktok.json"), fx("x-archive.zip")])
        self.assertEqual(sorted(ex), ["tiktok", "x"])
        self.assertEqual(len(fbkit.load(fx("tiktok-txt.zip"))["tiktok"].get("followers")), 2)
        self.assertTrue(all(a.username.startswith("id:") for a in ex["x"].get("followers").values()))

    def test_errors(self):
        with self.assertRaises(fbkit.ExportError) as c:
            fbkit.load(fx("following-only.zip"))
        self.assertIn("Followers and following", str(c.exception))
        with self.assertRaises(fbkit.ExportError):
            fbkit.load(fx("not-an-export.json"))
        with self.assertRaises(fbkit.ExportError):
            fbkit.load(fx("missing.zip"))


class TestCheck(unittest.TestCase):
    def test_analysis(self):
        ig = fbkit.load(fx("instagram-old.zip"))["instagram"]
        r = check.analyze(ig)
        self.assertEqual([a.username for a in r["not-following-back"]],
                         ["celebrity.example", "brand_example", "old_friend_x", "quiet.account"])
        self.assertEqual(len(r["fans"]), 20)
        self.assertEqual(len(r["mutuals"]), 4)  # Mixed.Case.User matches mixed.case.user
        self.assertEqual([a.username for a in r["pending"]], ["private.example"])  # mutual.alpha already followed
        self.assertEqual([a.username for a in r["unfollowed"]], ["gone_account"])

    def test_ignore_file(self):
        ig = fbkit.load(fx("instagram-old.zip"))["instagram"]
        r = check.analyze(ig, check.read_ignore(fx("ignore.txt")))
        self.assertEqual(len(r["not-following-back"]), 2)
        self.assertEqual(r["_ignored"], 2)

    def test_cli_json(self):
        code, out, err = run("check.py", fx("instagram-old.zip"), "--platform", "instagram", "--json")
        self.assertEqual(code, 0, err)
        p = json.loads(out)["platforms"]
        self.assertEqual(len(p), 1)
        self.assertEqual(p[0]["counts"]["not-following-back"], 4)

    def test_outputs(self):
        d = tempfile.mkdtemp()
        for ext in ("html", "csv", "xlsx"):
            out = os.path.join(d, "r." + ext)
            code, _, err = run("check.py", fx("instagram-old.zip"), "-o", out)
            self.assertEqual(code, 0, err)
            self.assertTrue(os.path.getsize(out) > 200)
        page = open(os.path.join(d, "r.html"), encoding="utf-8").read()
        self.assertIn("celebrity.example", page)
        self.assertIn("default-src 'none'", page)
        self.assertNotIn("http://", page.split("<script id=\"data\"")[0].replace("http-equiv", ""))
        rows = open(os.path.join(d, "r.csv"), encoding="utf-8-sig").read().splitlines()
        self.assertEqual(len(rows), 1 + 4 + 20 + 4 + 1 + 1 + 1 + 0 + 1)
        code, _, err = run("check.py", fx("instagram-old.zip"), "-o", os.path.join(d, "r.csv"))
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)

    def test_script_injection_escaped(self):
        from report_html import render
        acc = fbkit.Account("instagram", "a</script><b>", "https://www.instagram.com/x")
        page = render("t", "s", [("k", "L", "n", [acc])], "id")
        self.assertNotIn("a</script><b>", page)


class TestCompare(unittest.TestCase):
    def test_compare(self):
        code, out, err = run("compare.py", fx("instagram-old.zip"), fx("instagram-new.zip"), "--json")
        self.assertEqual(code, 0, err)
        p = json.loads(out)["platforms"][0]
        self.assertEqual([x["username"] for x in p["lost"]], ["demo_follower_03", "mutual.beta"])
        self.assertEqual([x["username"] for x in p["lost_you_follow"]], ["mutual.beta"])
        self.assertEqual([x["username"] for x in p["gained"]], ["new_fan_01", "new_fan_02"])
        self.assertEqual([x["username"] for x in p["you_unfollowed"]], ["brand_example"])
        self.assertEqual([x["username"] for x in p["you_followed"]], ["new_follow_01"])

    def test_compare_html(self):
        out = os.path.join(tempfile.mkdtemp(), "c.html")
        code, _, err = run("compare.py", fx("instagram-old.zip"), fx("instagram-new.zip"), "-o", out)
        self.assertEqual(code, 0, err)
        self.assertIn("mutual.beta", open(out, encoding="utf-8").read())


class TestSkillMd(unittest.TestCase):
    def test_frontmatter(self):
        text = open(os.path.join(SCRIPTS, "..", "SKILL.md"), encoding="utf-8").read()
        fm = text.split("---")[1]
        desc = [l for l in fm.splitlines() if l.startswith("description:")][0][len("description:"):].strip().strip('"')
        self.assertLessEqual(len(desc), 1024)
        self.assertNotIn("<", desc)

    def test_help(self):
        for s in ("check.py", "compare.py"):
            self.assertEqual(run(s, "--help")[0], 0)


def _ig_entry(u, ts=1700000000):
    return {"string_list_data": [{"href": f"https://www.instagram.com/{u}", "value": u, "timestamp": ts}]}


def _write(d, rel, obj):
    p = os.path.join(d, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(obj if isinstance(obj, str) else json.dumps(obj))
    return p


class TestRealInputFixes(unittest.TestCase):
    """Regression tests for problems found by testing on real public exports."""

    def test_corrupt_and_truncated_zip(self):
        d = tempfile.mkdtemp()
        raw = open(fx("instagram-old.zip"), "rb").read()
        trunc = os.path.join(d, "trunc.zip")
        open(trunc, "wb").write(raw[: len(raw) // 2])
        bad = os.path.join(d, "bad.zip")
        b = bytearray(raw)
        with zipfile.ZipFile(fx("instagram-old.zip")) as z:
            first = z.infolist()[0]
            start = first.header_offset + 30 + len(first.filename.encode()) + len(first.extra)
        for i in range(start, start + min(40, first.compress_size)):
            b[i] ^= 0x5A
        open(bad, "wb").write(bytes(b))
        for p in (trunc, bad):
            code, out, err = run("check.py", p)
            self.assertEqual(code, 1, (p, err))
            self.assertNotIn("Traceback", err)
            self.assertIn("again", err)

    def test_renamed_download_passed_directly(self):
        d = tempfile.mkdtemp()
        f1 = _write(d, "followers_1 (1).json", [_ig_entry("a"), _ig_entry("b")])
        f2 = _write(d, "following.json", {"relationships_following": [_ig_entry("a"), _ig_entry("c")]})
        exp = fbkit.load([f1, f2])["instagram"]
        self.assertEqual(len(exp.get("followers")), 2)
        self.assertEqual([a.username for a in check.analyze(exp)["not-following-back"]], ["c"])

    def test_threads_files_passed_directly(self):
        d = tempfile.mkdtemp()
        e = lambda u: {"string_list_data": [{"href": f"https://www.threads.com/@{u}", "value": u}]}  # noqa: E731
        f1 = _write(d, "followers.json", {"text_post_app_text_post_app_followers": [e("a")]})
        f2 = _write(d, "following.json", {"text_post_app_text_post_app_following": [e("a"), e("b")]})
        got = fbkit.load([f1, f2])
        self.assertEqual(list(got), ["threads"])
        self.assertTrue(got["threads"].get("following")["b"].href.startswith("https://www.threads.com/@"))

    def test_ignore_u_links_and_count(self):
        d = tempfile.mkdtemp()
        ign = _write(d, "keep.txt", "https://www.instagram.com/_u/c\nfan1\n")
        self.assertEqual(check.read_ignore(ign), {"c", "fan1"})
        f1 = _write(d, "x/followers_1.json", [_ig_entry("a"), _ig_entry("fan1")])
        f2 = _write(d, "x/following.json", {"relationships_following": [_ig_entry("a"), _ig_entry("c")]})
        res = check.analyze(fbkit.load([f1, f2])["instagram"], check.read_ignore(ign))
        self.assertEqual(res["_ignored"], 2)
        self.assertEqual(res["not-following-back"], [])

    def test_x_ids_validated_and_links_rebuilt(self):
        d = tempfile.mkdtemp()
        js = ('window.YTD.follower.part0 = [{"follower": {"accountId": "111", "userLink": "javascript:alert(1)"}},'
              '{"follower": {"accountId": "333) [x](https://evil.example", "userLink": "https://evil.example"}}]')
        _write(d, "data/follower.js", js)
        _write(d, "data/following.js", 'window.YTD.following.part0 = [{"following": {"accountId": "111"}}]')
        exp = fbkit.load([d])["x"]
        self.assertEqual(list(exp.get("followers")), ["111"])
        self.assertEqual(exp.get("followers")["111"].href, "https://x.com/i/user/111")
        self.assertEqual(exp.unreadable, 1)

    def test_compare_keeps_warnings_and_unknown_following(self):
        d = tempfile.mkdtemp()
        o = _write(d, "old/followers_1.json", [_ig_entry("a"), {"title": ""}])
        n = _write(d, "new/followers_1.json", [_ig_entry("b")])
        code, out, err = run("compare.py", o, n, "--json")
        self.assertEqual(code, 0, err)
        r = json.loads(out)["platforms"][0]
        self.assertTrue(r["warnings"])
        self.assertIsNone(r["newer"]["following"])
        self.assertIsNone(r["you_unfollowed"])
        self.assertEqual([x["username"] for x in r["lost"]], ["a"])

    def test_compare_no_swap_on_follow_dates_alone(self):
        # ponytail must-fix: the newest follower unfollowed, so the newer export's newest follow date is OLDER.
        # Swapping on that would list them as a new follower instead of someone who stopped following.
        d = tempfile.mkdtemp()
        old = _write(d, "old/followers_1.json", [_ig_entry("a", 1600000000), _ig_entry("spam", 1700000000)])
        new = _write(d, "new/followers_1.json", [_ig_entry("a", 1600000000)])
        code, out, err = run("compare.py", old, new, "--json")
        self.assertEqual(code, 0, err)
        r = json.loads(out)["platforms"][0]
        self.assertFalse(r["swapped"])
        self.assertEqual([x["username"] for x in r["lost"]], ["spam"])
        self.assertEqual(r["gained"], [])
        self.assertTrue(any("newer follow date" in w for w in r["warnings"]))

    def test_compare_swaps_on_zip_file_times(self):
        d = tempfile.mkdtemp()

        def z(name, users, when):
            p = os.path.join(d, name)
            with zipfile.ZipFile(p, "w") as zf:
                zf.writestr(zipfile.ZipInfo("connections/followers_and_following/followers_1.json", when),
                            json.dumps([_ig_entry(u) for u in users]))
            return p
        old = z("jan.zip", ["a", "gone"], (2026, 1, 5, 10, 0, 0))
        new = z("jun.zip", ["a", "b"], (2026, 6, 5, 10, 0, 0))
        r = json.loads(run("compare.py", new, old, "--json")[1])["platforms"][0]
        self.assertTrue(r["swapped"])
        self.assertEqual([x["username"] for x in r["lost"]], ["gone"])
        self.assertEqual([x["username"] for x in r["gained"]], ["b"])
        r = json.loads(run("compare.py", old, new, "--json")[1])["platforms"][0]
        self.assertFalse(r["swapped"])

    def test_compare_skips_platform_with_no_followers(self):
        d = tempfile.mkdtemp()
        for side, users in (("old", ["a", "b"]), ("new", ["a"])):
            base = os.path.join(d, side, "connections", "followers_and_following")
            _write(base, "followers_1.json", [_ig_entry(u) for u in users])
            _write(base, "following.json", {"relationships_following": [_ig_entry("a")]})
            th = os.path.join(d, side, "your_instagram_activity", "threads")
            _write(th, "followers.json", {"text_post_app_text_post_app_followers": []})
            _write(th, "following.json", {"text_post_app_text_post_app_following": [_ig_entry("t")]})
        code, out, err = run("compare.py", os.path.join(d, "old"), os.path.join(d, "new"), "--json")
        self.assertEqual(code, 0, err)
        r = json.loads(out)
        self.assertEqual([p["platform"] for p in r["platforms"]], ["Instagram"])
        self.assertTrue(r["skipped"])
        self.assertEqual(run("compare.py", os.path.join(d, "old"), os.path.join(d, "new"), "--platform", "threads")[0], 1)

    def test_compare_output_folder_created_and_still_follow_flag(self):
        d = tempfile.mkdtemp()
        out = os.path.join(d, "new-dir", "changes.csv")
        code, _, err = run("compare.py", fx("instagram-old.zip"), fx("instagram-new.zip"), "-o", out)
        self.assertEqual(code, 0, err)
        with open(out, encoding="utf-8-sig") as f:
            head = f.readline()
        self.assertIn("You still follow them", head)

    def test_ignore_x_ids_and_missing_file(self):
        d = tempfile.mkdtemp()
        _write(d, "data/follower.js", 'window.YTD.follower.part0 = [{"follower": {"accountId": "111"}}]')
        _write(d, "data/following.js", 'window.YTD.following.part0 = [{"following": {"accountId": "222"}}, '
                                        '{"following": {"accountId": "333"}}]')
        ign = os.path.join(d, "keep.txt")
        with open(ign, "w") as f:
            f.write("https://x.com/i/user/222\n333\n")
        res = check.analyze(fbkit.load([d])["x"], check.read_ignore(ign))
        self.assertEqual(res["not-following-back"], [])
        self.assertEqual(res["_ignored"], 2)
        code, _, err = run("check.py", d, "--ignore", os.path.join(d, "nope.txt"))
        self.assertEqual(code, 1)
        self.assertIn("--ignore", err)
        self.assertNotIn("Traceback", err)

    def test_only_with_spaces(self):
        self.assertEqual(run("check.py", fx("instagram-old.zip"), "--only", "fans, mutuals")[0], 0)

    def test_folder_with_two_exports_warns(self):
        d = tempfile.mkdtemp()
        shutil.copy(fx("instagram-old.zip"), d)
        shutil.copy(fx("instagram-new.zip"), d)
        exp = fbkit.load([d])["instagram"]
        self.assertTrue(any("holds 2 exports" in w for w in exp.warnings))

    def test_xlsx_sheet_name_with_apostrophe(self):
        d = tempfile.mkdtemp()
        out = os.path.join(d, "l.xlsx")
        self.assertEqual(run("check.py", fx("instagram-old.zip"), "-o", out)[0], 0)
        wb = zipfile.ZipFile(out).read("xl/workbook.xml").decode()
        self.assertIn("'Don''t follow you back'!", wb)

    def test_empty_lists_and_null_tiktok(self):
        d = tempfile.mkdtemp()
        p = _write(d, "user_data_tiktok.json", {"Activity": {"Follower List": {"FansList": None},
                                                             "Following List": {"Following": None}}})
        code, out, err = run("check.py", p)
        self.assertEqual(code, 1)
        self.assertIn("empty", err)

    def test_missing_part_and_at_sign(self):
        d = tempfile.mkdtemp()
        _write(d, "connections/followers_and_following/followers_1.json", [_ig_entry("a")])
        _write(d, "connections/followers_and_following/followers_3.json",
               [{"string_list_data": [{"value": "@bob_travel"}]}])
        _write(d, "connections/followers_and_following/following.json", {"relationships_following": [_ig_entry("a")]})
        exp = fbkit.load([d])["instagram"]
        self.assertIn("bob_travel", exp.get("followers"))
        self.assertTrue(any("followers_2" in w for w in exp.warnings))

    def test_refollowed_not_in_unfollowed(self):
        d = tempfile.mkdtemp()
        base = os.path.join(d, "connections", "followers_and_following")
        _write(base, "followers_1.json", [_ig_entry("a")])
        _write(base, "following.json", {"relationships_following": [_ig_entry("a"), _ig_entry("z")]})
        _write(base, "recently_unfollowed_profiles.json", {"relationships_unfollowed_users": [_ig_entry("z"), _ig_entry("y")]})
        res = check.analyze(fbkit.load([d])["instagram"])
        self.assertEqual([a.username for a in res["unfollowed"]], ["y"])

    def test_runs_isolated(self):
        p = subprocess.run([sys.executable, "-I", os.path.join(SCRIPTS, "check.py"), fx("instagram-old.zip")],
                           capture_output=True, text=True, cwd=tempfile.gettempdir())
        self.assertEqual(p.returncode, 0, p.stderr)


class TestLostFileNames(unittest.TestCase):
    def test_lists_recognised_by_content(self):
        d = tempfile.mkdtemp()
        a = _write(d, "file-abc123.json", [_ig_entry("a"), _ig_entry("b")])
        b = _write(d, "file-def456.json", {"relationships_following": [_ig_entry("a"), _ig_entry("c")]})
        exp = fbkit.load([a, b])["instagram"]
        self.assertEqual([x.username for x in check.analyze(exp)["not-following-back"]], ["c"])


class TestFindExport(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)

    def put(self, src, name, age=0):
        dst = os.path.join(self.d, name)
        shutil.copy(fx(src), dst)
        t = time.time() - age
        os.utime(dst, (t, t))
        return dst

    def test_finds_newest_and_platform(self):
        old = self.put("instagram-old.zip", "instagram-me-2026-11-01-aaa.zip", age=86400 * 30)
        new = self.put("instagram-new.zip", "instagram-me-2026-12-21-bbb.zip", age=60)
        self.put("tiktok-txt.zip", "TikTok_Data_1700000000.zip", age=30)
        with open(os.path.join(self.d, "holiday.zip"), "wb") as f:
            f.write(b"not a zip")
        code, out, err = run("find_export.py", self.d, "--newest", "--platform", "instagram")
        self.assertEqual(code, 0, err)
        self.assertEqual(out.strip(), new)
        code, out, _ = run("find_export.py", self.d, "--json")
        rows = json.loads(out)["exports"]
        self.assertEqual([r["platforms"] for r in rows], [["tiktok"], ["instagram"], ["instagram", "threads"]])
        self.assertIn(old, [r["path"] for r in rows])
        code, out, _ = run("find_export.py", self.d, "--newest", "--platform", "instagram", "--since-hours", "1")
        self.assertEqual(out.strip(), new)

    def test_still_downloading_and_empty(self):
        with open(os.path.join(self.d, "instagram-me-2026-12-21-x.zip.crdownload"), "wb") as f:
            f.write(b"partial")
        code, out, err = run("find_export.py", self.d, "--newest")
        self.assertEqual(code, 1)
        self.assertIn("still in progress", err)
        code, out, _ = run("find_export.py", self.d)
        self.assertIn("still downloading", out)

    def test_ignores_unrelated_zip_and_reports_none(self):
        z = os.path.join(self.d, "photos.zip")
        with zipfile.ZipFile(z, "w") as zf:
            zf.writestr("a.txt", "hi")
        code, out, err = run("find_export.py", self.d, "--newest")
        self.assertEqual(code, 1)
        self.assertIn("No follower export found", err)
        code, out, _ = run("find_export.py", self.d)
        self.assertIn("None yet", out)

    def test_loose_list_file_and_bad_folder(self):
        self.put("not-an-export.json", "notes.json")
        p = os.path.join(self.d, "followers_1.json")
        with open(p, "w") as f:
            f.write("[]")
        code, out, _ = run("find_export.py", self.d, "--newest")
        self.assertEqual(out.strip(), p)
        code, _, err = run("find_export.py", os.path.join(self.d, "nope"))
        self.assertEqual(code, 1)
        self.assertIn("Not a folder", err)

    def test_skill_docs_never_ask_for_password(self):
        skill = os.path.join(os.path.dirname(SCRIPTS), "SKILL.md")
        txt = open(skill, encoding="utf-8").read()
        self.assertIn("references/browser-collect.md", txt)
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(SCRIPTS), "references", "browser-collect.md")))
        self.assertNotRegex(txt.lower(), r"(enter|give me|send me|type in) your password")


if __name__ == "__main__":
    unittest.main()
