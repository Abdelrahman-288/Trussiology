"""Design groups: one section per group in auto-size, the group summary, and the project file
keys (optional, so old files open unchanged)."""

import pytest

from trussiology.core.design import auto_size
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.reporting import group_list, report_text
from trussiology.core.sections import SECTIONS, section_in
from trussiology.core.solver import solve
from trussiology.core.templates import make
from trussiology.core.units import KN_M
from trussiology.persistence.project_file import ProjectFileError, from_dict, to_dict


def pratt() -> Truss:
    t = Truss(units=KN_M)
    make("Pratt", 12.0, 2.0, 6, 2.1e8, 1e-3, t)
    t.allowable, t.unit_weight = 2.35e5, 78.5
    for n in t.nodes:
        if n.y > 0:
            n.Fy = -20.0
    return t


def test_a_group_gets_one_section_that_passes_every_member():
    t = pratt()
    for m in t.members:
        m.group = "Bars"
    choice, failing = auto_size(t)
    assert not failing
    assert len(set(choice.values())) == 1  # one section for the group
    name = next(iter(choice.values()))
    for m in t.members:
        m.A, m.I = section_in(name, t.units)
    r = solve(t)
    assert max(r.check_ratio(k) for k in r.P) <= 1.0
    # one size down, the group fails on at least one of its members
    lighter = sorted(SECTIONS, key=lambda n: SECTIONS[n][0])
    assert lighter.index(name) > 0, "the group needs a section lighter than its pick"
    smaller = lighter[lighter.index(name) - 1]
    for m in t.members:
        m.A, m.I = section_in(smaller, t.units)
    assert max(solve(t).check_ratio(k) for k in r.P) > 1.0


def test_members_outside_a_group_are_still_sized_one_by_one():
    t = pratt()
    t.members[0].group = "Chord"
    choice, failing = auto_size(t)
    assert not failing and len(choice) == len(t.members)
    alone = auto_size(pratt())[0]
    assert choice[t.members[1].id] == alone[t.members[1].id]


def test_group_summary_and_report_block():
    t = pratt()
    t.groups = ["Top chord", "Empty"]
    for m in t.members[:2]:
        m.group = "Top chord"
    rows = group_list(t)
    assert rows[0][:2] == ["Top chord", "2"] and rows[1][:2] == ["Empty", "0"]
    assert rows[1][2] == "—"  # a group without elements has no section
    assert rows[0][4] != "—"  # weight, because a unit weight is set
    t.members[0].A, t.members[0].I = section_in("Round bar Ø20", t.units)
    assert group_list(t)[0][2] == "mixed"  # one member changed, the other is still "Custom"
    result = solve(pratt())
    assert "DESIGN GROUPS" not in report_text(pratt(), result)
    assert "DESIGN GROUPS" in report_text(t, result)


def test_group_keys_round_trip_and_old_files_open():
    t = pratt()
    t.groups = ["Top chord"]
    t.members[0].group = "Top chord"
    back = from_dict(to_dict(t))
    assert back.groups == ["Top chord"] and back.members[0].group == "Top chord"
    assert back.members[1].group == ""
    plain = to_dict(pratt())
    assert "groups" not in plain and all("group" not in m for m in plain["members"])
    assert from_dict(plain).groups == []


@pytest.mark.parametrize("groups", [[1], "Top chord"])
def test_groups_must_be_a_list_of_names(groups):
    data = to_dict(pratt())
    data["groups"] = groups
    with pytest.raises(ProjectFileError, match="list of group names"):
        from_dict(data)


def test_member_group_must_be_text():
    data = to_dict(pratt())
    data["members"][0]["group"] = 3
    with pytest.raises(ProjectFileError, match="must be text"):
        from_dict(data)


def test_unused_names_keep_their_place_in_the_summary():
    t = Truss(units=KN_M, nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 1, 0)],
              members=[Member(1, 1, 2, 2.1e8, 1e-3, group="Strut")])
    assert [r[0] for r in group_list(t)] == ["Strut"]
