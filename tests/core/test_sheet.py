"""Problem sheets: a PDF made like a course sheet (title, problems, parts, answers and a
figure per problem) is split back into problems with their figures and answers."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

from trussiology.core.sheet import question_kinds, read_sheet  # noqa: E402

PAGE1 = """FEA - Sheet 4: Plane Truss
Problem 1. For a two-dimensional truss shown in the figure, determine displacements
of the nodes and normal stresses developed in the members using the direct stiffness
method. Use E = 30 x 10^6 N/cm2 and the diameter is 0.25 cm.
(Ans. {0, 1.14, -0.27} x 10^-3 cm, 1500, 0, -900 N/cm2)
Problem 2. The truss shown supports force F at Node 2.
a. Compute the transformation matrix for Elements 1 and 2.
b. Assemble the element stiffness matrices to the structural matrix equation.
c. Compute stress in the Element 1. Is it tensile or compressive?
(Ans. 1.41 F/A, tensile)"""

PAGE2 = """Problem 3. The space truss shown has four members. All joints are ball-joint.
Determine the displacement components of Node 5 and the force in each member.
(Ans. {-0.00554, -0.197, 0.02219} m, -5.54, -9.97, -11.1, 24.5 kN)"""


def _sheet(path: Path) -> None:
    matplotlib.rcParams["pdf.fonttype"] = 42  # real text, as a word processor writes it
    with PdfPages(path) as pdf:
        shade = 40
        for text, figures in ((PAGE1, 2), (PAGE2, 1)):
            fig = plt.figure(figsize=(8.27, 11.69))
            fig.text(0.05, 0.95, text, va="top", fontsize=9, family="DejaVu Sans")
            for k in range(figures):
                ax = fig.add_axes((0.3, 0.1 + 0.3 * k, 0.3, 0.2))
                shade += 60  # each figure differs (identical images count once)
                ax.imshow(np.full((40, 60, 3), shade, dtype=np.uint8))
                ax.axis("off")
            pdf.savefig(fig)
            plt.close(fig)


def test_a_sheet_splits_into_problems_with_answers_and_figures(tmp_path: Path) -> None:
    path = tmp_path / "sheet.pdf"
    _sheet(path)
    sheet = read_sheet(path)
    assert sheet.title.startswith("FEA - Sheet 4")
    assert [p.number for p in sheet.problems] == [1, 2, 3]
    p1, p2, p3 = sheet.problems
    assert p1.answer.startswith("{0, 1.14, -0.27}") and p1.answer.endswith("N/cm2")
    assert p2.answer == "1.41 F/A, tensile"
    assert [k for k, _t in p2.parts] == ["a", "b", "c"]
    assert len(p1.figures) == 1 and len(p2.figures) == 1 and len(p3.figures) == 1
    assert all(f.startswith(b"\x89PNG") for p in sheet.problems for f in p.figures)
    assert not p1.space and p3.space


def test_question_kinds_follow_the_wording() -> None:
    assert question_kinds("Compute the transformation matrix. Assemble the structural "
                          "matrix equation. Compute stress in Element 1.") == [
        "transformation", "assembly", "stresses"]
    assert question_kinds("Find the determinant of [K]. Does [K] have an inverse?") == [
        "determinant"]
    assert "given displacements" in question_kinds(
        "It is determined after solving the final equations that the displacement "
        "components of the node 1 are u = 1.5. Compute the applied load F.")


def _triangle(diagonal: bool = True):
    from trussiology.api import add_member, add_node, new_truss

    t = new_truss(units="N·m")
    a = add_node(t, 0, 0, "normal")
    b = add_node(t, 4, 0, "roller_y")
    c = add_node(t, 4, 3, Fx=1000.0)
    d = add_node(t, 0, 3) if not diagonal else None
    add_member(t, a, b, E=2e11, A=1e-4)
    add_member(t, b, c, E=2e11, A=1e-4)
    if diagonal:
        add_member(t, a, c, E=2e11, A=1e-4)
    else:
        add_member(t, c, d, E=2e11, A=1e-4)
        add_member(t, d, a, E=2e11, A=1e-4)
    return t


def test_det_k_tells_a_stable_truss_from_a_mechanism() -> None:
    from trussiology.core.sheet_rules import determinant

    det_all, det_ff, text = determinant(_triangle())
    assert abs(det_all) < 1e-9 * abs(det_ff) and "has an inverse" in text
    _a, det_ff, text = determinant(_triangle(diagonal=False))  # a square without a diagonal
    assert "NO inverse" in text


def test_given_displacements_give_back_the_loads() -> None:
    """Closed form: one bar, u = PL/EA, so F = EA·u/L; and a full round trip on a truss."""
    from trussiology.api import add_member, add_node, new_truss
    from trussiology.core.sheet_rules import loads_from_displacements
    from trussiology.core.solver import solve

    loaded, _text = loads_from_displacements(_triangle(), solve(_triangle()).u)
    assert abs(loaded.node(3).Fx - 1000.0) < 1e-6 and abs(loaded.node(3).Fy) < 1e-6
    bar = new_truss(units="N·m")
    add_node(bar, 0, 0, "normal")
    add_node(bar, 2, 0, "roller_y")  # free to move along x
    add_member(bar, 1, 2, E=2e11, A=1e-4)
    loaded, text = loads_from_displacements(bar, {2: (1e-4, 0.0)})
    assert abs(loaded.node(2).Fx - 2e11 * 1e-4 * 1e-4 / 2) < 1e-6 and "F = K·U" in text


def test_an_ai_draft_becomes_a_truss_without_repairs() -> None:
    import pytest

    from trussiology.core.results import SolveError
    from trussiology.core.sheet_rules import truss_from_draft

    data = {"units": "N·cm", "E": 3e7, "A": 0.049, "notes": "", "nodes": [
        {"id": 1, "x": 0, "y": 0, "support": "normal", "Fx": 0, "Fy": 0},
        {"id": 2, "x": 12, "y": 0, "support": "roller_y", "Fx": 0, "Fy": 0},
        {"id": 3, "x": 12, "y": 9, "support": "free", "Fx": 60, "Fy": 0}],
        "members": [{"i": 1, "j": 2, "E": 3e7, "A": 0.049}, {"i": 2, "j": 3, "E": 3e7, "A": 0.049},
                    {"i": 1, "j": 3, "E": 3e7, "A": 0.049}]}
    t = truss_from_draft(data)
    assert len(t.nodes) == 3 and len(t.members) == 3 and t.node(3).Fx == 60
    data["members"].append({"i": 1, "j": 9, "E": 1, "A": 1})
    with pytest.raises(SolveError):
        truss_from_draft(data)


def test_the_sheet_answer_is_compared_number_by_number() -> None:
    from trussiology.core.sheet_rules import answer_numbers, compare

    ans = "{0, 1.14, -0.27} x 10^-3 cm, 1500, 0, -900 N/cm2"
    assert answer_numbers(ans) == [0, 1.14, -0.27, 1500, 0, -900]
    app = [0.0, 1.1385e-3, -2.7e-4, 1500.4, 1e-12, -899.0]
    assert compare(ans, app) == (6, 6)
    assert compare(ans, [0.0, 2.0e-3, -2.7e-4, 1500.4, 0.0, -899.0]) == (5, 6)


def test_joint_forces_close_into_a_polygon() -> None:
    """Method of joints: at the loaded joint of the triangle the bar forces and the 1000 N
    load sum to zero; at the pin the bars and the reaction do."""
    import math

    from trussiology.core.reporting import joint_forces
    from trussiology.core.solver import solve

    t = _triangle()
    res = solve(t)
    for nid in (1, 3):
        forces = joint_forces(t, res, nid)
        assert math.hypot(sum(f[1] for f in forces), sum(f[2] for f in forces)) < 1e-6
    load = next(f for f in joint_forces(t, res, 3) if f[0] == "Load")
    assert abs(load[1] - 1000.0) < 1e-6 and abs(load[2]) < 1e-6
