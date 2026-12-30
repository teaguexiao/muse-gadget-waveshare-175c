# Copyright 2026 teaguexiao
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""check_notices.py against small repositories: a stand-in for upstream's, and a clone with changes of its own.

    python3 .github/175c/test_check_notices.py
"""
import contextlib
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("check_notices", Path(__file__).resolve().parent / "check_notices.py")
check_notices = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_notices)


class CheckNotices(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.up, self.ours = Path(tmp.name) / "up", Path(tmp.name) / "ours"
        self.git(None, "init", "-q", "-b", "main", str(self.up))
        self.commit(self.up, "a.c", "one\n")
        self.base = self.commit(self.up, "b.c", "one\n")
        self.git(None, "clone", "-q", str(self.up), str(self.ours))
        self.git(self.ours, "switch", "-q", "-c", "ours")
        self.say(self.base)
        check_notices.ROOT, check_notices.URL = self.ours, str(self.up)

    def git(self, at, *args):
        where = ["-C", str(at)] if at else []
        return subprocess.run(["git", *where, "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              check=True, capture_output=True, text=True).stdout.strip()

    def commit(self, at, name, text):
        (at / name).parent.mkdir(parents=True, exist_ok=True)
        (at / name).write_text(text)
        self.git(at, "add", "-A")
        self.git(at, "commit", "-q", "-m", name)
        return self.git(at, "rev-parse", "HEAD")

    def say(self, base):
        """The two places that name the commit."""
        self.commit(self.ours, ".github/175c/upstream", base + "\n")
        return self.commit(self.ours, ".github/CHANGES.md", f"Based on [upstream](x) at `{base[:8]}`.\n"
                           "- `a.c`\n- `.github/175c/upstream`\n- `.github/CHANGES.md`\n")

    def run_it(self):
        """What it exits with: a message or a status."""
        with contextlib.redirect_stdout(io.StringIO()) as out:
            try:
                return check_notices.main() and out.getvalue()
            except SystemExit as e:
                return str(e.code)

    def test_the_commit_last_merged(self):
        self.assertFalse(self.run_it())
        self.commit(self.up, "c.c", "newer than what was merged\n")
        self.assertFalse(self.run_it())
        self.commit(self.ours, "a.c", "ours\n")
        self.assertIn("a.c: changed, with no notice", self.run_it())
        self.commit(self.ours, "a.c", check_notices.NOTICE + "\n")
        self.assertFalse(self.run_it())
        self.commit(self.ours, "b.c", check_notices.NOTICE + "\n")
        self.assertIn("b.c: not in", self.run_it())

    def test_a_commit_of_our_own_hides_nothing(self):
        # Both places agree on it, it's in the history, and nothing but themselves differs from it.
        ours = self.commit(self.ours, "b.c", "changed and never said so\n")
        self.say(ours)
        self.assertIn(f"part at {self.base}", self.run_it())

    def test_an_older_or_a_newer_one_of_upstreams(self):
        self.say(self.git(self.ours, "rev-parse", self.base + "~1"))
        self.assertIn(f"part at {self.base}", self.run_it())
        newer = self.commit(self.up, "c.c", "one\n")
        self.say(newer)
        self.assertIn(f"part at {self.base}", self.run_it())
        self.git(self.ours, "fetch", "-q", "origin")
        self.git(self.ours, "merge", "-q", "-m", "sync", newer)
        self.assertFalse(self.run_it())

    def test_the_two_places_disagree(self):
        (self.ours / ".github/CHANGES.md").write_text("Based on [upstream](x) at `00000000`.\n")
        self.assertIn("CHANGES.md says", self.run_it())

    def test_without_upstream_or_history_it_fails(self):
        check_notices.URL = str(self.up) + "-gone"
        self.assertIn("git fetch", self.run_it())
        check_notices.URL = str(self.up)
        shallow = self.ours.parent / "shallow"
        self.git(None, "clone", "-q", "--depth", "1", "file://" + str(self.ours), str(shallow))
        check_notices.ROOT = shallow
        self.assertIn("shallow", self.run_it())


if __name__ == "__main__":
    unittest.main()
