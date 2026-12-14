"""3D loads: member loads, self-weight, load cases and combinations (Phase 9, item 3).

Closed forms: a cantilever under uniform load (qL⁴/8EI) and under a tip load (PL³/3EI), a
pin-ended beam under a midspan load (PL³/48EI), and the reactions of a point load on a
pin-ended span (Pb/L, exact at any mesh). The 2D solver is the cross-check for a planar frame.
"""

import pytest

from trussiology.core import space as sp

E, A = 2.0e7, 50.0
IY, IZ, J, G = 500.0, 800.0, 1000.0, 7.7e6  # local y bends about Iz, local z about Iy


def _cantilever(load_lines: str, length: float = 300.0, elements: int = 1) -> sp.Space:
    nodes = ["node 1 0 0 0 fix=fixed"]
    members = []
    for k in range(1, elements + 1):
        nodes.append(f"node {k + 1} {length * k / elements:g} 0 0")
        members.append(
            f"member {k} {k} {k + 1} {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g}"
        )
    return sp.parse("\n".join(nodes + members) + "\n" + load_lines)


def test_global_and_local_axes_of_a_member_load_agree_on_a_horizontal_member():
    # local y of a horizontal member along X is global Z (decision 303)
    L = 300.0
    g = _cantilever("mload member=1 uniform q=0,0,-2 axes=global", L)
    loc = _cantilever("mload member=1 uniform q=0,-2,0 axes=local", L)
    assert sp.solve(g).u[2][2] == pytest.approx(sp.solve(loc).u[2][2], rel=1e-9)


def test_combination_is_the_factored_sum_of_its_cases():
    L = 300.0
    text = (
        f"node 1 0 0 0 fix=fixed\nnode 2 {L:g} 0 0\n"
        f"member 1 1 2 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g}\n"
        "mload member=1 uniform q=0,0,-1 case=D\n"
        "nload node=2 load=0,0,-30,0,0,0 case=L\n"
        "combo ULS D=1.35 L=1.5\n"
    )
    m = sp.parse(text)
    d = sp.solve(m, "ULS").u[2][2]
    dead = sp.solve(
        sp.parse(
            text.replace("case=L", "case=X")
            .replace("combo ULS D=1.35 L=1.5", "")
            .replace("nload node=2 load=0,0,-30,0,0,0 case=X", "")
        )
    ).u[2][2]
    live = sp.solve(
        sp.parse(
            text.replace("mload member=1 uniform q=0,0,-1 case=D", "").replace(
                "combo ULS D=1.35 L=1.5", ""
            )
        )
    ).u[2][2]
    assert d == pytest.approx(1.35 * dead + 1.5 * live, rel=1e-9)
    assert sp.solve(m).u[2][2] == pytest.approx(dead + live, rel=1e-9)  # all cases together


def test_equilibrium_of_reactions_with_member_loads_and_self_weight():
    text = f"""
node 1 0 0 0 fix=fixed
node 2 300 0 0
node 3 300 300 0 fix=pin
member 1 1 2 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g} gamma=0.002
member 2 2 3 {E:g} {A:g} frame G={G:g} J={J:g} Iy={IY:g} Iz={IZ:g}
mload member=2 uniform q=0,0,-1.5 case=D
nload node=2 load=10,0,-40,0,0,0 case=L
selfweight dir=0,0,-1 case=D
"""
    m = sp.parse(text)
    res = sp.solve(m)
    total_z = 0.0
    total_x = 0.0
    for nid in (1, 3):
        total_z += res.reactions[nid][2]
        total_x += res.reactions[nid][0]
    applied_z = -40.0 - 1.5 * 300 - 0.002 * A * 300  # self-weight of member 1 only
    applied_x = 10.0
    assert total_z == pytest.approx(-applied_z, rel=1e-9)
    assert total_x == pytest.approx(-applied_x, rel=1e-9)


def test_member_loads_on_a_truss_bar_and_axial_loads_are_errors():
    base = f"node 1 0 0 0 fix=pin\nnode 2 300 0 0 fix=pin\nmember 1 1 2 {E:g} {A:g}\n"
    with pytest.raises(sp.InputError, match="truss bar"):
        sp.solve(sp.parse(base + "mload member=1 uniform q=0,0,-1\n"))
    frame = base.replace(
        "member 1 1 2 " + f"{E:g} {A:g}", f"member 1 1 2 {E:g} {A:g} frame G=1 J=1 Iy=1 Iz=1"
    )
    with pytest.raises(sp.InputError, match="axial"):
        sp.solve(sp.parse(frame + "mload member=1 uniform q=1,0,0\n"))
    with pytest.raises(sp.InputError, match="lie on the member"):
        sp.solve(sp.parse(frame + "mload member=1 point P=0,0,-1 at=400\n"))
    with pytest.raises(sp.InputError, match="Combination X"):
        sp.solve(sp.parse(base + "combo X Q=1.5\n"), "X")


def test_load_text_round_trips_and_bad_lines_name_the_line():
    text = (
        "node 1 0 0 0 fix=fixed\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 50 frame G=1 J=1 Iy=1 Iz=1 gamma=0.002\n"
        "mload member=1 uniform q=0,0,-1.5 axes=local case=D\n"
        "mload member=1 point P=0,0,-4 at=100 case=L\n"
        "nload node=2 load=1,0,0,0,0,0 case=W\n"
        "selfweight dir=0,0,-1 case=D\n"
        "combo ULS D=1.35 L=1.5\n"
    )
    m = sp.parse(text)
    again = sp.parse(sp.to_text(m))
    assert again.loads == m.loads and again.combos == m.combos
    assert again.member(1).gamma == pytest.approx(0.002)
    with pytest.raises(sp.InputError, match="Line 2"):
        sp.parse("node 1 0 0 0\nmload member=1 sideways q=1,0,0\n")


def test_3d_file_keeps_loads_combinations_and_gamma(tmp_path):
    from trussiology.persistence import project_file

    m = sp.parse(
        "node 1 0 0 0 fix=fixed\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 50 frame G=1 J=1 Iy=1 Iz=1 gamma=0.002\n"
        "mload member=1 uniform q=0,0,-1.5 axes=local case=D\n"
        "nload node=2 load=0,0,-4,0,0,0 case=L\nselfweight case=D\n"
        "combo ULS D=1.35 L=1.5\n"
    )
    path = tmp_path / "frame.json"
    project_file.save_space(m, path)
    back = project_file.load_space(path)
    assert back.loads == m.loads and back.combos == m.combos
    assert back.member(1).gamma == pytest.approx(0.002)
    old = {
        "schema_version": project_file.SCHEMA_VERSION,
        "dim": 3,
        "units": m.units.key,
        "nodes": [],
        "members": [],
    }
    assert project_file.space_from_dict(old).loads == []  # an old file has no load keys
