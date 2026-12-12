import math

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.units import LB_IN, N_CM

E1 = 3.0e7  # N/cm² (= 3 × 10¹¹ Pa)
A1 = math.pi / 4 * 0.25**2  # cm²


@pytest.fixture
def example1() -> Truss:
    return Truss(
        name="Example 1",
        units=N_CM,
        nodes=[
            Node(1, 0, 0, Support.NORMAL),
            Node(2, 12, 8, Fx=50),
            Node(3, 12, 0, Support.NORMAL),
        ],
        members=[Member(1, 1, 2, E1, A1), Member(2, 2, 3, E1, A1)],
    )


@pytest.fixture
def example2() -> Truss:
    return Truss(
        name="Example 2",
        units=LB_IN,
        nodes=[
            Node(1, 0, 0, Support.NORMAL),
            Node(2, 155.88, -90, Fy=-5000),
            Node(3, 311.77, 0, Support.NORMAL),
        ],
        members=[Member(1, 1, 2, 30e6, 0.5), Member(2, 2, 3, 30e6, 0.5)],
    )


@pytest.fixture(autouse=True, scope="session")
def _private_app_data(tmp_path_factory):
    """Recovery files and the recent list go to a temp folder, never the real %APPDATA%."""
    import os

    old = os.environ.get("APPDATA")
    os.environ["APPDATA"] = str(tmp_path_factory.mktemp("appdata"))
    yield
    if old is None:
        os.environ.pop("APPDATA", None)
    else:
        os.environ["APPDATA"] = old
