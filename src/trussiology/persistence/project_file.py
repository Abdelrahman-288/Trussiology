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
from ..core.space import Grid, SLoad, SMember, SNode, Space, Storey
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
    for key in (
        "allowable",
        "unit_weight",
        "defl_limit",
        "material",
        "design_code",
        "project_no",
        "combo",
    ):
        if getattr(truss, key):
            d[key] = getattr(truss, key)
    if truss.case != "D" or truss.cases:
        d["case"] = truss.case  # node loads above belong to this case
        d["cases"] = {
            name: [[nid, fx, fy] for nid, (fx, fy) in loads.items()]
            for name, loads in truss.cases.items()
        }
    if truss.second_order:
        d["second_order"] = True
    if truss.groups:
        d["groups"] = list(truss.groups)  # design groups (Elements step); members name theirs
    if truss.member_loads:
        d["member_loads"] = [
            {
                "member": w.member,
                "w1": w.w1,
                "w2": w.w2,
                "angle": w.angle,
                "local": w.local,
                "case": w.case,
            }
            for w in truss.member_loads
        ]
    if truss.load_kinds:  # optional: EN load category per case (see core/load_codes)
        d["load_kinds"] = dict(truss.load_kinds)
    if truss.annex:  # optional: national annex values that differ from the defaults
        d["annex"] = dict(truss.annex)
    return d


def _node(n: Node) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": n.id,
        "x": n.x,
        "y": n.y,
        "support": n.support.value,
        "Fx": n.Fx,
        "Fy": n.Fy,
    }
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
    if data.get("dim", 2) == 3:
        raise ProjectFileError("This is a 3D project. Open it from File > 3D model.")
    version = data.get("schema_version")
    if version != SCHEMA_VERSION:
        raise ProjectFileError(
            f"Unsupported project schema version {version!r} (this app reads {SCHEMA_VERSION})."
        )
    try:
        units = unit_system(str(data.get("units")))
        nodes = [
            Node(
                _int(n, "id"),
                _num(n, "x"),
                _num(n, "y"),
                Support(n.get("support", "free")),
                _num(n, "Fx", 0.0),
                _num(n, "Fy", 0.0),
                _num(n, "support_angle", 0.0),
                _num(n, "settle_u", 0.0),
                _num(n, "settle_v", 0.0),
                _num(n, "kx", 0.0),
                _num(n, "ky", 0.0),
                mass=_num(n, "mass", 0.0),
            )
            for n in data.get("nodes", [])
        ]
        members = [
            Member(
                _int(m, "id"),
                _int(m, "i"),
                _int(m, "j"),
                _num(m, "E"),
                _num(m, "A"),
                _num(m, "I") if m.get("I") is not None else None,
                _num(m, "alpha", 0.0),
                _num(m, "dT", 0.0),
                _num(m, "K", 1.0),
                _bool(m, "frame"),
                _bool(m, "hinge_i"),
                _bool(m, "hinge_j"),
                _only(m),
                _text(m, "group"),
            )
            for m in data.get("members", [])
        ]
        member_loads = [
            MemberLoad(
                _int(w, "member"),
                _num(w, "w1"),
                _num(w, "w2"),
                _num(w, "angle", -90.0),
                _bool(w, "local"),
                str(w.get("case", "D")),
            )
            for w in data.get("member_loads", [])
        ]
        cases = {
            str(name): {
                int(row[0]): (_num({"F": row[1]}, "F"), _num({"F": row[2]}, "F")) for row in rows
            }
            for name, rows in dict(data.get("cases", {})).items()
        }
        load_kinds = {str(k): str(v) for k, v in dict(data.get("load_kinds", {})).items()}
        annex = dict(data.get("annex", {}))
        annex_from_dict(annex)  # raises ValueError on a bad value
        groups = data.get("groups", [])
        if not isinstance(groups, list) or not all(isinstance(g, str) for g in groups):
            raise ProjectFileError("'groups' must be a list of group names.")
        extra = {
            key: _num(data, key)
            for key in ("allowable", "unit_weight", "defl_limit")
            if data.get(key) is not None
        }
    except (ValueError, TypeError, AttributeError, IndexError) as exc:
        raise ProjectFileError(f"Invalid project data: {exc}") from exc
    return Truss(
        str(data.get("name", "My truss")),
        units,
        nodes,
        members,
        allowable=extra.get("allowable"),
        defl_limit=extra.get("defl_limit"),
        material=str(data.get("material", "")),
        unit_weight=extra.get("unit_weight"),
        design_code=str(data.get("design_code", ""))
        if data.get("design_code") in CODES[1:]
        else "",
        project_no=str(data.get("project_no", "")),
        case=str(data.get("case", "D")),
        cases=cases,
        combo=str(data.get("combo", "")),
        member_loads=member_loads,
        second_order=_bool(data, "second_order"),
        load_kinds=load_kinds,
        annex=annex,
        groups=groups,
    )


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


def space_to_dict(model: Space) -> dict[str, Any]:
    d: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dim": 3,
        "app_version": __version__,
        "name": model.name,
        "units": model.units.key,
        "nodes": [],
        "members": [],
    }
    if model.grids:
        d["grids"] = [{"name": g.name, "axis": g.axis, "at": g.at} for g in model.grids]
    if model.storeys:
        d["storeys"] = [{"name": s.name, "z": s.z} for s in model.storeys]
    for n in model.nodes:
        row: dict[str, Any] = {"id": n.id, "x": n.x, "y": n.y, "z": n.z}
        if any(n.fix):
            row["fix"] = list(n.fix)
        if any(n.F):
            row["F"] = list(n.F)
        d["nodes"].append(row)
    for m in model.members:
        row = {"id": m.id, "i": m.i, "j": m.j, "E": m.E, "A": m.A}
        if m.frame:
            row.update(frame=True, G=m.G, J=m.J, Iy=m.Iy, Iz=m.Iz)
            if any(m.rel_i):
                row["rel_i"] = list(m.rel_i)
            if any(m.rel_j):
                row["rel_j"] = list(m.rel_j)
        if m.roll:
            row["roll"] = m.roll
        if m.gamma:
            row["gamma"] = m.gamma
        if m.section:
            row["section"] = m.section
        if m.only:
            row["only"] = m.only
        d["members"].append(row)
    if model.loads:  # optional keys: written only when used, so old files are unchanged
        d["loads"] = [_space_load_dict(ld) for ld in model.loads]
    if model.combos:
        d["combos"] = {name: dict(f) for name, f in model.combos.items()}
    if model.allowable:
        d["design"] = {"allowable": model.allowable, "code": model.code}
    if model.second_order:
        d["second_order"] = True
    return d


def _space_load_dict(ld: SLoad) -> dict[str, Any]:
    row: dict[str, Any] = {
        "kind": ld.kind,
        "case": ld.case,
        "target": ld.target,
        "vec": list(ld.vec),
    }
    if ld.at:
        row["at"] = ld.at
    if ld.axes != "global":
        row["axes"] = ld.axes
    return row


def _space_load(d: Any) -> SLoad:
    if not isinstance(d, dict):
        raise ProjectFileError("Each 3D load must be an object.")
    kind = _text(d, "kind")
    if kind not in ("node", "uniform", "point", "selfweight"):
        raise ProjectFileError(f"Unknown 3D load kind {kind!r}.")
    vec = d.get("vec")
    if not isinstance(vec, list) or not all(isinstance(v, (int, float)) for v in vec):
        raise ProjectFileError("A 3D load's 'vec' must be a list of numbers.")
    axes_name = _text(d, "axes") if "axes" in d else "global"
    if axes_name not in ("local", "global"):
        raise ProjectFileError("A 3D load's 'axes' must be local or global.")
    return SLoad(
        kind,
        _text(d, "case"),
        _int(d, "target"),
        tuple(float(v) for v in vec),
        _num(d, "at", 0.0),
        axes_name,
    )


def _flags(d: dict[str, Any], key: str, n: int) -> list[bool]:
    v = d.get(key, [False] * n)
    if not isinstance(v, list) or len(v) != n or not all(isinstance(x, bool) for x in v):
        raise ProjectFileError(f"{key!r} must be {n} true/false values, got {v!r}.")
    return v


def _fix6(d: dict[str, Any]) -> tuple[bool, bool, bool, bool, bool, bool]:
    v = _flags(d, "fix", 6)
    return (v[0], v[1], v[2], v[3], v[4], v[5])


def _rel3(d: dict[str, Any], key: str) -> tuple[bool, bool, bool]:
    v = _flags(d, key, 3)
    return (v[0], v[1], v[2])


def _load6(d: dict[str, Any]) -> tuple[float, float, float, float, float, float]:
    v = d.get("F", [0.0] * 6)
    if not isinstance(v, list) or len(v) != 6:
        raise ProjectFileError(f"'F' must be 6 numbers, got {v!r}.")
    x = [_num({"F": f}, "F") for f in v]
    return (x[0], x[1], x[2], x[3], x[4], x[5])


def space_from_dict(data: Any) -> Space:
    if not isinstance(data, dict) or data.get("dim") != 3:
        raise ProjectFileError("The file is not a 3D project.")
    if data.get("schema_version") != SCHEMA_VERSION:
        raise ProjectFileError("Unsupported project schema version for a 3D project.")
    try:
        units = unit_system(str(data.get("units")))
        nodes = [
            SNode(_int(n, "id"), _num(n, "x"), _num(n, "y"), _num(n, "z"), _fix6(n), _load6(n))
            for n in data.get("nodes", [])
        ]
        members = [
            SMember(
                _int(m, "id"),
                _int(m, "i"),
                _int(m, "j"),
                _num(m, "E"),
                _num(m, "A"),
                _num(m, "G", 0.0),
                _num(m, "J", 0.0),
                _num(m, "Iy", 0.0),
                _num(m, "Iz", 0.0),
                _num(m, "roll", 0.0),
                _bool(m, "frame"),
                _rel3(m, "rel_i"),
                _rel3(m, "rel_j"),
                _num(m, "gamma", 0.0),
                str(m.get("section", "")),
                str(m.get("only", "")),
            )
            for m in data.get("members", [])
        ]
        loads = [_space_load(x) for x in data.get("loads", [])]
        combos_raw = data.get("combos", {})
        if not isinstance(combos_raw, dict):
            raise ProjectFileError("'combos' must be an object of combinations.")
        combos = {
            str(name): {str(c): float(f) for c, f in dict(v).items()}
            for name, v in combos_raw.items()
        }
        design = data.get("design", {})
        if not isinstance(design, dict):
            raise ProjectFileError("'design' must be an object.")
        allowable = _num(design, "allowable", 0.0)
        code = str(design.get("code", ""))
        second_order = bool(data.get("second_order", False))
        grids = [Grid(str(g["name"]), str(g["axis"]), _num(g, "at")) for g in data.get("grids", [])]
        storeys = [Storey(str(s["name"]), _num(s, "z")) for s in data.get("storeys", [])]
    except (ValueError, TypeError, AttributeError, IndexError) as exc:
        raise ProjectFileError(f"Invalid project data: {exc}") from exc
    return Space(
        str(data.get("name", "My 3D model")),
        units,
        nodes,
        members,
        loads,
        combos,
        allowable,
        code,
        second_order=second_order,
        grids=grids,
        storeys=storeys,
    )


def save_space(model: Space, path: str | Path) -> None:
    text = json.dumps(space_to_dict(model), indent=2, ensure_ascii=False)
    _write_atomic(Path(path), text)


def load_space(path: str | Path) -> Space:
    return space_from_dict(_read_json(path))


def _write_atomic(path: Path, text: str) -> None:
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def _read_json(path: str | Path) -> Any:
    try:
        text = Path(path).read_text(encoding="utf-8")
    except OSError as exc:
        raise ProjectFileError(f"Cannot read {path}: {exc.strerror}") from exc
    try:
        return json.loads(text)
    except json.JSONDecodeError as exc:
        raise ProjectFileError(f"The file is not valid JSON (line {exc.lineno}).") from exc
