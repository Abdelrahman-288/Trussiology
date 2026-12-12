import pytest

from trussiology.core.model import Node, Truss
from trussiology.core.table_import import ImportProblem, members_from_text, nodes_from_text


def test_nodes_from_excel_paste_with_header():
    t = Truss()
    t.nodes = [Node(1, 0, 0)]
    nodes = nodes_from_text(t, "x\ty\n10\t0\n5\t4.5e0\n")
    assert [(n.id, n.x, n.y) for n in nodes] == [(2, 10, 0), (3, 5, 4.5)]


def test_nodes_with_ids_and_csv():
    nodes = nodes_from_text(Truss(), "id,x,y\n7,0,0\n9;3;4\n")
    assert [n.id for n in nodes] == [7, 9]


def test_bad_rows_add_nothing():
    t = Truss()
    t.nodes = [Node(1, 0, 0)]
    with pytest.raises(ImportProblem, match="node 1 already exists"):
        nodes_from_text(t, "1, 2, 3")
    with pytest.raises(ImportProblem, match="Row 3"):
        nodes_from_text(t, "1 2\n3 4\noops 5")
    with pytest.raises(ImportProblem, match="No numbers"):
        nodes_from_text(t, "x y\n")


def test_members():
    t = Truss()
    t.nodes = [Node(1, 0, 0), Node(2, 1, 0)]
    new = nodes_from_text(t, "0 1")
    ms = members_from_text(t, "i j\n1 2\n2 3 2e7 0.5\n", 1e7, 1.0, new)
    assert [(m.id, m.i, m.j, m.E, m.A) for m in ms] == [(1, 1, 2, 1e7, 1.0),
                                                        (2, 2, 3, 2e7, 0.5)]
    with pytest.raises(ImportProblem, match="no node 4"):
        members_from_text(t, "1 4", 1e7, 1.0)
