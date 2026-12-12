"""Project files: JSON with a schema version, written atomically."""

from __future__ import annotations

import json
import math
import os
import tempfile
from pathlib import Path
from typing import Any

from .. import __version__
from ..core.checks import CODES
from ..core.model import Member, MemberLoad, Node, Support, Truss
from ..core.national_annex import from_dict as annex_from_dict
from ..core.units import unit_system

SCHEMA_VERSION = 1


class ProjectFileError(Exception):
    """The file is not a valid Trussiology project."""


def to_dict(truss: Truss) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "app_version": __version__,
        "name": truss.name,
        "units": truss.units.key,
        "nodes": [_node(n) for n in truss.nodes],
        "members": [_member(m) for m in truss.members],
    }
    for key in ("allowable", "unit_weight", "defl_limit", "material", "design_code",
                "project_no", "combo"):
        if getattr(truss, key):
            d[key] = getattr(truss, key)
    if truss.case != "D" or truss.cases:
        d["case"] = truss.case  # node loads above belong to this case
        d["cases"] = {name: [[nid, fx, fy] for nid, (fx, fy) in loads.items()]
                      for name, loads in truss.cases.items()}
    if truss.second_order:
        d["second_order"] = True
    if truss.groups:
        d["groups"] = list(truss.groups)  # design groups (Elements step); members name theirs
    if truss.member_loads:
        d["member_loads"] = [{"member": w.member, "w1": w.w1, "w2": w.w2, "angle": w.angle,
                              "local": w.local, "case": w.case} for w in truss.member_loads]
    if truss.load_kinds:  # optional: EN load category per case (see core/load_codes)
        d["load_kinds"] = dict(truss.load_kinds)
    if truss.annex:  # optional: national annex values that differ from the defaults
        d["annex"] = dict(truss.annex)
    return d


def _node(n: Node) -> dict[str, Any]:
    d: dict[str, Any] = {"id": n.id, "x": n.x, "y": n.y, "support": n.support.value,
                         "Fx": n.Fx, "Fy": n.Fy}
    # optional keys are written only when used, so simple projects stay simple
    for key in ("support_angle", "settle_u", "settle_v", "kx", "ky", "mass"):
        if getattr(n, key):
            d[key] = getattr(n, key)
    return d


def _member(m: Member) -> dict[str, Any]:
    d: dict[str, Any] = {"id": m.id, "i": m.i, "j": m.j, "E": m.E, "A": m.A}
    if m.I is not None:
        d["I"] = m.I
    for key in ("alpha", "dT"):
        if getattr(m, key):
            d[key] = getattr(m, key)
    if m.K != 1:
        d["K"] = m.K
    for key in ("frame", "hinge_i", "hinge_j"):
        if getattr(m, key):
            d[key] = True
    if m.only:
        d["only"] = m.only
    if m.group:
        d["group"] = m.group
    return d


def _only(d: dict[str, Any]) -> str:
    v = d.get("only", "")
    if v not in ("", "tension", "compression"):
        raise ProjectFileError(f"'only' must be tension or compression, got {v!r}.")
    return str(v)


def _num(d: dict[str, Any], key: str, default: float | None = None) -> float:
    v = d.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int | float) or not math.isfinite(v):
        raise ProjectFileError(f"{key!r} must be a number, got {v!r}.")
    return float(v)


def _int(d: dict[str, Any], key: str) -> int:
    v = d.get(key)
    if isinstance(v, bool) or not isinstance(v, int):
        raise ProjectFileError(f"{key!r} must be a whole number, got {v!r}.")
    return v


def _text(d: dict[str, Any], key: str) -> str:
    v = d.get(key, "")
    if not isinstance(v, str):
        raise ProjectFileError(f"{key!r} must be text, got {v!r}.")
    return v


def _bool(d: dict[str, Any], key: str) -> bool:
    v = d.get(key, False)
    if not isinstance(v, bool):
        raise ProjectFileError(f"{key!r} must be true or false, got {v!r}.")
    return v


def from_dict(data: Any) -> Truss:
    if not isinstance(data, dict):
        raise ProjectFileError("The file does not contain a project object.")
    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        raise ProjectFileError(
            f"Unsupported project schema version {version!r} (this app reads {SCHEMA_VERSION})."
        )
    try:
        units = unit_system(str(data.get("units")))
        nodes = [
            Node(
                _int(n, "id"), _num(n, "x"), _num(n, "y"),
                Support(n.get("support", "free")), _num(n, "Fx", 0.0), _num(n, "Fy", 0.0),
                _num(n, "support_angle", 0.0), _num(n, "settle_u", 0.0),
                _num(n, "settle_v", 0.0), _num(n, "kx", 0.0), _num(n, "ky", 0.0),
                mass=_num(n, "mass", 0.0),
            )
            for n in data.get("nodes", [])
        ]
        members = [
            Member(_int(m, "id"), _int(m, "i"), _int(m, "j"), _num(m, "E"), _num(m, "A"),
                   _num(m, "I") if m.get("I") is not None else None,
                   _num(m, "alpha", 0.0), _num(m, "dT", 0.0), _num(m, "K", 1.0),
                   _bool(m, "frame"), _bool(m, "hinge_i"), _bool(m, "hinge_j"),
                   _only(m), _text(m, "group"))
            for m in data.get("members", [])
        ]
        member_loads = [
            MemberLoad(_int(w, "member"), _num(w, "w1"), _num(w, "w2"),
                       _num(w, "angle", -90.0), _bool(w, "local"), str(w.get("case", "D")))
            for w in data.get("member_loads", [])
        ]
        cases = {
            str(name): {int(row[0]): (_num({"F": row[1]}, "F"), _num({"F": row[2]}, "F"))
                        for row in rows}
            for name, rows in dict(data.get("cases", {})).items()
        }
        load_kinds = {str(k): str(v) for k, v in dict(data.get("load_kinds", {})).items()}
        annex = dict(data.get("annex", {}))
        annex_from_dict(annex)  # raises ValueError on a bad value
        groups = data.get("groups", [])
        if not isinstance(groups, list) or not all(isinstance(g, str) for g in groups):
            raise ProjectFileError("'groups' must be a list of group names.")
        extra = {key: _num(data, key) for key in ("allowable", "unit_weight", "defl_limit")
                 if data.get(key) is not None}
    except (ValueError, TypeError, AttributeError, IndexError) as exc:
        raise ProjectFileError(f"Invalid project data: {exc}") from exc
    return Truss(str(data.get("name", "My truss")), units, nodes, members,
                 allowable=extra.get("allowable"), defl_limit=extra.get("defl_limit"),
                 material=str(data.get("material", "")), unit_weight=extra.get("unit_weight"),
                 design_code=str(data.get("design_code", ""))
                 if data.get("design_code") in CODES[1:] else "",
                 project_no=str(data.get("project_no", "")), case=str(data.get("case", "D")),
                 cases=cases, combo=str(data.get("combo", "")), member_loads=member_loads,
                 second_order=_bool(data, "second_order"),
                 load_kinds=load_kinds, annex=annex,
                 groups=groups)


def save(truss: Truss, path: str | Path) -> None:
    path = Path(path)
    text = json.dumps(to_dict(truss), indent=2, ensure_ascii=False)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def load(path: str | Path) -> Truss:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectFileError(f"Cannot read {path}: {exc.strerror}") from exc
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProjectFileError(f"The file is not valid JSON (line {exc.lineno}).") from exc
    return from_dict(data)
