import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "skills", "not-following-back", "scripts")
sys.path.insert(0, SCRIPTS)


def run(script, *args, env=None):
    p = subprocess.run([sys.executable, os.path.join(SCRIPTS, script), *args], capture_output=True, text=True,
                       encoding="utf-8", env=dict(os.environ, **(env or {})))
    return p.returncode, p.stdout, p.stderr


def followers(*names):
    return [{"title": "", "string_list_data": [{"href": f"https://www.instagram.com/{n}", "value": n, "timestamp": 1700000000}]}
            for n in names]


class MissingList(unittest.TestCase):
    def test_no_followers_list_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            sub = os.path.join(d, "connections", "followers_and_following")
            os.makedirs(sub)
            with open(os.path.join(sub, "following.json"), "w") as f:
                json.dump({"relationships_following": followers("a.b", "c_d")}, f)
            code, out, err = run("check.py", d)
            self.assertEqual((1, ""), (code, out))
            self.assertIn("No followers list", err)
            self.assertEqual(0, run("check.py", d, "--only", "pending,unfollowed")[0])
            with open(os.path.join(sub, "followers_1.json"), "w") as f:
                json.dump(followers("a.b"), f)
            code, out, err = run("check.py", d)
            self.assertEqual(0, code, err)
            self.assertIn("c_d", out)


class WindowsOutput(unittest.TestCase):
    def test_every_script_prints_utf8(self):
        """A Windows pipe is cp1252 by default: one emoji used to crash the report."""
        for name in os.listdir(SCRIPTS):
            if name.endswith(".py"):
                with open(os.path.join(SCRIPTS, name), encoding="utf-8") as f:
                    text = f.read()
                if "\nif __name__ == \"__main__\":" in text:
                    self.assertIn("reconfigure(encoding", text, name)


if __name__ == "__main__":
    unittest.main()
