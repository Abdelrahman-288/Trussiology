"""A plain .xlsx writer (Office Open XML) with the standard library: one sheet per table.

Numbers are stored as numbers, so Excel can calculate with them; the first row of every
sheet is bold and frozen.
"""

from __future__ import annotations

import math
import re
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from .geometry import angle_deg, length
from .model import Truss
from .reporting import state
from .results import Result
from .sections import section_name

Cell = str | float | int | None
Sheet = tuple[str, list[list[Cell]]]


def sheets(truss: Truss, result: Result) -> list[Sheet]:
    u = truss.units
    nodes: list[list[Cell]] = [["Node", f"x [{u.length}]", f"y [{u.length}]", "Support",
                                f"Fx [{u.force}]", f"Fy [{u.force}]"]]
    nodes += [[n.id, n.x, n.y, n.support.label, n.Fx, n.Fy] for n in truss.nodes]
    elems: list[list[Cell]] = [["Element", "Start", "End", f"E [{u.stress}]", f"A [{u.area}]",
                                f"L [{u.length}]", "Angle [°]"]]
    elems += [[m.id, m.i, m.j, m.E, m.A, length(truss, m), angle_deg(truss, m)]
              for m in truss.members]
    forces: list[list[Cell]] = [["Element", f"P [{u.force}]", f"σ [{u.stress}]", "State",
                                 "Utilisation"]]
    forces += [[k, p, result.sigma[k], state(p), result.check_ratio(k)]
               for k, p in result.P.items()]
    disp: list[list[Cell]] = [["Node", f"u [{u.length}]", f"v [{u.length}]",
                               f"|δ| [{u.length}]"]]
    disp += [[k, a, b, math.hypot(a, b)] for k, (a, b) in result.u.items()]
    reac: list[list[Cell]] = [["Node", f"Rx [{u.force}]", f"Ry [{u.force}]",
                               f"M [{u.force}·{u.length}]"]]
    reac += [[k, a, b, result.Rm.get(k)] for k, (a, b) in result.R.items()]
    g = truss.unit_weight
    members: list[list[Cell]] = [["Element", "Section", f"L [{u.length}]", f"A [{u.area}]",
                                  f"Weight [{u.force}]"]]
    members += [[m.id, section_name(m.A, m.I, u) or "Custom", length(truss, m), m.A,
                 g * m.A * length(truss, m) if g else None] for m in truss.members]
    members.append(["Total", "", sum(length(truss, m) for m in truss.members), None,
                    sum(g * m.A * length(truss, m) for m in truss.members) if g else None])
    out: list[Sheet] = [("Nodes", nodes), ("Elements", elems), ("Element forces", forces),
                        ("Displacements", disp), ("Reactions", reac), ("Member list", members)]
    if result.diagrams:  # N, V, M along every frame element
        dia: list[list[Cell]] = [["Element", f"x [{u.length}]", f"N [{u.force}]",
                                  f"V [{u.force}]", f"M [{u.force}·{u.length}]"]]
        dia += [[k, *row] for k, d in result.diagrams.items()
                for row in zip(d.x, d.N, d.V, d.M, strict=True)]
        out.append(("Frame diagrams", dia))
    return out


def _col(k: int) -> str:
    name = ""
    k += 1
    while k:
        k, r = divmod(k - 1, 26)
        name = chr(65 + r) + name
    return name


def _sheet_xml(rows: list[list[Cell]]) -> str:
    out = []
    for r, row in enumerate(rows, start=1):
        cells = []
        for c, v in enumerate(row):
            ref = f"{_col(c)}{r}"
            style = ' s="1"' if r == 1 else ""
            if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v):
                cells.append(f'<c r="{ref}"{style}><v>{v!r}</v></c>')
            elif v is not None and v != "":
                cells.append(f'<c r="{ref}" t="inlineStr"{style}><is><t>{escape(str(v))}</t>'
                             "</is></c>")
        out.append(f'<row r="{r}">{"".join(cells)}</row>')
    widths = "".join(f'<col min="{c + 1}" max="{c + 1}" width="{w}" customWidth="1"/>'
                     for c, w in enumerate(
                         max(10, min(40, max(len(str(row[c])) if c < len(row) else 0
                                             for row in rows) + 2))
                         for c in range(max(len(row) for row in rows))))
    return ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">'
            '<sheetViews><sheetView workbookViewId="0"><pane ySplit="1" topLeftCell="A2" '
            'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>'
            f'<cols>{widths}</cols><sheetData>{"".join(out)}</sheetData></worksheet>')


def write_xlsx(path: Path | str, books: list[Sheet]) -> None:
    names = [re.sub(r"[\[\]:*?/\\]", "", n)[:31] for n, _ in books]
    ns = "http://schemas.openxmlformats.org/"
    rel = f"{ns}officeDocument/2006/relationships"
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<Types xmlns="{ns}package/2006/content-types">'
            '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
            'relationships+xml"/><Default Extension="xml" ContentType="application/xml"/>'
            '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.'
            'openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
            '<Override PartName="/xl/styles.xml" ContentType="application/vnd.'
            'openxmlformats-officedocument.spreadsheetml.styles+xml"/>'
            + "".join(f'<Override PartName="/xl/worksheets/sheet{k}.xml" ContentType='
                      '"application/vnd.openxmlformats-officedocument.spreadsheetml.'
                      'worksheet+xml"/>' for k in range(1, len(books) + 1))
            + "</Types>"))
        z.writestr("_rels/.rels", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<Relationships xmlns="{ns}package/2006/relationships">'
            f'<Relationship Id="rId1" Type="{rel}/officeDocument" Target="xl/workbook.xml"/>'
            "</Relationships>"))
        z.writestr("xl/workbook.xml", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<workbook xmlns="{ns}spreadsheetml/2006/main" xmlns:r="{rel}"><sheets>'
            + "".join(f'<sheet name="{escape(n)}" sheetId="{k}" r:id="rId{k}"/>'
                      for k, n in enumerate(names, start=1))
            + "</sheets></workbook>"))
        z.writestr("xl/_rels/workbook.xml.rels", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<Relationships xmlns="{ns}package/2006/relationships">'
            + "".join(f'<Relationship Id="rId{k}" Type="{rel}/worksheet" '
                      f'Target="worksheets/sheet{k}.xml"/>' for k in range(1, len(books) + 1))
            + f'<Relationship Id="rId{len(books) + 1}" Type="{rel}/styles" '
              'Target="styles.xml"/></Relationships>'))
        z.writestr("xl/styles.xml", (
            '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
            f'<styleSheet xmlns="{ns}spreadsheetml/2006/main">'
            '<fonts count="2"><font><sz val="11"/><name val="Calibri"/></font>'
            '<font><b/><sz val="11"/><name val="Calibri"/></font></fonts>'
            '<fills count="2"><fill><patternFill patternType="none"/></fill>'
            '<fill><patternFill patternType="gray125"/></fill></fills>'
            '<borders count="1"><border/></borders>'
            '<cellStyleXfs count="1"><xf/></cellStyleXfs>'
            '<cellXfs count="2"><xf/><xf fontId="1" applyFont="1"/></cellXfs>'
            "</styleSheet>"))
        for k, (_, rows) in enumerate(books, start=1):
            z.writestr(f"xl/worksheets/sheet{k}.xml", _sheet_xml(rows))
