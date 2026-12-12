"""Run every test and write docs/verification.md: each feature, its tests and the result.

    .venv\\Scripts\\python scripts\\verify_features.py
"""

from __future__ import annotations

import datetime
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.feature_map import FEATURES  # noqa: E402

MANUAL = ROOT / "docs" / "manual-checks.md"
CROSS = ROOT / "docs" / "cross-check.md"
SOURCES = ROOT / "docs" / "benchmark-sources.md"


def run_tests() -> dict[str, str]:
    """Test id ("file::function") -> "pass" / "fail" / "skip"; parametrised cases merged."""
    xml = Path(tempfile.mkdtemp()) / "junit.xml"
    subprocess.run([sys.executable, "-m", "pytest", "-q", f"--junitxml={xml}"], cwd=ROOT,
                   check=False)
    out: dict[str, str] = {}
    for case in ET.parse(xml).getroot().iter("testcase"):
        file = case.get("classname", "").replace(".", "/")
        file = file.removeprefix("tests/") + ".py"
        func = case.get("name", "").split("[")[0]
        state = ("fail" if case.find("failure") is not None or case.find("error") is not None
                 else "skip" if case.find("skipped") is not None else "pass")
        key = f"{file}::{func}"
        if out.get(key) != "fail":
            out[key] = state if out.get(key) in (None, "pass") else out[key]
    return out


def main() -> int:
    results = run_tests()
    total = len(results)
    failed = [k for k, v in results.items() if v != "pass"]
    lines = [
        "# Verification",
        "",
        f"Run on {datetime.date.today():%d %B %Y} by `scripts/verify_features.py`: "
        f"{total} tests, {total - len(failed)} passed"
        + (f", **{len(failed)} not passed**" if failed else "") + ".",
        "",
        "Each feature lists the tests that check its *results* (not only that it opens). "
        "The map is `tests/feature_map.py`; a test fails if a feature points at a test "
        "that does not exist.",
        "",
        "| # | Area | Feature | Tests | Result |",
        "|---|---|---|---|---|",
    ]
    proven = 0
    for k, (area, feature, ids) in enumerate(FEATURES, start=1):
        states = [results.get(i, "missing") for i in ids]
        if not ids:
            verdict = "checked by hand (below)"
        elif all(s == "pass" for s in states):
            verdict, proven = "pass", proven + 1
        else:
            verdict = "**FAIL**"
        names = ", ".join(f"`{i.split('::')[1]}`" for i in ids) or "—"
        lines.append(f"| {k} | {area} | {feature} | {names} | {verdict} |")
    lines[2] += f" {proven} of {len(FEATURES)} features proven by passing tests."
    if SOURCES.exists():
        lines += ["", SOURCES.read_text(encoding="utf-8")]
    if CROSS.exists():
        lines += ["", "## Independent program: anaStruct", "",
                  "The same trusses solved by anaStruct 1.7.1 "
                  "(https://github.com/ritchie46/anaStruct), an independent open-source "
                  "structural analysis program, with `scripts/cross_check.py`. Differences "
                  "are relative to the largest value.", "", CROSS.read_text(encoding="utf-8")]
    if MANUAL.exists():
        lines += ["", MANUAL.read_text(encoding="utf-8")]
    (ROOT / "docs" / "verification.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[:3]))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
