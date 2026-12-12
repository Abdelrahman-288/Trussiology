"""3D project files: the optional "dim": 3 key, round trip, and 2D files unchanged."""

import json

import pytest

from trussiology.core import space as sp
from trussiology.core.model import Truss
from trussiology.core.units import N_CM
from trussiology.persistence.project_file import (
    ProjectFileError,
    load,
    load_space,
    save,
    save_space,
)

TEXT = """
node 1 0 0 300 load=0,0,-1000,0,0,0
node 2 200 0 0 fix=pin
node 3 -100 173.2 0 fix=pin
member 1 1 2 2e7 1.5
member 2 1 3 2e7 1.5 frame G=7.7e6 J=3 Iy=2 Iz=4 roll=30 relI=r--
"""


def test_3d_round_trip_and_dim_key(tmp_path):
    p = tmp_path / "m.json"
    model = sp.parse(TEXT)
    save_space(model, p)
    assert json.loads(p.read_text(encoding="utf-8"))["dim"] == 3
    assert load_space(p) == model


def test_2d_open_refuses_a_3d_file_and_3d_open_refuses_a_2d_file(tmp_path):
    p = tmp_path / "m.json"
    save_space(sp.parse(TEXT), p)
    with pytest.raises(ProjectFileError, match="3D project"):
        load(p)
    q = tmp_path / "t.json"
    save(Truss(units=N_CM), q)
    with pytest.raises(ProjectFileError, match="not a 3D project"):
        load_space(q)


def test_bad_3d_values_are_file_errors(tmp_path):
    p = tmp_path / "m.json"
    save_space(sp.parse(TEXT), p)
    data = json.loads(p.read_text(encoding="utf-8"))
    data["nodes"][0]["fix"] = [True, False]
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectFileError, match="fix"):
        load_space(p)
