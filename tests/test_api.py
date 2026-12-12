"""The Python API: the examples in docs/api.md run, and the API is a thin layer over core."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from trussiology import api
from trussiology.core import solver
from trussiology.core.model import Support

ROOT = Path(__file__).resolve().parents[1]


def test_the_examples_in_the_api_docs_run() -> None:
    text = (ROOT / "docs" / "api.md").read_text(encoding="utf-8")
    blocks = re.findall(r"```python\n(.*?)```", text, re.S)
    assert len(blocks) >= 3
    ns: dict[str, object] = {}
    for code in blocks:  # the last block asserts the parametric study is sensible
        exec(compile(code, "docs/api.md", "exec"), ns)  # noqa: S102
    assert len(ns["deflections"]) == 4  # type: ignore[arg-type]


def test_build_solve_read_and_save_a_truss(tmp_path: Path) -> None:
    t = api.new_truss("Triangle", units="N·m")
    a = api.add_node(t, 0, 0, "normal")
    b = api.add_node(t, 8, 0, Support.ROLLER_Y)
    apex = api.add_node(t, 4, 2, Fy=-10_000.0)
    api.add_member(t, a, apex, E=2.0e11, A=2.0e-3)
    api.add_member(t, apex, b, E=2.0e11, A=2.0e-3)
    api.add_member(t, a, b, E=2.0e11, A=2.0e-3)
    r = api.solve(t)
    assert r.u[apex][1] < 0  # the apex goes down
    assert sum(r.R[k][1] for k in (a, b)) == pytest.approx(10_000.0)
    path = tmp_path / "triangle.truss"
    api.save(t, path)
    again = api.load(path)
    assert api.solve(again).u[apex] == pytest.approx(r.u[apex])


def test_large_switch_gives_the_same_answer_as_the_dense_solver() -> None:
    t = api.new_truss("Small", units="N·cm")
    a = api.add_node(t, 0, 0, "normal")
    b = api.add_node(t, 100, 0, "roller_y")
    c = api.add_node(t, 50, 50, Fy=-500.0)
    api.add_member(t, a, c, E=2.0e7, A=1.0)
    api.add_member(t, c, b, E=2.0e7, A=1.0)
    api.add_member(t, a, b, E=2.0e7, A=1.0)  # the roller needs a bar to hold it sideways
    dense = api.solve(t, large=False)
    sparse_r = api.solve(t, large=True)
    assert sparse_r.u[c][1] == pytest.approx(dense.u[c][1])
    assert solver.solve(t).u[c][1] == pytest.approx(dense.u[c][1])


def test_member_loads_and_frames_through_the_api() -> None:
    t = api.new_truss("Beam", units="N·m")
    a = api.add_node(t, 0, 0, "fixed")
    b = api.add_node(t, 4, 0, "fixed")
    m = api.add_member(t, a, b, E=2.0e11, A=1e-3, I=1e-5, frame_element=True)
    api.add_member_load(t, m, 1000.0)  # per unit length, down by default
    r = api.solve(t)
    assert r.u[a][1] == pytest.approx(0.0)
    assert r.R[a][1] == pytest.approx(1000.0 * 4 / 2)  # fixed-fixed: wL/2 each end
