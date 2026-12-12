"""IFC4 structural analysis model as plain-text STEP (ISO 10303-21), written and read without
a library.

Export: a project (IFCPROJECT, SI units) holds an IFCSTRUCTURALANALYSISMODEL (2D in-plane
loading) with one IFCSTRUCTURALCURVEMEMBER per element. Each member's axis is an
IFCPOLYLINE from node i to node j; its E, A, I, frame flag and end hinges sit in a property
set, Pset_TrussiologyMember. Lengths are metres, areas m², I in m⁴, E in Pa, whatever the
truss units are.

Import: reads members back from their axes and property sets (nodes are the axis ends, merged
where they coincide). Supports, loads and results are not imported. Text is ASCII: characters
outside it are written as "?".
"""

from __future__ import annotations

import datetime
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..core.model import Member, Node, Support, Truss
from ..core.units import N_M, factors

PSET = "Pset_TrussiologyMember"
_B64 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_$"
_TOKEN = re.compile(
    r"\s*(?:('(?:[^']|'')*')|(#\d+)|(\.[A-Z0-9_]+\.)|(\$)|(\*)"
    r"|([+-]?(?:\d+\.?\d*|\.\d+)(?:[Ee][+-]?\d+)?)|([A-Z][A-Z0-9_]*)|(\()|(\))|(,))")


class IfcError(Exception):
    """The file is not a readable IFC STEP file."""


def _guid() -> str:
    """A 22-character IFC GlobalId (a 128-bit UUID in IFC's base-64 alphabet)."""
    n = uuid.uuid4().int
    return "".join(_B64[(n >> (6 * i)) & 63] for i in range(21, -1, -1))


def _str(s: str) -> str:
    return "'" + s.encode("ascii", "replace").decode("ascii").replace("'", "''") + "'"


def _real(v: float) -> str:
    return f"{float(v):.15E}"


def _bool(v: bool) -> str:
    return ".T." if v else ".F."


def export_ifc(truss: Truss, path: str | Path) -> None:
    """Write the truss as an IFC4 structural analysis model (SI units)."""
    ff, lf = factors(truss.units, N_M)  # force, length: SI conversion factors
    rows: list[str] = []
    ids = iter(range(1, 10**9))

    def add(body: str) -> int:
        k = next(ids)
        rows.append(f"#{k}={body};")
        return k

    si = ("IFCSIUNIT($,.LENGTHUNIT.,$,.METRE.)", "IFCSIUNIT($,.AREAUNIT.,$,.SQUARE_METRE.)",
          "IFCSIUNIT($,.FORCEUNIT.,$,.NEWTON.)", "IFCSIUNIT($,.PRESSUREUNIT.,$,.PASCAL.)")
    units = add("IFCUNITASSIGNMENT((" + ",".join(f"#{add(s)}" for s in si) + "))")
    origin = add("IFCCARTESIANPOINT((" + ",".join([_real(0)] * 3) + "))")
    axis = add(f"IFCAXIS2PLACEMENT3D(#{origin},$,$)")
    ctx = add(f"IFCGEOMETRICREPRESENTATIONCONTEXT($,'Model',3,1.E-05,#{axis},$)")
    add(f"IFCPROJECT({_str(_guid())},$,{_str(truss.name or 'Trussiology model')},$,$,$,$,"
        f"(#{ctx}),#{units})")
    nodes = {n.id: n for n in truss.nodes}
    members: list[int] = []
    psets: list[int] = []
    for mem in truss.members:
        a, b = nodes[mem.i], nodes[mem.j]
        pts = [add(f"IFCCARTESIANPOINT(({_real(p.x * lf)},{_real(p.y * lf)},{_real(0)}))")
               for p in (a, b)]
        poly = add(f"IFCPOLYLINE((#{pts[0]},#{pts[1]}))")
        kind = "RIGID_JOINED_MEMBER" if mem.frame and not (mem.hinge_i and mem.hinge_j) \
            else "PIN_JOINED_MEMBER"
        m = add(f"IFCSTRUCTURALCURVEMEMBER({_str(_guid())},$,{_str(f'Element {mem.id}')},$,"
                f"$,$,$,.{kind}.,#{poly})")
        members.append(m)
        props = [
            add(f"IFCPROPERTYSINGLEVALUE('YoungModulus',$,IFCMODULUSOFELASTICITYMEASURE("
                f"{_real(mem.E * ff / lf**2)}),$)"),
            add(f"IFCPROPERTYSINGLEVALUE('CrossSectionArea',$,IFCAREAMEASURE("
                f"{_real(mem.A * lf**2)}),$)"),
            add(f"IFCPROPERTYSINGLEVALUE('MomentOfInertia',$,IFCMOMENTOFINERTIAMEASURE("
                f"{_real(mem.I_used * lf**4)}),$)"),
            add(f"IFCPROPERTYSINGLEVALUE('Frame',$,IFCBOOLEAN({_bool(mem.frame)}),$)"),
            add(f"IFCPROPERTYSINGLEVALUE('HingeI',$,IFCBOOLEAN({_bool(mem.hinge_i)}),$)"),
            add(f"IFCPROPERTYSINGLEVALUE('HingeJ',$,IFCBOOLEAN({_bool(mem.hinge_j)}),$)"),
        ]
        ps = add(f"IFCPROPERTYSET({_str(_guid())},$,{_str(PSET)},$,("
                 + ",".join(f"#{p}" for p in props) + "))")
        psets.append(ps)
        add(f"IFCRELDEFINESBYPROPERTIES({_str(_guid())},$,$,$,(#{m}),#{ps})")
    model = add(f"IFCSTRUCTURALANALYSISMODEL({_str(_guid())},$,{_str(truss.name or 'Model')},"
                f"$,$,$,$,.IN_PLANE_LOADING_2D.,$,$,$,$)")
    add(f"IFCRELASSIGNSTOGROUP({_str(_guid())},$,$,$,("
        + ",".join(f"#{m}" for m in members) + f"),$,#{model})")
    stamp = datetime.datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    head = (
        "ISO-10303-21;\nHEADER;\n"
        "FILE_DESCRIPTION(('ViewDefinition [StructuralAnalysisView]'),'2;1');\n"
        f"FILE_NAME({_str((truss.name or 'model') + '.ifc')},{_str(stamp)},(''),(''),"
        "'Trussiology','Trussiology','');\n"
        "FILE_SCHEMA(('IFC4'));\nENDSEC;\nDATA;\n"
    )
    Path(path).write_text(head + "\n".join(rows) + "\nENDSEC;\nEND-ISO-10303-21;\n",
                          encoding="ascii")


# ---- reading -------------------------------------------------------------------------

@dataclass
class _Entity:
    kind: str
    args: list[Any]


def _statements(text: str) -> list[str]:
    """Split the DATA section into statements at ';' outside quotes."""
    out: list[str] = []
    cur: list[str] = []
    quoted = False
    for ch in text:
        if ch == "'":
            quoted = not quoted
        if ch == ";" and not quoted:
            out.append("".join(cur).strip())
            cur = []
        else:
            cur.append(ch)
    return [s for s in out if s]


def _parse(s: str) -> list[Any]:
    """Attributes of one entity, as Python values: lists, strings, floats, None ($),
    ('#', id) refs, ('.', name) enums and (TYPE, value) typed values."""
    tokens: list[tuple[str, str]] = []
    pos = 0
    while pos < len(s):
        m = _TOKEN.match(s, pos)
        if not m or m.end() == pos:
            if s[pos:].strip() == "":
                break
            raise IfcError(f"Cannot read {s[pos:pos + 30]!r}")
        pos = m.end()
        kind = next(i for i, g in enumerate(m.groups()) if g is not None)
        tokens.append((("str", "ref", "enum", "null", "star", "num", "ident", "(", ")", ",")[kind],
                       m.group(kind + 1)))

    i = 0

    def value() -> Any:
        nonlocal i
        kind, text = tokens[i]
        i += 1
        if kind == "(":
            items: list[Any] = []
            while tokens[i][0] != ")":
                if tokens[i][0] == ",":
                    i += 1
                    continue
                items.append(value())
            i += 1
            return items
        if kind == "str":
            return text[1:-1].replace("''", "'")
        if kind == "ref":
            return ("#", int(text[1:]))
        if kind == "enum":
            return (".", text[1:-1])
        if kind == "null":
            return None
        if kind == "star":
            return "*"
        if kind == "num":
            return float(text)
        if kind == "ident":  # typed value, e.g. IFCAREAMEASURE(1.0)
            inner = value()
            return (text, inner[0] if isinstance(inner, list) and len(inner) == 1 else inner)
        raise IfcError(f"Unexpected {text!r}")

    if not tokens or tokens[0][0] != "(":
        raise IfcError("Entity arguments must be in brackets")
    try:
        attrs: list[Any] = value()
    except IndexError as exc:
        raise IfcError("Unbalanced brackets") from exc
    return attrs


def _entities(text: str) -> dict[int, _Entity]:
    if "DATA;" not in text:
        raise IfcError("No DATA section: this is not an IFC STEP file.")
    body = text.split("DATA;", 1)[1]
    ents: dict[int, _Entity] = {}
    for st in _statements(body.split("ENDSEC", 1)[0]):
        m = re.match(r"#(\d+)\s*=\s*([A-Z][A-Z0-9_]*)\s*(\(.*)$", st, re.S)
        if not m:
            continue  # an entity we do not read
        ents[int(m.group(1))] = _Entity(m.group(2), _parse(m.group(3)))
    return ents


def import_ifc(path: str | Path) -> Truss:
    """Read the structural members of an IFC4 file as a truss in SI units. Nodes are the
    member axis ends (merged where they coincide). Member properties come from
    Pset_TrussiologyMember when the file has it; otherwise steel-like defaults."""
    try:
        text = Path(path).read_text(encoding="ascii", errors="replace")
    except OSError as exc:
        raise IfcError(f"Cannot read {path}: {exc.strerror}") from exc
    ents = _entities(text)

    def ent(ref: Any) -> _Entity:
        if not (isinstance(ref, tuple) and ref[0] == "#") or ref[1] not in ents:
            raise IfcError(f"Missing entity {ref!r}")
        return ents[ref[1]]

    proj = next((e for e in ents.values() if e.kind == "IFCPROJECT"), None)
    name = str(proj.args[2]) if proj and isinstance(proj.args[2], str) else "Imported"
    members = [(k, e) for k, e in ents.items() if e.kind == "IFCSTRUCTURALCURVEMEMBER"]
    props: dict[int, dict[str, float | bool]] = {}
    for e in ents.values():
        if e.kind != "IFCRELDEFINESBYPROPERTIES":
            continue
        pset = ent(e.args[5])
        if pset.kind != "IFCPROPERTYSET" or pset.args[2] != PSET:
            continue
        values: dict[str, float | bool] = {}
        for ref in pset.args[4]:
            prop = ent(ref)
            values[str(prop.args[0])] = _flag_or_number(prop.args[2])
        for ref in e.args[4]:
            props[ref[1]] = values
    nodes: list[Node] = []
    key_of: dict[tuple[float, float], int] = {}

    def node_at(x: float, y: float) -> int:
        k = (round(x, 9), round(y, 9))
        if k not in key_of:
            key_of[k] = len(nodes) + 1
            nodes.append(Node(key_of[k], x, y, Support.FREE))
        return key_of[k]

    elements: list[Member] = []
    for k, e in members:
        poly = ent(e.args[8])
        if poly.kind != "IFCPOLYLINE":
            raise IfcError(f"Member #{k}: its axis is not a polyline")
        pts = [ent(r).args[0] for r in poly.args[0]]
        if len(pts) != 2:
            raise IfcError(f"Member #{k}: only straight members are read")
        (x0, y0, *_), (x1, y1, *_) = pts
        i, j = node_at(float(x0), float(y0)), node_at(float(x1), float(y1))
        p = props.get(k, {})
        I_val = _num(p, "MomentOfInertia", -1.0)
        frame_flag = bool(p.get("Frame", e.args[7] == (".", "RIGID_JOINED_MEMBER")))
        elements.append(Member(
            len(elements) + 1, i, j, _num(p, "YoungModulus", 2.0e11),
            _num(p, "CrossSectionArea", 1.0e-4), None if I_val < 0 else I_val,
            frame=frame_flag, hinge_i=bool(p.get("HingeI", False)),
            hinge_j=bool(p.get("HingeJ", False))))
    return Truss(name=name, units=N_M, nodes=nodes, members=elements)


def _num(p: dict[str, float | bool], key: str, default: float) -> float:
    v = p.get(key, default)
    return float(v) if isinstance(v, float) else default


def _flag_or_number(v: Any) -> float | bool:
    if isinstance(v, tuple) and v[0] == "IFCBOOLEAN":
        return bool(v[1] == (".", "T"))
    if isinstance(v, tuple) and len(v) == 2:
        return _flag_or_number(v[1])
    if isinstance(v, float):
        return v
    raise IfcError(f"Unsupported property value {v!r}")
