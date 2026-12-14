"""Reads a plane truss from a sheet's figure picture, with no AI and nothing sent anywhere.

It looks for what textbook truss figures share: a filled dot at each joint, bars drawn as
straight lines from dot to dot, a load as an arrow leaving a joint, and a support symbol (a
block, a triangle, a roller circle) under or beside a joint. Numbers printed inside the
picture (lengths, loads) cannot be read without OCR, so they come from the values the user
types or the problem text gives: span, height, load, E and the area or diameter.
"""

from __future__ import annotations

import io
import math
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import numpy.typing as npt

from .model import Support

Mask = npt.NDArray[np.bool_]


@dataclass
class FigureRead:
    joints: list[tuple[float, float]]  # pixels, y down, numbered bottom row first
    members: list[tuple[int, int]]  # indices into joints
    supports: dict[int, Support] = field(default_factory=dict)
    loads: list[tuple[int, float]] = field(default_factory=list)  # joint, angle (deg, y up)
    notes: list[str] = field(default_factory=list)

    def describe(self) -> str:
        """What was read, in words, so the student can check it against the figure."""
        out = [f"{len(self.joints)} joints and {len(self.members)} elements: "
               + ", ".join(f"{i + 1}–{j + 1}" for i, j in self.members)]
        out += [f"joint {k + 1}: {s.label}" for k, s in sorted(self.supports.items())]
        out += [f"load {n + 1} at joint {k + 1}, pointing {_heading(a)}"
                for n, (k, a) in enumerate(self.loads)]
        return "\n".join(out + self.notes)


def _heading(a: float) -> str:
    names = {0: "right →", 90: "up ↑", 180: "left ←", 270: "down ↓"}
    return names.get(round(a) % 360, f"at {a:g}°")


# --- the picture ----------------------------------------------------------------------------

def _dark(png: bytes) -> Mask:
    """The ink of the picture, scaled to 600–900 px wide so the sizes below are in a range
    that suits every sheet."""
    from PIL import Image

    img = Image.open(io.BytesIO(png)).convert("L")
    w = img.width
    target = min(max(w, 600), 900)
    if target != w:
        img = img.resize((target, max(1, round(img.height * target / w))), Image.Resampling.LANCZOS)
    return np.asarray(img) < 140


def _runs(line: npt.NDArray[np.bool_]) -> npt.NDArray[np.int_]:
    """For each pixel of a row, the length of the dark run it is in (0 when light)."""
    d = np.diff(np.concatenate(([0], line.astype(np.int8), [0])))
    starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    out = np.zeros(line.size, dtype=np.int_)
    for s, e in zip(starts, ends, strict=True):
        out[s:e] = e - s
    return out


def _stroke(dark: Mask) -> float:
    """The usual line thickness: for every ink pixel the shorter of its row and column run,
    and the 75th percentile of those (the thick lines, not the text)."""
    h = np.array([_runs(r) for r in dark])
    v = np.array([_runs(c) for c in dark.T]).T
    t = np.minimum(h, v)[dark]
    return float(np.percentile(t, 75)) if t.size else 1.0


def _box_all(dark: Mask, k: int) -> Mask:
    """True where the k × k box centred on a pixel is all ink (an erosion)."""
    s = np.pad(dark.astype(np.int32), ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    h = k // 2
    H, W = dark.shape
    out = np.zeros_like(dark)
    if H <= k or W <= k:
        return out
    tot = s[k:, k:] - s[:-k, k:] - s[k:, :-k] + s[:-k, :-k]
    out[h:h + tot.shape[0], h:h + tot.shape[1]] = tot == k * k
    return out


def _grow(m: Mask, r: int = 1) -> Mask:
    out = m.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out |= np.roll(np.roll(m, dy, 0), dx, 1)
    return out


def _components(m: Mask) -> list[list[tuple[int, int]]]:
    seen = np.zeros_like(m)
    comps: list[list[tuple[int, int]]] = []
    H, W = m.shape
    for y0, x0 in zip(*np.nonzero(m), strict=True):
        if seen[y0, x0]:
            continue
        comp, q = [], deque([(int(y0), int(x0))])
        seen[y0, x0] = True
        while q:
            y, x = q.popleft()
            comp.append((y, x))
            for ny, nx in ((y + 1, x), (y - 1, x), (y, x + 1), (y, x - 1)):
                if 0 <= ny < H and 0 <= nx < W and m[ny, nx] and not seen[ny, nx]:
                    seen[ny, nx] = True
                    q.append((ny, nx))
        comps.append(comp)
    return comps


def _ink(dark: Mask, x: float, y: float) -> bool:
    xi, yi = round(x), round(y)
    return 0 <= yi < dark.shape[0] and 0 <= xi < dark.shape[1] and bool(dark[yi, xi])


# --- reading --------------------------------------------------------------------------------

def read_figure(png: bytes) -> FigureRead:
    """The truss in the picture. Raises ValueError, in words, when it finds no truss."""
    dark = _dark(png)
    t = _stroke(dark)
    k, dots = _dots(dark)
    joints = [(float(np.mean([p[1] for p in c])), float(np.mean([p[0] for p in c])))
              for c in dots]
    if not 2 <= len(joints) <= 60:  # specks of a thin line are no joints
        raise ValueError("No joint dots were found in the figure (the reader looks for the "
                         "filled dots that mark the joints).")
    R = math.sqrt(float(np.median([len(c) for c in dots])) / math.pi) + k / 2  # dot radius
    near = _grow(dark, 1)
    members = _members(near, joints, R)
    used = sorted({i for m in members for i in m})
    if len(used) < 2:
        raise ValueError("Joint dots were found, but no bars run from dot to dot.")
    old = {o: n for n, o in enumerate(sorted(used, key=lambda i: (
        -round(joints[i][1] / (3 * R)), joints[i][0])))}
    joints = _aligned([joints[o] for o in sorted(old, key=old.__getitem__)], 2 * R)
    members = sorted(tuple(sorted((old[i], old[j]))) for i, j in members)  # type: ignore[misc]
    read = FigureRead(joints, members)
    _loads(read, near, R, t)
    _supports(read, dark, R, t)
    if not read.supports:
        read.notes.append("No support symbol was found next to any joint.")
    return read


def _aligned(joints: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    """Joints a dot apart in x (or y) put on one line: figures are drawn on a grid, and a
    few pixels of drawing error should not tilt a vertical bar."""
    def snap(values: list[float]) -> list[float]:
        order = sorted(range(len(values)), key=values.__getitem__)
        out, group = list(values), [order[0]]
        for i in order[1:] + [-1]:
            if i >= 0 and values[i] - values[group[-1]] <= tol:
                group.append(i)
                continue
            mean = sum(values[g] for g in group) / len(group)
            for g in group:
                out[g] = mean
            group = [i]
        return out

    xs, ys = snap([p[0] for p in joints]), snap([p[1] for p in joints])
    return list(zip(xs, ys, strict=True))


def _dots(dark: Mask) -> tuple[int, list[list[tuple[int, int]]]]:
    """The joint dots: grow a square until no line fits in it any more (every piece left is
    compact); what is left are the dots, where several bars and a dot meet."""
    for k in range(3, 41, 2):
        comps = _components(_box_all(dark, k))
        if not comps:
            break
        if all(max(max(p[0] for p in c) - min(p[0] for p in c),
                   max(p[1] for p in c) - min(p[1] for p in c)) <= 2 * k for c in comps):
            big = max(len(c) for c in comps)
            return k, [c for c in comps if len(c) >= 0.6 * big]  # not arrowheads or letters
    return 3, []


def _members(near: Mask, joints: list[tuple[float, float]], R: float) -> list[tuple[int, int]]:
    out = []
    for i, (xa, ya) in enumerate(joints):
        for j in range(i + 1, len(joints)):
            xb, yb = joints[j]
            L = math.hypot(xb - xa, yb - ya)
            if L < 4 * R:
                continue
            n = int(L)
            hits = [_ink(near, xa + (xb - xa) * s / n, ya + (yb - ya) * s / n)
                    for s in range(n + 1) if R < s < n - R]
            if not hits or sum(hits) < 0.93 * len(hits):
                continue
            between = any(  # another joint on the line: the bar is two bars
                o not in (i, j) and _on_segment(joints[o], (xa, ya), (xb, yb), 1.5 * R)
                for o in range(len(joints)))
            if not between:
                out.append((i, j))
    return out


def _on_segment(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float],
                tol: float) -> bool:
    (px, py), (ax, ay), (bx, by) = p, a, b
    L2 = (bx - ax) ** 2 + (by - ay) ** 2
    s = ((px - ax) * (bx - ax) + (py - ay) * (by - ay)) / L2
    return 0.05 < s < 0.95 and math.hypot(px - ax - s * (bx - ax), py - ay - s * (by - ay)) < tol


def _direction(a: tuple[float, float], b: tuple[float, float]) -> float:
    """Angle from a to b in degrees, y up."""
    return math.degrees(math.atan2(a[1] - b[1], b[0] - a[0])) % 360


def _gap(a: float, b: float) -> float:
    return abs((a - b + 180) % 360 - 180)


def _loads(read: FigureRead, near: Mask, R: float, t: float) -> None:
    """Arrows that leave a joint: straight ink with an arrowhead at one end."""
    diag = math.hypot(*near.shape)
    bare = near.copy()  # the bars taken out, so an arrowhead is measured alone
    for i, j in read.members:
        _erase(bare, read.joints[i], read.joints[j], 2 * t + 4)
    for k, p in enumerate(read.joints):
        bars = [_direction(p, read.joints[j if i == k else i]) for i, j in read.members
                if k in (i, j)]
        rays = []
        for deg in range(0, 360, 3):
            if any(_gap(deg, b) < 12 for b in bars):
                continue
            c, s = math.cos(math.radians(deg)), -math.sin(math.radians(deg))
            r = R / 2
            while _ink(near, p[0] + c * r, p[1] + s * r) and r < 2 * R:
                r += 1  # out of the dot
            dot = r
            while not _ink(near, p[0] + c * r, p[1] + s * r) and r < dot + 2 * R + 3:
                r += 1  # an arrow may start a little away from the dot
            start, gap = r, 0
            while gap <= 2 and r < 0.4 * diag:
                gap = 0 if _ink(near, p[0] + c * r, p[1] + s * r) else gap + 1
                r += 1
            r -= gap
            if r - start > max(4 * R, 0.04 * diag):
                rays.append((deg, start, r))
        best = _best(rays)
        ends = [(p[0] + (r - 2) * math.cos(math.radians(d)),
                 p[1] - (r - 2) * math.sin(math.radians(d))) for d, _, r in best]
        sides = {n for n in range(len(best)) for m in range(len(best))  # a support triangle
                 if m != n and 20 < _gap(best[n][0], best[m][0]) < 150
                 and _joined(near, ends[n], ends[m])}
        for n, (deg, start, r) in enumerate(best):
            if n in sides:
                continue
            head = _head(bare, p, deg, start, r, t, R)
            if head is not None:
                read.loads.append((k, round((deg + (0 if head else 180)) / 15) * 15 % 360))


def _joined(near: Mask, a: tuple[float, float], b: tuple[float, float]) -> bool:
    """Ink all along the straight line from a to b (the ground line under a triangle)."""
    n = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1])))
    hits = [_ink(near, a[0] + (b[0] - a[0]) * k / n, a[1] + (b[1] - a[1]) * k / n)
            for k in range(n + 1)]
    return sum(hits) >= 0.85 * len(hits)


def _best(rays: list[tuple[int, float, float]]) -> list[tuple[int, float, float]]:
    """The longest ray of each fan of neighbouring angles."""
    fans: list[list[tuple[int, float, float]]] = []
    for ray in rays:
        if fans and _gap(ray[0], fans[-1][-1][0]) <= 6:
            fans[-1].append(ray)
        else:
            fans.append([ray])
    if len(fans) > 1 and _gap(fans[0][0][0], fans[-1][-1][0]) <= 6:  # round past 360
        fans[0] += fans.pop()
    return [max(f, key=lambda ray: ray[2] - ray[1]) for f in fans]


def _head(near: Mask, p: tuple[float, float], deg: float, start: float, end: float,
          t: float, R: float) -> bool | None:
    """True with the arrowhead at the far end, False at the joint, None for no head."""
    c, s = math.cos(math.radians(deg)), -math.sin(math.radians(deg))
    span = int(2 * R + 2 * t)

    def width(r: float) -> int:
        x, y = p[0] + c * r, p[1] + s * r
        return sum(_ink(near, x - s * q, y + c * q) for q in range(-span, span + 1)
                   if math.hypot(x - s * q - p[0], y + c * q - p[1]) > 1.8 * R)  # not the dot

    steps = np.linspace(start + 1, end - 1, 24)
    w = [width(r) for r in steps]
    mid = max(1.0, float(np.median(w[8:16])))

    def head(part: list[int]) -> bool:  # a filled head stays wide over several steps
        return max(part) > 1.8 * mid and sum(v > 1.5 * mid for v in part) >= 3

    if head(w[14:]) and max(w[14:]) >= max(w[:8]):
        return True
    if head(w[:8]):
        return False
    return None


def _supports(read: FigureRead, dark: Mask, R: float, t: float) -> None:
    """Ink in a box under (or beside) a joint that no bar or arrow explains is a support:
    a roller when the symbol holds a round hole (a wheel), a pin otherwise."""
    H, W = dark.shape
    free = dark.copy()
    for i, j in read.members:
        _erase(free, read.joints[i], read.joints[j], 2 * t + 2)
    for k, a in read.loads:
        p = read.joints[k]
        q = (p[0] + 12 * R * math.cos(math.radians(a)), p[1] - 12 * R * math.sin(math.radians(a)))
        _erase(free, p, q, 3 * R)
    for k, (x, y) in enumerate(read.joints):
        boxes = {"below": (x - 4 * R, y + R, x + 4 * R, y + 7 * R),
                 "left": (x - 7 * R, y - 4 * R, x - R, y + 4 * R),
                 "right": (x + R, y - 4 * R, x + 7 * R, y + 4 * R)}
        ink = {}
        for name, (x0, y0, x1, y1) in boxes.items():
            a, b = max(0, int(x0)), min(W, int(x1))
            c, d = max(0, int(y0)), min(H, int(y1))
            ink[name] = (int(free[c:d, a:b].sum()) if a < b and c < d else 0, (c, d, a, b))
        side = max(ink, key=lambda n: ink[n][0] * (1.0 if n == "below" else 0.5))
        count, (c, d, a, b) = ink[side]
        if count < 3 * R * R:
            continue
        roller = _has_wheel(dark[c:d, a:b], R)
        if roller:
            read.supports[k] = Support.ROLLER_Y if side == "below" else Support.ROLLER_X
        else:
            read.supports[k] = Support.NORMAL


def _erase(m: Mask, a: tuple[float, float], b: tuple[float, float], width: float) -> None:
    H, W = m.shape
    L = max(1, int(math.hypot(b[0] - a[0], b[1] - a[1])))
    h = int(width / 2)
    for s in range(L + 1):
        x, y = round(a[0] + (b[0] - a[0]) * s / L), round(a[1] + (b[1] - a[1]) * s / L)
        m[max(0, y - h):min(H, y + h + 1), max(0, x - h):min(W, x + h + 1)] = False


def _has_wheel(box: Mask, R: float) -> bool:
    """A light hole closed all round by ink, about as round as a circle."""
    light = ~box
    H, W = light.shape
    border = np.zeros_like(light)
    border[0, :] = border[-1, :] = border[:, 0] = border[:, -1] = True
    outside = np.zeros_like(light)
    for comp in _components(light):
        if any(border[y, x] for y, x in comp):
            for y, x in comp:
                outside[y, x] = True
    for comp in _components(light & ~outside):
        ys, xs = [p[0] for p in comp], [p[1] for p in comp]
        h, w = max(ys) - min(ys) + 1, max(xs) - min(xs) + 1
        fill = len(comp) / (h * w)
        if len(comp) >= 4 and 0.6 < h / w < 1.6 and fill < 0.9 and max(h, w) < 4 * R:
            return True
    return False


# --- the numbers ------------------------------------------------------------------------------

UNITS = ["N·cm", "N·m", "lb·in", "kN·m", "kN·mm", "kip·ft"]
_NUM = r"(-?\d+(?:\.\d+)?)"


def guess_values(text: str) -> str:
    """The values line, filled from the problem text where it says them; '?' where the
    figure holds the number (it is in the picture)."""
    flat = " ".join(text.split())
    vals: dict[str, str] = {"span": "?", "height": "?", "P": "?"}
    e = re.search(r"(?:\bE|₆)\s*=\s*" + _NUM + r"\s*(?:[x×]\s*10\s*\^?\s*([-−]?\d+))?", flat)
    if e:
        vals["E"] = e.group(1) + (f"e{e.group(2).replace('−', '-')}" if e.group(2) else "")
        if re.search(r"[x×]\s*10\s*[^\d\s^-]", flat[e.end():e.end() + 3]) or (
                not e.group(2) and re.match(r"\s*[x×]\s*10", flat[e.end():])):
            vals["E"] = e.group(1) + "e?"  # the exponent is a garbled symbol in the PDF
    else:
        vals["E"] = "?"
    d = re.search(r"diameter[^\d]{0,60}?" + _NUM, flat, re.I)
    a = re.search(r"\b(?:A|area)\s*(?:=|is)\s*" + _NUM, flat)
    if d:
        vals["d"] = d.group(1)
    elif a:
        vals["A"] = a.group(1)
    else:
        vals["A"] = "?"
    vals["units"] = _units(flat)
    return ", ".join(f"{k} = {v}" for k, v in vals.items())


def _units(flat: str) -> str:
    def has(pat: str) -> bool:
        return re.search(pat, flat) is not None

    if has(r"\bkips?\b"):
        return "kip·ft"
    if has(r"\blb|\bpsi\b|\bin\.|\binch"):
        return "lb·in"
    if has(r"\bkN\b"):
        return "kN·mm" if has(r"\bmm(?:\b|[²2])|MPa") else "kN·m"
    if has(r"\bN\b|N/"):
        return "N·cm" if has(r"\bcm\b|/cm") else "N·m" if has(r"\bm\b|/m") else "?"
    return "?"


def parse_values(line: str) -> dict[str, str]:
    """'span = 12, height = 9, P = 60' -> {'span': '12', 'height': '9', 'P': '60'}."""
    out = {}
    for item in re.split(r"[,;]\s*(?=[A-Za-z]+\s*=)", line):
        key, eq, value = item.partition("=")
        if eq:
            out[key.strip()] = value.strip()
    return out


def draft_from_figure(read: FigureRead, line: str) -> dict[str, Any]:
    """The read figure with the values put in, as an AI-draft-style dict (sheet_rules
    truss_from_draft builds the truss). Raises ValueError naming the values still needed."""
    vals = parse_values(line)
    xs, ys = [p[0] for p in read.joints], [p[1] for p in read.joints]
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    lean = 0.05 * max(w, h)

    def number(key: str) -> float | None:
        raw = vals.get(key, "").split()
        try:
            return float(raw[0]) if raw else None
        except ValueError:
            return None

    span, height = number("span"), number("height")
    missing = []
    if span is None and height is None:
        missing.append("span or height" if w > lean and h > lean else
                       "span" if w > lean else "height")
    if read.loads and not [v for v in vals.get("P", "").split() if _is_number(v)]:
        missing.append("P")
    E = number("E")
    if E is None:
        missing.append("E")
    d, A = number("d"), number("A")
    if d is None and A is None:
        missing.append("A or d")
    units = vals.get("units", "?")
    if units not in UNITS:
        missing.append("units (" + ", ".join(UNITS) + ")")
    if missing:
        raise ValueError("Type these in Values from the figure: " + ", ".join(missing) + ".")
    sx = span / w if span is not None and w > lean else None
    sy = height / h if height is not None and h > lean else None
    sx, sy = sx or sy, sy or sx  # one given: the figure's proportions
    assert sx is not None and sy is not None and E is not None
    area = A if A is not None else math.pi * d ** 2 / 4  # type: ignore[operator]
    loads = [float(v) for v in vals.get("P", "").split() if _is_number(v)]
    force: dict[int, list[float]] = {}
    for n, (k, a) in enumerate(read.loads):
        p = loads[min(n, len(loads) - 1)]
        f = force.setdefault(k, [0.0, 0.0])
        f[0] += _clean(p * math.cos(math.radians(a)))
        f[1] += _clean(p * math.sin(math.radians(a)))
    x0, y0 = min(xs), max(ys)
    return {"units": units, "E": E, "A": area, "notes": "",
            "nodes": [{"id": k + 1, "x": _clean((x - x0) * sx), "y": _clean((y0 - y) * sy),
                       "support": read.supports.get(k, Support.FREE).value,
                       "Fx": force.get(k, [0.0, 0.0])[0], "Fy": force.get(k, [0.0, 0.0])[1]}
                      for k, (x, y) in enumerate(read.joints)],
            "members": [{"i": i + 1, "j": j + 1, "E": E, "A": area} for i, j in read.members]}


def _is_number(s: str) -> bool:
    try:
        float(s)
    except ValueError:
        return False
    return True


def _clean(v: float) -> float:
    """Pixel round-off out: 11.98 -> 12, 1e-15 -> 0."""
    r = round(v, 1)
    return r if abs(v - r) < 0.05 * max(1.0, abs(v)) else round(v, 4)
