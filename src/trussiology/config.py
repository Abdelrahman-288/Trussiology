"""App data folder and logging. Logs go to %APPDATA%\\Trussiology\\logs."""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from pathlib import Path


def app_dir() -> Path:
    base = os.environ.get("APPDATA") or str(Path.home())
    return Path(base) / "Trussiology"


def log_file() -> Path:
    return app_dir() / "logs" / "trussiology.log"


def setup_logging() -> None:
    log_file().parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(log_file(), maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    root.addHandler(handler)


def recovery_file() -> Path:
    """Unsaved work, written every minute; deleted after a save or a clean exit."""
    return app_dir() / "recovery" / "unsaved.truss"


def recovery_meta() -> Path:
    return app_dir() / "recovery" / "unsaved.json"


def _recent_store() -> Path:
    return app_dir() / "recent.json"


def recent_files(limit: int = 8) -> list[str]:
    """Most recent first; files that no longer exist are dropped."""
    import json

    try:
        items = json.loads(_recent_store().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(items, list):
        return []
    return [p for p in items if isinstance(p, str) and Path(p).is_file()][:limit]


def add_recent(path: str | Path, limit: int = 8) -> None:
    import json

    p = str(Path(path).resolve())
    items = [p] + [x for x in recent_files(limit) if x != p]
    try:
        _recent_store().parent.mkdir(parents=True, exist_ok=True)
        _recent_store().write_text(json.dumps(items[:limit], indent=1), encoding="utf-8")
    except OSError:
        pass  # a recent-files list is a convenience; never fail a save or open over it
