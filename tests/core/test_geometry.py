import pytest

from trussiology.core.geometry import angle_deg, length


def test_example1_geometry(example1):
    m1, m2 = example1.members
    assert length(example1, m1) == pytest.approx(14.42, abs=0.005)
    assert angle_deg(example1, m1) == pytest.approx(33.7, abs=0.05)
    assert angle_deg(example1, m2) == pytest.approx(-90.0)
