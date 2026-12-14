"""Expected and computed values of the benchmark tests, for scripts/make_verification_manual.py.

A benchmark test takes the `bench` fixture and calls `bench.check(...)` for each value it
compares, so the manual is written from the same numbers the test asserts.
"""

from __future__ import annotations

from dataclasses import dataclass

import pytest


@dataclass(frozen=True)
class Row:
    quantity: str
    unit: str
    expected: float
    computed: float
    rel: float
    abs_tol: float
    kind: str  # "=" (equal within tolerance) or "≤" (computed must not exceed the limit)


RESULTS: dict[str, list[Row]] = {}  # test node id -> rows, filled while the tests run


class Bench:
    def __init__(self, nodeid: str) -> None:
        self.rows = RESULTS.setdefault(nodeid, [])

    def check(self, quantity: str, expected: float, computed: float, unit: str = "",
              rel: float = 1e-6, abs_tol: float = 1e-12) -> None:
        self.rows.append(Row(quantity, unit, float(expected), float(computed), rel, abs_tol, "="))
        assert computed == pytest.approx(expected, rel=rel, abs=abs_tol), quantity

    def limit(self, quantity: str, limit: float, computed: float, unit: str = "") -> None:
        self.rows.append(Row(quantity, unit, float(limit), float(computed), 0.0, 0.0, "≤"))
        assert computed <= limit, quantity
