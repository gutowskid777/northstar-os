#!/usr/bin/env python3
"""selftest.py: is the knowledge brain healthy? Free, no model, changes nothing.

Checks: the tree folders exist; INDEX.md is within 80 lines; every line in the tree that starts with "- " ends with a
[source date] tag; no line holds something that looks like a card number, ID number or token; no line matches a
held-back rule; _raw/ is ignored by git. Prints PASS or FAIL per check and exits 1 on any FAIL.

Usage: python3 packs/footprint/tools/selftest.py
"""
import re
import subprocess
import sys

from common import KNOW, ROOT, TREE_FOLDERS
from privacy import CARD_RX, SSN_RX, TOKEN_RX, Filter, _luhn

TAG_RX = re.compile(r"\[[^\]]*\d{4}-\d{2}(?:-\d{2})?\]$")


def tree_lines():
    for folder in TREE_FOLDERS:
        for p in sorted((KNOW / folder).glob("*.md")):
            if p.name.startswith("_"):
                continue
            for i, l in enumerate(p.read_text(encoding="utf-8").splitlines(), 1):
                if l.startswith("- "):
                    yield p, i, l


def main():
    results = []

    def check(name, ok, detail=""):
        results.append(ok)
        print(("PASS" if ok else "FAIL") + f"  {name}" + (f": {detail}" if detail and not ok else ""))

    check("tree folders exist", all((KNOW / f).is_dir() for f in TREE_FOLDERS),
          ", ".join(f for f in TREE_FOLDERS if not (KNOW / f).is_dir()))
    idx = KNOW / "INDEX.md"
    n = len(idx.read_text(encoding="utf-8").splitlines()) if idx.exists() else 0
    check("INDEX.md exists and is 80 lines or fewer", idx.exists() and n <= 80, f"{n} lines")
    lines = list(tree_lines())
    untagged = [f"{p.name}:{i}" for p, i, l in lines if not TAG_RX.search(l)]
    check("every line carries its [source date]", not untagged, ", ".join(untagged[:5]))

    def secret(l):
        if SSN_RX.search(l) or TOKEN_RX.search(l):
            return True
        return any(13 <= len(re.sub(r"\D", "", m.group(0))) <= 19 and _luhn(re.sub(r"\D", "", m.group(0)))
                   for m in CARD_RX.finditer(l))

    leaks = [f"{p.name}:{i}" for p, i, l in lines if secret(l)]
    check("no secrets in the tree", not leaks, ", ".join(leaks[:5]))
    filt = Filter(model_check=False)
    held = [f"{p.name}:{i}" for p, i, l in lines if filt.reason(l) and "(doubtful" not in filt.reason(l)]
    check("no held-back topic in the tree", not held, ", ".join(held[:5]))
    try:
        r = subprocess.run(["git", "-C", str(ROOT), "check-ignore", "-q", str(KNOW / "_raw" / "x.txt")],
                           capture_output=True, timeout=10)
        ignored = r.returncode == 0
        check("_raw/ is ignored by git", ignored, "add _raw/ to brain/knowledge/.gitignore")
    except (OSError, subprocess.SubprocessError):
        print("SKIP  _raw/ is ignored by git: git is not available")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
