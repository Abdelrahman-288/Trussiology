import json

import pytest

from trussiology.persistence.project_file import ProjectFileError, load, save


def test_round_trip(example1, tmp_path):
    p = tmp_path / "p.json"
    save(example1, p)
    assert load(p) == example1
    assert json.loads(p.read_text(encoding="utf-8"))["nodes"][0]["support"] == "normal"
    assert list(tmp_path.iterdir()) == [p]  # no temp file left behind


def test_invalid_json(tmp_path):
    p = tmp_path / "bad.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(ProjectFileError):
        load(p)


def test_wrong_schema(example1, tmp_path):
    p = tmp_path / "old.json"
    save(example1, p)
    data = json.loads(p.read_text(encoding="utf-8"))
    data["schema_version"] = 99
    p.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ProjectFileError, match="schema"):
        load(p)


def test_bad_values(tmp_path):
    p = tmp_path / "v.json"
    p.write_text(json.dumps({"schema_version": 1, "units": "N·cm",
                             "nodes": [{"id": 1, "x": "a", "y": 0}]}), encoding="utf-8")
    with pytest.raises(ProjectFileError):
        load(p)
