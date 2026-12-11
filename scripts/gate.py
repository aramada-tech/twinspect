"""The gate: run every test, then check every requirement row has a test (rows marked *browser* excepted).

    python scripts/gate.py          exit 0 = green
"""
import os
import re
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(REPO, "mcp-servers", "twinspect"), os.path.join(REPO, "tests")]


def tests_of(suite):
    for t in suite:
        if isinstance(t, unittest.TestSuite):
            yield from tests_of(t)
        else:
            yield t


def main() -> int:
    with open(os.path.join(REPO, "doc", "REQUIREMENTS.md"), encoding="utf-8") as f:
        text = f.read()
    rows = re.findall(r"^\| ([A-Z]+-\d+) \| v\d+ \| (\*browser\* )?", text, re.M)
    total = re.search(r"\*\*Total: (\d+) requirements\.\*\*", text)
    suite = unittest.defaultTestLoader.discover(os.path.join(REPO, "tests"), top_level_dir=os.path.join(REPO, "tests"))
    names = [t.id().rsplit(".", 1)[-1] for t in tests_of(suite)]
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    proved, browser, missing = [], [], []
    for rid, br in rows:
        tag = "test_" + rid.replace("-", "").lower() + "_"
        if any(n.startswith(tag) for n in names):
            proved.append(rid)
        elif br:
            browser.append(rid)
        else:
            missing.append(rid)
    print(f"\nRequirements: {len(rows)} rows; {len(proved)} proved by tests, {len(browser)} by the browser run, "
          f"{len(missing)} without a test{': ' + ', '.join(missing) if missing else ''}")
    ok = True
    if total and int(total.group(1)) != len(rows):
        print(f"REQUIREMENTS.md says {total.group(1)} requirements; the table has {len(rows)}.")
        ok = False
    ids = [r for r, _ in rows]
    if len(set(ids)) != len(ids):
        print("Duplicate requirement IDs.")
        ok = False
    ok = ok and result.wasSuccessful() and not missing
    print("GATE GREEN" if ok else "GATE RED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
