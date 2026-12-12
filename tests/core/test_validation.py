from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.validation import Severity, validate


def messages(truss, severity):
    return [i.message for i in validate(truss) if i.severity == severity]


def test_example1_is_clean(example1):
    assert validate(example1) == []


def test_duplicate_node_id(example1):
    example1.nodes.append(Node(2, 5, 5))
    assert any("Node id 2" in m for m in messages(example1, Severity.ERROR))


def test_member_i_equals_j(example1):
    example1.members.append(Member(3, 2, 2, 1, 1))
    issues = [i for i in validate(example1) if i.member_id == 3]
    assert issues and issues[0].severity == Severity.ERROR


def test_no_support(example1):
    for n in example1.nodes:
        n.support = Support.FREE
    assert "Add at least one support." in messages(example1, Severity.ERROR)


def test_load_in_restrained_direction(example1):
    example1.node(1).Fy = 10
    issues = [i for i in validate(example1) if i.node_id == 1]
    assert any("restrained" in i.message for i in issues)


def test_unconnected_node_warning(example1):
    example1.nodes.append(Node(4, 20, 0, Support.NORMAL))
    assert any("Node 4 is not connected" in m for m in messages(example1, Severity.WARNING))


def test_fewer_than_three_restraints_warning():
    t = Truss(nodes=[Node(1, 0, 0, Support.ROLLER_Y), Node(2, 10, 0, Support.ROLLER_X)],
              members=[Member(1, 1, 2, 1, 1)])
    assert any("at least three" in m for m in messages(t, Severity.WARNING))


def test_mechanism_is_an_error(example1):
    example1.node(3).support = Support.FREE
    assert any("move without stretching" in m for m in messages(example1, Severity.ERROR))
