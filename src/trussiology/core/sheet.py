"""Problem sheets: split a PDF of exercises into problems, each with its text, its figures,
its parts (a., b., …) and the sheet's own answer (pure, no GUI).

A figure on a sheet is a drawing, so the model is never read from it: the user traces it (or
confirms an AI draft). Math typed in an equation font often comes out garbled in PDF text,
so the text is shown as a guide and every number is confirmed by the user."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path

from pypdf import PageObject, PdfReader
from pypdf._page import ImageFile

PROBLEM = re.compile(r"(?m)^\s*Problem\s+(\d+)\s*[.:]")
ANSWER = re.compile(r"\(\s*Ans\.?\s*(.*?)\)\s*$", re.S | re.M)
PART = re.compile(r"(?m)^\s*(?:\(?([a-h])[.)])\s+(.+)")

# Question kinds and the words that ask for them, in solving order. Each kind names the
# rule the guide explains (see KIND_RULES).
KINDS: list[tuple[str, tuple[str, ...]]] = [
    ("transformation", ("transformation matrix",)),
    ("element stiffness", ("element stiffness", "stiffness matri", "4×4", "4x4")),
    ("assembly", ("assemble", "structural matrix", "before applying")),
    ("determinant", ("determinant", "inverse")),
    ("given displacements", ("it is determined after solving", "solution for displacements",
                             "was obtained as")),
    ("displacements", ("displacement",)),
    ("stresses", ("stress", "strain")),
    ("forces", ("force in each", "element forces", "forces in each", "axial force",
                "member forces", "forces p")),
    ("reactions", ("reaction",)),
    ("equilibrium", ("equilibrium",)),
    ("temperature", ("temperature", "°c", "δt", "∆t")),
]


@dataclass
class Problem:
    number: int
    text: str
    answer: str = ""
    parts: list[tuple[str, str]] = field(default_factory=list)  # ("a", "Compute the …")
    figures: list[bytes] = field(default_factory=list)  # PNG bytes of each figure
    space: bool = False  # a 3D (space) truss

    @property
    def kinds(self) -> list[str]:
        return question_kinds(self.text)


@dataclass
class Sheet:
    title: str
    problems: list[Problem]
    source: Path | None = None


def question_kinds(text: str) -> list[str]:
    """What a problem asks for, in solving order (from its words)."""
    low = text.lower()
    return [kind for kind, words in KINDS if any(w in low for w in words)]


def _png(img: ImageFile) -> bytes:
    """A figure as PNG bytes (Tk shows PNG without extra libraries)."""
    out = io.BytesIO()
    if img.image is None:
        raise OSError("not an image pypdf can decode")
    img.image.convert("RGB").save(out, format="PNG")
    return out.getvalue()


def _drawn(page: PageObject) -> set[str]:
    """Names of the images the page's own content draws ('/Im1 Do')."""
    contents = page.get_contents()
    data = contents.get_data() if contents is not None else b""
    return {m.decode("latin-1") for m in re.findall(rb"/([^\s/\[\]()<>]+)\s+Do\b", data)}


def split(text: str) -> list[tuple[int, str, int]]:
    """(number, text, start offset) of each 'Problem N.' block in the sheet's text."""
    marks = list(PROBLEM.finditer(text))
    return [(int(m.group(1)), text[m.start():marks[k + 1].start() if k + 1 < len(marks)
                                       else len(text)].strip(), m.start())
            for k, m in enumerate(marks)]


def make_problem(number: int, text: str) -> Problem:
    answer = "; ".join(a for a in (" ".join(m.group(1).split()) for m in ANSWER.finditer(text))
                       if a)
    parts = [(m.group(1), " ".join(m.group(2).split())) for m in PART.finditer(text)]
    low = text.lower()
    space = any(w in low for w in ("space truss", "ball-joint", "ball–joint", "ball joint",
                                   "three-dimensional", "3d truss"))
    return Problem(number, text, answer, parts, space=space)


def read_sheet(path: str | Path) -> Sheet:
    """Read a PDF sheet: its title (the first line) and its problems with their figures.
    Figures on a page go to the problems that start on that page, in order; a page with
    figures but no new problem gives them to the problem still running."""
    reader = PdfReader(str(path))
    pages: list[tuple[str, list[bytes]]] = []
    seen: set[bytes] = set()  # a shared or repeated image (a logo, shared resources) once
    for page in reader.pages:
        images: list[bytes] = []
        drawn = _drawn(page)
        for img in page.images:
            if img.name.rsplit(".", 1)[0] not in drawn:  # listed in resources, not drawn here
                continue
            try:
                png = _png(img)
            except OSError:  # an image format Pillow cannot read: skip that figure
                continue
            if png not in seen:
                seen.add(png)
                images.append(png)
        pages.append((page.extract_text() or "", images))
    full = ""
    page_of: list[tuple[int, int]] = []  # (start offset of page, page index)
    for k, (text, _imgs) in enumerate(pages):
        page_of.append((len(full), k))
        full += text + "\n"
    title = next((ln.strip() for ln in full.splitlines()
                  if ln.strip() and not re.fullmatch(r"\d+\s*/\s*\d+", ln.strip())), "")
    blocks = split(full)
    problems = [make_problem(n, t) for n, t, _s in blocks]

    def page_at(offset: int) -> int:
        return max(k for start, k in page_of if start <= offset)

    starts = [page_at(s) for _n, _t, s in blocks]
    for k, (_text, imgs) in enumerate(pages):
        if not problems:
            break
        on_page = [i for i, p in enumerate(starts) if p == k]
        if not on_page:  # continued problem: the last one that started before this page
            before = [i for i, p in enumerate(starts) if p < k]
            on_page = before[-1:] if before else []
        for j, png in enumerate(imgs):
            if on_page:
                problems[on_page[min(j, len(on_page) - 1)]].figures.append(png)
    return Sheet(title, problems, Path(path))
