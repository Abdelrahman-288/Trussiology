"""Entry point: python -m trussiology [project.json]."""

from __future__ import annotations

import sys


def main() -> None:
    from .config import setup_logging

    setup_logging()
    args = sys.argv[1:]
    if args[:1] == ["--self-test"]:
        from .selftest import run

        sys.exit(run(args[1]))
    from .gui.app import main as gui_main

    gui_main(args)


if __name__ == "__main__":
    main()
