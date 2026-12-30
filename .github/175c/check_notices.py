#!/usr/bin/env python3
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
"""Every upstream file changed here says so.

    .github/175c/check_notices.py [UPSTREAM]

Apache-2.0, section 4(b): a modified file carries a notice that it was
changed. Compares the checkout with the upstream commit it last merged
(.github/175c/upstream, updated at each merge; fetched if it isn't here), which
has to be in this branch's history and the one CHANGES.md names: each file
changed since has the notice near its top, and each changed or added is
listed in .github/CHANGES.md. Exit 1 with what's missing.
"""
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
URL = "https://github.com/meta/muse-gadget-sdk.git"
NOTICE = "Modified for muse-gadget-waveshare-175c"
# A third party's license text, with only the list of the files it covers
# extended: a notice of ours has no place in it. CHANGES.md says what changed.
EXEMPT = {"esp32/components/muse/fonts/LICENSE-noto-cjk.txt"}


def git(*args: str, check: bool = True) -> str:
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=False)
    if check and r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.strip()}")
    return r.stdout if r.returncode == 0 else ""


def main() -> int:
    upstream = sys.argv[1] if len(sys.argv) > 1 else (ROOT / ".github/175c/upstream").read_text().strip()
    if not git("cat-file", "-t", upstream, check=False):
        git("fetch", "--quiet", "--depth=1", "--no-tags", URL, upstream)
    listed = (ROOT / ".github/CHANGES.md").read_text(encoding="utf-8")
    # A wrong commit here would hide changes: with one of our own, nothing differs.
    if git("rev-parse", "--is-shallow-repository").strip() == "true":
        sys.exit("check_notices: this clone is shallow; fetch its history first (git fetch --unshallow)")
    if subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", upstream, "HEAD"], check=False).returncode:
        sys.exit(f"check_notices: {upstream} (.github/175c/upstream) isn't in this branch's history")
    named = re.search(r"^Based on .* at `([0-9a-f]{7,40})`", listed, re.M)
    if not named or not upstream.startswith(named[1]):
        sys.exit(f"check_notices: CHANGES.md says it's based on {named[1] if named else 'nothing'}, not {upstream[:8]}")
    missing = []
    changed = 0
    for line in git("diff", "--no-renames", "--name-status", upstream, "HEAD").splitlines():
        state, path = line.split("\t", 1)
        changed += 1
        if f"`{path}`" not in listed:
            missing.append(f"{path}: not in .github/CHANGES.md")
        if state != "M" or path in EXEMPT:
            continue
        head = (ROOT / path).read_text(encoding="utf-8", errors="replace")[:2000]
        if NOTICE not in head:
            missing.append(f"{path}: changed, with no notice at its top ({NOTICE} ...)")
    print("\n".join(missing) or f"check_notices: {changed} files differ from upstream {upstream[:8]}, all noted")
    return bool(missing)


if __name__ == "__main__":
    sys.exit(main())
