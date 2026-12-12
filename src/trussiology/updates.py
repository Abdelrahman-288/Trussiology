"""Opt-in update check: the only network call the app makes.

Off by default (More → Check for updates). When on, it reads one small text file from the
latest GitHub release and offers the download page if that version is newer. It never
downloads or installs anything, sends no user data, and fails silently.
"""

from __future__ import annotations

import logging
import re
import urllib.request

VERSION_URL = "https://github.com/Abdelrahman-288/Trussiology/releases/latest/download/version.txt"
RELEASES_PAGE = "https://github.com/Abdelrahman-288/Trussiology/releases/latest"
TIMEOUT_S = 5.0
USER_AGENT = "Trussiology-update-check"  # generic: no name, no machine details

log = logging.getLogger(__name__)


def parse(text: str | None) -> tuple[int, ...] | None:
    """'1.3.0' -> (1, 3, 0); anything else (an error page, a long text) is None."""
    s = (text or "").strip()
    if not re.fullmatch(r"\d{1,4}(\.\d{1,4}){0,3}", s):
        return None
    return tuple(int(x) for x in s.split("."))


def fetch_latest(url: str = VERSION_URL) -> str | None:
    """The text of the release's version file, or None when it cannot be read."""
    try:
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as response:
            return response.read(64).decode("ascii", "replace")
    except (OSError, ValueError) as exc:  # offline, timeout, 404: the check just says nothing
        log.info("Update check skipped: %s", exc)
        return None


def newer_version(latest_text: str | None, current: str) -> str | None:
    """The latest version if it is newer than `current`, else None."""
    latest, now = parse(latest_text), parse(current)
    if latest is not None and now is not None and latest > now:
        return ".".join(map(str, latest))
    return None
