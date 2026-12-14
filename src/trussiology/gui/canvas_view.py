"""The drawing canvas: grid, truss layers, results layers, and the six tools."""

from __future__ import annotations

import math
import time
import tkinter as tk
from typing import TYPE_CHECKING

from ..core.formatting import num, signed
from ..core.geometry import span
from ..core.model import Member, Node, Support, Truss
from ..core.reporting import state
from ..core.results import Result
from ..core.support_shapes import symbol_angle
from . import theme
from .widgets.support_symbol import draw_support, support_box

if TYPE_CHECKING:
    from .app import MainWindow

HINTS = {
    "select": "Click to select, drag a node to move it, double-click to edit it.",
    "node": "Click to place a node. It snaps to the grid; hold Alt to place freely.",
    "member": "Drag from one node to another to join them (or click one, then the other).",
    "support": "Click a node to cycle Free → Roller (x) → Roller (y) → Normal (pin) → Fixed.",
    "load": "Click a node to add a load. Set its size and direction in the Loads list.",
    "delete": "Click a node, element, load or support to delete it. Right-click for more.",
}
DIAGRAMS = ("M", "V", "N", "None")  # frame internal-force diagram shown in Results
ALT = 0x20000  # Windows Tk modifier bits
SHIFT = 0x0001


class CanvasView(tk.Canvas):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, highlightthickness=0, background=theme.P["canvas"],
                         takefocus=True)
        self.app = app
        self.px = app.px
        self.anim_job: str | None = None
        self.anim_t0 = 0.0
        self.anim_kind = "Bounce"
        self.anim_moved: dict[int, tuple[float, float]] = {}  # support shift drawn so far
        self.anim_moving: tuple[list[int], list[Result | None], float] | None = None
        self.anim_load_at = (0.0, 0.0, 0.0)
        self.joint_for: int | None = None  # the joint whose force polygon is drawn
        self.joint_t0 = 0.0
        self.joint_job: str | None = None
        self.tag_bind("mechplay", "<Button-1>", lambda e: self._play_mechanism())
        self.scale_ = 30.0  # pixels per length unit
        self.ox = 0.0
        self.oy = 0.0
        self.fitted = False
        self.chain: int | None = None  # member tool: the node the next member starts at
        self.cursor: tuple[float, float] | None = None
        self.hover: tuple[str, int] | None = None
        # dragging: (node under the cursor, original x, y of every node that moves)
        self.drag: tuple[int, dict[int, tuple[float, float]]] | None = None
        self.picked: set[int] = set()  # box / shift-click selection of several nodes
        self.box: tuple[float, float] | None = None  # selection box start
        self.pan_from: tuple[int, int] | None = None
        self.press: tuple[int, int] | None = None  # element tool: where the button went down
        self.r = self.px(9)
        self.greeting: tuple[str, float] | None = None  # name, start time
        self.bind("<Configure>", lambda e: self.on_resize())
        self.bind("<Button-1>", self.on_click)
        self.bind("<B1-Motion>", self.on_drag)
        self.bind("<ButtonRelease-1>", self.on_release)
        self.bind("<Double-Button-1>", self.on_double)
        self.bind("<Motion>", self.on_motion)
        self.bind("<Leave>", lambda e: self._set_cursor(None))
        self.bind("<MouseWheel>", self.on_wheel)
        self.bind("<Button-2>", lambda e: setattr(self, "pan_from", (e.x, e.y)))
        self.bind("<B2-Motion>", self.on_pan)
        self.bind("<Button-3>", self.on_right_press)
        self.bind("<B3-Motion>", self.on_pan)
        self.bind("<ButtonRelease-3>", self.on_right_release)
        self.right_from: tuple[int, int] | None = None

    # ---------- transform ----------
    @property
    def truss(self) -> Truss:
        return self.app.truss

    def default_scale(self) -> float:
        return self.px(600) / (4 * self.truss.units.grid_major)

    def zoom_percent(self) -> int:
        return round(100 * self.scale_ / self.default_scale())

    def to_screen(self, x: float, y: float) -> tuple[float, float]:
        return self.ox + x * self.scale_, self.oy - y * self.scale_

    def to_world(self, sx: float, sy: float) -> tuple[float, float]:
        return (sx - self.ox) / self.scale_, (self.oy - sy) / self.scale_

    def on_resize(self) -> None:
        if not self.fitted:
            self.fit()
        else:
            self.redraw()

    def fit(self) -> None:
        w, h = max(self.winfo_width(), 200), max(self.winfo_height(), 200)
        nodes = self.truss.nodes
        if len(nodes) < 2 or span(self.truss) == 0:
            self.scale_ = self.default_scale()
            cx, cy = (nodes[0].x, nodes[0].y) if nodes else (0.0, 0.0)
        else:
            xs, ys = [n.x for n in nodes], [n.y for n in nodes]
            pad = self.px(150 if any(n.Fx or n.Fy for n in nodes) else 80)  # room for loads
            sx = (w - 2 * pad) / max(max(xs) - min(xs), 1e-12)
            sy = (h - 2 * pad) / max(max(ys) - min(ys), 1e-12)
            self.scale_ = max(min(sx, sy), 1e-9)
            cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
        self.ox = w / 2 - cx * self.scale_
        self.oy = h / 2 + cy * self.scale_
        self.fitted = self.winfo_width() > 1
        self.redraw()
        self.app.status_refresh()

    def on_wheel(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        f = 1.15 if e.delta > 0 else 1 / 1.15
        wx, wy = self.to_world(e.x, e.y)
        self.scale_ *= f
        self.ox = e.x - wx * self.scale_
        self.oy = e.y + wy * self.scale_
        self.redraw()
        self.app.status_refresh()

    def on_pan(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        if self.pan_from:
            self.ox += e.x - self.pan_from[0]
            self.oy += e.y - self.pan_from[1]
            self.pan_from = (e.x, e.y)
            self.redraw()

    # ---------- hit testing ----------
    def support_size(self) -> float:
        return self.px(16)

    def support_at(self, sx: float, sy: float) -> Node | None:
        """A supported node whose symbol (not the node itself) is under the cursor."""
        for n in self.truss.nodes:
            if n.support != Support.FREE:
                x0, y0, x1, y1 = support_box(*self.to_screen(n.x, n.y), self.support_size(),
                                             self._tilt(n))
                if x0 <= sx <= x1 and y0 <= sy <= y1 and self.node_at(sx, sy) is None:
                    return n
        return None

    def _tilt(self, n: Node) -> float:
        return symbol_angle(self.truss, n)

    def node_at(self, sx: float, sy: float) -> Node | None:
        best = None
        for n in self.truss.nodes:
            x, y = self.to_screen(n.x, n.y)
            d = math.hypot(sx - x, sy - y)
            if d <= self.r + self.px(5) and (best is None or d < best[0]):
                best = (d, n)
        return best[1] if best else None

    def member_at(self, sx: float, sy: float) -> Member | None:
        for m in self.truss.members:
            if not (self.truss.has_node(m.i) and self.truss.has_node(m.j)):
                continue
            a, b = self.truss.node(m.i), self.truss.node(m.j)
            if _seg_dist(sx, sy, *self.to_screen(a.x, a.y), *self.to_screen(b.x, b.y)) <= \
                    self.px(6):
                return m
        return None

    def load_at(self, sx: float, sy: float) -> Node | None:
        for n, (x0, y0, x1, y1) in self._load_arrows().items():
            if _seg_dist(sx, sy, x0, y0, x1, y1) <= self.px(6):
                return self.truss.node(n)
        return None

    def snap(self, sx: float, sy: float, state: int) -> tuple[float, float]:
        x, y = self.to_world(sx, sy)
        if self.chain is not None and state & SHIFT and self.truss.has_node(self.chain):
            a = self.truss.node(self.chain)
            raw = math.degrees(math.atan2(y - a.y, x - a.x)) % 360
            ang = math.radians(min(SNAP_ANGLES, key=lambda s: min(abs(raw - s),
                                                                  360 - abs(raw - s))))
            d = math.hypot(x - a.x, y - a.y)
            if not state & ALT:
                d = round(d / self.truss.units.grid_minor) * self.truss.units.grid_minor
            return a.x + d * math.cos(ang), a.y + d * math.sin(ang)
        if state & ALT or not self.app.snap.get():
            return x, y
        g = self.truss.units.grid_minor
        return round(x / g) * g, round(y / g) * g

    # ---------- events ----------
    def on_click(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        self.focus_set()
        app, tool = self.app, self.app.tool
        node = self.node_at(e.x, e.y)
        if tool == "select":
            member = None if node else self.member_at(e.x, e.y)
            if node and e.state & 0x0001:  # Shift: add to / remove from the selection
                self.picked ^= {node.id}
                app.select(("node", node.id) if node.id in self.picked else None)
                self.redraw()
                return
            if node:
                if node.id not in self.picked:
                    self.picked = {node.id}
                app.select(("node", node.id))
                t = self.truss
                self.drag = (node.id, {k: (t.node(k).x, t.node(k).y) for k in self.picked
                                       if t.has_node(k)})
            elif member:
                self.picked = set()
                app.select(("member", member.id))
            else:
                self.picked = set()
                self.box = (e.x, e.y)
                app.select(None)
        elif tool == "node":
            if node:
                app.select(("node", node.id))
            else:
                x, y = self.snap(e.x, e.y, e.state)
                app.add_node(x, y)
                self.pulse(*self.to_screen(x, y))
        elif tool == "member":
            self.press = (e.x, e.y)
            self.member_click(node, e)
        elif tool == "support":
            if node:
                app.select(("node", node.id))
                nid = node.id
                app.edit(lambda t: setattr(t.node(nid), "support", t.node(nid).support.next()),
                         "change support")
                self.pulse(*self.to_screen(node.x, node.y), big=True)
        elif tool == "load":
            if node:
                if not (node.Fx or node.Fy):
                    app.set_load(node.id, 0.0, -10.0)
                app.show_item("Loads", ("node", node.id))
        elif tool == "delete":
            sup = None if node else self.support_at(e.x, e.y)
            load = None if node or sup else self.load_at(e.x, e.y)
            member = None if node or sup or load else self.member_at(e.x, e.y)
            if sup:  # the symbol, not the node: remove only the support
                app.set_support(sup.id, Support.FREE)
            elif node:
                nid = node.id
                app.edit(lambda t: t.remove_node(nid), "delete node")
            elif load:
                lid = load.id
                app.edit(lambda t: (setattr(t.node(lid), "Fx", 0.0),
                                    setattr(t.node(lid), "Fy", 0.0)), "delete load")
            elif member:
                mid = member.id
                app.edit(lambda t: t.remove_member(mid), "delete element")

    PULSE_FRAMES = 12  # about 0.2 s

    def pulse(self, x: float, y: float, big: bool = False, k: int = 0) -> None:
        """A ring that grows and fades where a node snapped or a support was placed."""
        self.delete(f"pulse{x:.0f}_{y:.0f}")
        if k >= self.PULSE_FRAMES:
            return
        f = k / self.PULSE_FRAMES
        r = self.r + self.px((26 if big else 16) * f)
        self.create_oval(x - r, y - r, x + r, y + r, width=self.px(2.5 * (1 - f) + 0.5),
                         outline=theme.mix(theme.P["accent"], theme.P["canvas"], f),
                         tags=("pulse", f"pulse{x:.0f}_{y:.0f}"))
        self.after(self.ANIM_MS, self.pulse, x, y, big, k + 1)

    def on_right_press(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        self.pan_from = self.right_from = (e.x, e.y)

    def on_right_release(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        start, self.right_from = self.right_from, None
        if start and math.hypot(e.x - start[0], e.y - start[1]) <= self.px(4):
            self.context_menu(e)  # a right-click; a right-drag pans instead

    def context_menu(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        """Right-click: change or delete the support, load, node or element under the cursor."""
        app = self.app
        node = self.node_at(e.x, e.y) or self.support_at(e.x, e.y)
        load = None if node else self.load_at(e.x, e.y)
        member = None if node or load else self.member_at(e.x, e.y)
        m = tk.Menu(self, tearoff=False)
        if node:
            nid = node.id
            app.select(("node", nid))
            self.menu_var = tk.StringVar(self, node.support.value)  # kept alive for the menu
            for sup, label in ((Support.NORMAL, "Pin support"),
                               (Support.ROLLER_Y, "Roller (y) support"),
                               (Support.ROLLER_X, "Roller (x) support")):
                m.add_radiobutton(label=label, value=sup.value,
                                  variable=self.menu_var,
                                  command=lambda s=sup: app.set_support(nid, s))
            m.add_command(label="Delete support", command=lambda: app.set_support(
                nid, Support.FREE), state="normal" if node.support != Support.FREE
                else "disabled")
            m.add_separator()
            m.add_command(label="Delete load", command=lambda: app.set_load(nid, 0.0, 0.0),
                          state="normal" if node.Fx or node.Fy else "disabled")
            m.add_command(label="Delete node", command=lambda: app.delete_node(nid))
        elif load:
            lid = load.id
            m.add_command(label="Delete load", command=lambda: app.set_load(lid, 0.0, 0.0))
        elif member:
            mid = member.id
            app.select(("member", mid))
            m.add_command(label="Delete element", command=lambda: app.delete_element(mid))
        else:
            return
        m.tk_popup(e.x_root, e.y_root)

    def member_click(self, node: Node | None, e: tk.Event) -> None:  # type: ignore[type-arg]
        app = self.app
        start = self.chain if self.chain is not None and self.truss.has_node(self.chain) else None
        if node is not None:
            if start is None or node.id == start:
                self.chain = node.id
                self.redraw()
                return
            end = node.id
            app.edit(lambda t: _join(t, start, end, app.default_E, app.default_A), "add element")
            self.chain = end
            return
        x, y = self.snap(e.x, e.y, e.state)
        new_id = self.truss.next_node_id()

        def add(t: Truss) -> None:
            t.nodes.append(Node(new_id, x, y))
            if start is not None:
                _join(t, start, new_id, app.default_E, app.default_A)

        app.edit(add, "add node" if start is None else "add element")
        self.chain = new_id
        self.redraw()

    def on_drag(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        if self.app.tool == "member" and self.chain is not None:  # rubber band to the cursor
            node = self.node_at(e.x, e.y)
            self.cursor = self.to_screen(node.x, node.y) if node else self.to_screen(
                *self.snap(e.x, e.y, e.state))
            self.hover = ("node", node.id) if node else None
            self.redraw()
            return
        if self.app.tool == "select" and self.box:
            self.redraw()
            self.create_rectangle(*self.box, e.x, e.y, outline=theme.P["accent"], dash=(4, 3),
                                  tags="box")
            return
        if self.app.tool != "select" or not self.drag:
            return
        anchor, start = self.drag
        n = self.truss.node(anchor)
        nx, ny = self.snap(e.x, e.y, e.state)
        dx, dy = nx - start[anchor][0], ny - start[anchor][1]
        for k, (x0, y0) in start.items():  # the whole selection moves with the anchor
            self.truss.node(k).x, self.truss.node(k).y = x0 + dx, y0 + dy
        self.cursor = (e.x, e.y)
        self.redraw()
        u = self.truss.units.length
        tx = self.create_text(e.x + self.px(14), e.y - self.px(14), anchor="sw",
                              text=f"({num(n.x)}, {num(n.y)}) {u}", fill=theme.P["text"],
                              font=theme.NUM, tags="tip")
        bb = self.bbox(tx)
        self.create_rectangle(bb[0] - 4, bb[1] - 2, bb[2] + 4, bb[3] + 2, fill=theme.P["panel"],
                              outline=theme.P["border"], tags="tip")
        self.tag_raise(tx)

    def on_release(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        press, self.press = self.press, None
        if self.app.tool == "member" and press and self.chain is not None and \
                math.hypot(e.x - press[0], e.y - press[1]) > self.px(8):
            # dragged from node i: join to the node under the cursor (or a new node there)
            node = self.node_at(e.x, e.y)
            if node is None or node.id != self.chain:
                self.member_click(node, e)
            self.chain = None  # a drag makes one element; the next drag starts fresh
            self.redraw()
            return
        if self.box:
            (bx, by), self.box = self.box, None
            x0, x1 = sorted((bx, e.x))
            y0, y1 = sorted((by, e.y))
            self.picked = {n.id for n in self.truss.nodes
                           if x0 <= self.to_screen(n.x, n.y)[0] <= x1
                           and y0 <= self.to_screen(n.x, n.y)[1] <= y1}
            if len(self.picked) == 1:
                self.app.select(("node", next(iter(self.picked))))
            self.redraw()
            return
        if not self.drag:
            return
        _anchor, start = self.drag
        self.drag = None
        moved = {k: (self.truss.node(k).x, self.truss.node(k).y) for k in start}
        for k, (x0, y0) in start.items():  # restore, then record the move as one edit
            self.truss.node(k).x, self.truss.node(k).y = x0, y0
        if moved != start:
            def move(t: Truss) -> None:
                for k, (x, y) in moved.items():
                    t.node(k).x, t.node(k).y = x, y
            self.app.edit(move, "move node" if len(moved) == 1 else "move nodes")
        else:
            self.redraw()

    def on_double(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        node = self.node_at(e.x, e.y)
        member = None if node else self.member_at(e.x, e.y)
        if node:
            step = ("Loads" if node.Fx or node.Fy else
                    "Supports" if node.support != Support.FREE else "Nodes")
            if self.app.tool == "support":
                step = "Supports"
            self.app.show_item(step, ("node", node.id))
        elif member:
            self.app.show_item("Elements", ("member", member.id))

    def on_motion(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        node = self.node_at(e.x, e.y)
        member = None if node else self.member_at(e.x, e.y)
        hover = ("node", node.id) if node else ("member", member.id) if member else None
        self.cursor = self.to_screen(*self.snap(e.x, e.y, e.state)) if not node else (
            self.to_screen(node.x, node.y))
        if hover != self.hover or self.app.tool == "member":
            self.hover = hover
            self.redraw()

    def _set_cursor(self, c: tuple[float, float] | None) -> None:
        self.cursor = c
        self.hover = None
        self.redraw()

    def cancel(self) -> None:
        self.chain = None
        self.box = None
        if self.drag:
            for k, (x0, y0) in self.drag[1].items():
                self.truss.node(k).x, self.truss.node(k).y = x0, y0
            self.drag = None
        else:
            self.picked = set()
        self.redraw()

    # ---------- drawing ----------
    def redraw(self) -> None:
        P = theme.P
        self.delete("all")
        self.configure(background=P["canvas"])
        if self.app.show_grid.get():
            self.draw_grid()
        t = self.truss
        bad_nodes = {i.node_id for i in self.app.issues if i.severity == "error" and i.node_id}
        bad_members = {i.member_id for i in self.app.issues
                       if i.severity == "error" and i.member_id}
        sel = self.app.selection
        ids = {n.id for n in t.nodes}
        valid_members = [m for m in t.members if m.i in ids and m.j in ids]

        s = self.support_size()
        for n in t.nodes:  # under the elements, so the bars sit on the brackets
            x, y = self.to_screen(n.x, n.y)
            draw_support(self, x, y, n.support, self.r, s, P["text"], P["panel"],
                         tag=("support", f"sup{n.id}"), angle=self._tilt(n))
            for dx, dy, k in ((-1, 0, n.kx), (0, 1, n.ky)):  # spring: zigzag to the ground
                if k:
                    pts = [(x + dx * s * d + dy * s * 0.5 * w, y + dy * s * d - dx * s * 0.5 * w)
                           for d, w in ((0.8, 0), (1.2, 1), (1.6, -1), (2.0, 1), (2.4, -1),
                                        (2.8, 0), (3.2, 0))]
                    self.create_line(pts, fill=P["text"], width=1.5, tags="support")
                    ex, ey = pts[-1]
                    self.create_line(ex - dy * s, ey - dx * s, ex + dy * s, ey + dx * s,
                                     fill=P["text"], width=2, tags="support")
        for m in valid_members:
            a, b = t.node(m.i), t.node(m.j)
            xa, ya = self.to_screen(a.x, a.y)
            xb, yb = self.to_screen(b.x, b.y)
            if sel == ("member", m.id):
                self.create_line(xa, ya, xb, yb, fill=P["accent"], width=self.px(18),
                                 capstyle="round")
            elif self.hover == ("member", m.id):
                self.create_line(xa, ya, xb, yb, fill=P["accent"], width=self.px(16),
                                 capstyle="round")
            if m.id in bad_members:
                self.create_line(xa, ya, xb, yb, fill=P["danger"], width=self.px(16),
                                 dash=(6, 4))
            self.draw_bar(xa, ya, xb, yb, self.FRAME if m.frame else None)
        joined = {k for m in valid_members for k in (m.i, m.j)}
        self.draw_collars([n for n in t.nodes if n.id in joined])
        self.draw_hinges(valid_members)

        result = self.app.result
        if result and self.app.tab == "Results":
            self.draw_results(valid_members)
        if self.app.mechanism:
            self.draw_mechanism()
        if self.app.show_dims.get():
            if self.app.tab == "Model":
                self.draw_dimensions()
            self.draw_rulers()

        self.draw_loads()

        if self.app.tool == "member" and self.chain is not None and t.has_node(self.chain) \
                and self.cursor:
            a = t.node(self.chain)
            xa, ya = self.to_screen(a.x, a.y)
            self.create_line(xa, ya, *self.cursor, fill=P["accent"], width=self.px(3),
                             dash=(6, 4))
        for n in t.nodes:
            x, y = self.to_screen(n.x, n.y)
            r = self.r
            if sel == ("node", n.id) or n.id in self.picked:
                self.create_oval(x - r - 4, y - r - 4, x + r + 4, y + r + 4,
                                 outline=P["accent"], width=3)
            elif self.hover == ("node", n.id) or (self.app.tool == "member" and
                                                  self.chain == n.id):
                self.create_oval(x - r - 3, y - r - 3, x + r + 3, y + r + 3,
                                 outline=P["accent"], width=1 if self.app.tool != "member"
                                 else 2)
            if n.id in bad_nodes:
                self.create_oval(x - r - 7, y - r - 7, x + r + 7, y + r + 7,
                                 outline=P["danger"], width=2, dash=(4, 3))
            self.create_oval(x - r, y - r, x + r, y + r, fill=P["panel"], outline=P["ring"],
                             width=1.5, tags="nodemark")
            self.create_text(x, y, text=str(n.id), fill=P["text"], font=("Segoe UI", 9, "bold"),
                             tags="nodemark")
        self.draw_overlay()
        if result and self.app.tab == "Results" and sel and sel[0] == "node" \
                and t.has_node(sel[1]):
            if self.joint_for != sel[1]:
                self.joint_for, self.joint_t0 = sel[1], time.perf_counter()
            self.draw_joint_polygon()
        else:
            self.joint_for = None
        if self.anim_job:  # a redraw during an animation: the next frame moves things again
            self.anim_moved = {}
            self.itemconfigure("bar", state="hidden")
            self.itemconfigure("nodemark", state="hidden")
            if self.anim_kind == "Moving load":  # it is analysed alone, without these
                self.itemconfigure("nodeload", state="hidden")

    def draw_grid(self) -> None:
        P = theme.P
        w, h = self.winfo_width(), self.winfo_height()
        u = self.truss.units
        x0, y1 = self.to_world(0, 0)
        x1, y0 = self.to_world(w, h)
        for g, color in ((u.grid_minor, P["grid_minor"]), (u.grid_major, P["grid_major"])):
            if g * self.scale_ < self.px(8):
                continue
            k = math.floor(x0 / g)
            while k * g <= x1:
                sx, _ = self.to_screen(k * g, 0)
                self.create_line(sx, 0, sx, h, fill=color)
                k += 1
            k = math.floor(y0 / g)
            while k * g <= y1:
                _, sy = self.to_screen(0, k * g)
                self.create_line(0, sy, w, sy, fill=color)
                k += 1

    def draw_dimensions(self) -> None:
        """Dimension chains: node x spacings under the truss, y spacings left of it."""
        P, f = theme.P, theme.CAPTION
        nodes = self.truss.nodes
        if len(nodes) < 2:
            return
        unit = self.truss.units.length
        tol = 1e-9 * max(1.0, max(abs(v) for n in nodes for v in (n.x, n.y)))

        def distinct(vals: list[float]) -> list[float]:
            out: list[float] = []
            for v in sorted(vals):
                if not out or v - out[-1] > tol:
                    out.append(v)
            return out

        xs, ys = distinct([n.x for n in nodes]), distinct([n.y for n in nodes])
        pts = [self.to_screen(n.x, n.y) for n in nodes]
        below = max(p[1] for p in pts) + self.support_size() * 4.2
        left = min(p[0] for p in pts) - self.px(70)
        tick = self.px(5)

        def dim(a: tuple[float, float], b: tuple[float, float], text: str,
                vertical: bool) -> None:
            self.create_line(*a, *b, fill=P["text2"], arrow="both", arrowshape=(6, 7, 3))
            for x, y in (a, b):
                if vertical:
                    self.create_line(x - tick, y, x + tick, y, fill=P["text2"])
                else:
                    self.create_line(x, y - tick, x, y + tick, fill=P["text2"])
            mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
            tid = self.create_text(mx, my, text=text, fill=P["text"], font=f,
                                   angle=90 if vertical else 0)
            bb = self.bbox(tid)
            self.tag_lower(self.create_rectangle(bb[0] - 2, bb[1], bb[2] + 2, bb[3],
                                                 fill=P["canvas"], outline=""), tid)

        for v0, v1 in zip(xs, xs[1:], strict=False):
            a, b = self.to_screen(v0, 0)[0], self.to_screen(v1, 0)[0]
            if b - a > self.px(24):
                dim((a, below), (b, below), f"{num(v1 - v0)} {unit}", False)
        for v0, v1 in zip(ys, ys[1:], strict=False):
            a, b = self.to_screen(0, v0)[1], self.to_screen(0, v1)[1]
            if a - b > self.px(24):
                dim((left, a), (left, b), f"{num(v1 - v0)} {unit}", True)

    def draw_rulers(self) -> None:
        """Axis rulers along the bottom and left edges, labelled at the major grid lines."""
        P, f = theme.P, theme.CAPTION
        w, h = self.winfo_width(), self.winfo_height()
        bw, lw = self.px(20), self.px(40)
        self.create_rectangle(0, h - bw, w, h, fill=P["panel"], outline=P["border"])
        self.create_rectangle(0, 0, lw, h - bw, fill=P["panel"], outline=P["border"])
        x0, y1 = self.to_world(lw, 0)
        x1, y0 = self.to_world(w, h - bw)
        g = self.truss.units.grid_major
        while g * self.scale_ < self.px(60):  # keep labels apart when zoomed out
            g *= 2
        k = math.ceil(x0 / g)
        while k * g <= x1:
            sx, _ = self.to_screen(k * g, 0)
            self.create_line(sx, h - bw, sx, h - bw + self.px(5), fill=P["text2"])
            self.create_text(sx + 2, h - bw / 2 + 2, text=num(k * g), anchor="w",
                             fill=P["text2"], font=f)
            k += 1
        k = math.ceil(y0 / g)
        while k * g <= y1:
            _, sy = self.to_screen(0, k * g)
            self.create_line(lw - self.px(5), sy, lw, sy, fill=P["text2"])
            self.create_text(lw - self.px(7), sy, text=num(k * g), anchor="e",
                             fill=P["text2"], font=f)
            k += 1
        self.create_text(w - 4, h - bw / 2, text=self.truss.units.length, anchor="e",
                         fill=P["text2"], font=f)

    def _load_arrows(self) -> dict[int, tuple[float, float, float, float]]:
        """node id -> (tail x, tail y, head x, head y): starts at the node, points the way
        the force acts."""
        loaded = [n for n in self.truss.nodes if n.Fx or n.Fy]
        if not loaded:
            return {}
        fmax = max(math.hypot(n.Fx, n.Fy) for n in loaded)
        out = {}
        for n in loaded:
            mag = math.hypot(n.Fx, n.Fy)
            length = self.px(40) + self.px(40) * mag / fmax  # between 40 and 80 px
            dx, dy = n.Fx / mag, -n.Fy / mag  # screen y points down
            x, y = self.to_screen(n.x, n.y)
            tx, ty = x + dx * (self.r + 2), y + dy * (self.r + 2)
            out[n.id] = (tx, ty, tx + dx * length, ty + dy * length)
        return out

    def draw_hinges(self, members: list[Member]) -> None:
        """A small open circle just inside each pinned frame end."""
        P, r = theme.P, self.px(5)
        for m in members:
            if not m.frame:
                continue
            a, b = self.truss.node(m.i), self.truss.node(m.j)
            xa, ya = self.to_screen(a.x, a.y)
            xb, yb = self.to_screen(b.x, b.y)
            L = math.hypot(xb - xa, yb - ya) or 1.0
            d = self.r + self.px(12)
            for pinned, (x, y), sgn in ((m.hinge_i, (xa, ya), 1), (m.hinge_j, (xb, yb), -1)):
                if pinned and L > 2 * d:
                    cx, cy = x + sgn * (xb - xa) / L * d, y + sgn * (yb - ya) / L * d
                    self.create_oval(cx - r, cy - r, cx + r, cy + r, fill=P["canvas"],
                                     outline=P["text"], width=self.px(2))

    def draw_member_loads(self) -> None:
        """Loads along frame elements (active case): a row of arrows whose lengths follow
        w from node i to node j, with a line joining their tails."""
        P, t = theme.P, self.truss
        loads = [w for w in t.member_loads if w.case == t.case and
                 any(m.id == w.member for m in t.members)]
        if not loads:
            return
        wmax = max(max(abs(w.w1), abs(w.w2)) for w in loads) or 1.0
        unit = f"{t.units.force}/{t.units.length}"
        for w in loads:
            m = t.member(w.member)
            if not (t.has_node(m.i) and t.has_node(m.j)):
                continue
            a, b = t.node(m.i), t.node(m.j)
            xa, ya = self.to_screen(a.x, a.y)
            xb, yb = self.to_screen(b.x, b.y)
            ang = math.radians(w.angle + (math.degrees(math.atan2(b.y - a.y, b.x - a.x))
                                          if w.local else 0.0))
            dx, dy = math.cos(ang), -math.sin(ang)  # screen y points down
            tails = []
            for k in range(9):
                f = k / 8
                val = w.w1 + (w.w2 - w.w1) * f
                size = self.px(12) + self.px(30) * abs(val) / wmax
                sx, sy = xa + (xb - xa) * f, ya + (yb - ya) * f
                sgn = 1 if val >= 0 else -1
                tail = (sx - sgn * dx * size, sy - sgn * dy * size)
                tails.append(tail)
                if val:
                    self.create_line(*tail, sx - sgn * dx * self.px(3), sy - sgn * dy * self.px(3),
                                     fill=P["load"], width=self.px(2), arrow="last",
                                     arrowshape=(7, 8, 3))
            self.create_line(*[v for p in tails for v in p], fill=P["load"], width=self.px(2))
            text = num(w.w1) if w.w1 == w.w2 else f"{num(w.w1)} → {num(w.w2)}"
            mx, my = tails[4]
            self.create_text(mx - dx * self.px(10), my - dy * self.px(10), fill=P["load"],
                             text=f"{text} {unit}", font=theme.CAPTION)

    def draw_diagrams(self, members: list[Member]) -> None:
        """N, V or M along each frame element, offset across it; M is drawn on the tension
        side, N and V on the element's left (local +y) when positive."""
        res, kind = self.app.result, self.app.diagram.get()
        if res is None or kind not in ("N", "V", "M") or not res.diagrams:
            return
        P, t = theme.P, self.truss
        unit = t.units.force + (f"·{t.units.length}" if kind == "M" else "")
        big = max((abs(v) for d in res.diagrams.values() for v in getattr(d, kind)),
                  default=0.0)
        if not big:
            return
        scale = self.px(55) / big
        color = {"N": P["tension"], "V": P["deformed"], "M": P["accent"]}[kind]
        for m in members:
            d = res.diagrams.get(m.id)
            if d is None:
                continue
            a, b = t.node(m.i), t.node(m.j)
            xa, ya = self.to_screen(a.x, a.y)
            xb, yb = self.to_screen(b.x, b.y)
            L = d.x[-1] or 1.0
            ln = math.hypot(xb - xa, yb - ya) or 1.0
            ox, oy = (yb - ya) / ln, -(xb - xa) / ln  # local +y on screen (y down)
            sgn = -1 if kind == "M" else 1  # M > 0 sags: drawn on the local −y side
            pts = []
            for x, v in zip(d.x, getattr(d, kind), strict=True):
                f = x / L
                sx, sy = xa + (xb - xa) * f, ya + (yb - ya) * f
                pts.append((sx + sgn * ox * v * scale, sy + sgn * oy * v * scale))
            poly = [(xa, ya), *pts, (xb, yb)]
            self.create_polygon(*[c for p in poly for c in p], fill=color, stipple="gray25",
                                outline="")
            self.create_line(*[c for p in pts for c in p], fill=color, width=self.px(2))
            xp, vp = d.peak(kind)
            if vp:
                f = xp / L
                sx, sy = xa + (xb - xa) * f, ya + (yb - ya) * f
                px_, py_ = sx + sgn * ox * vp * scale, sy + sgn * oy * vp * scale
                k = 1 if vp * sgn > 0 else -1
                self.create_text(px_ + k * ox * self.px(10), py_ + k * oy * self.px(10),
                                 text=f"{kind} {signed(vp)} {unit}", fill=color,
                                 font=theme.CAPTION)

    def draw_loads(self) -> None:
        P = theme.P
        f = self.truss.units.force
        self.draw_member_loads()
        for nid, (x0, y0, x1, y1) in self._load_arrows().items():
            n = self.truss.node(nid)
            self.create_line(x0, y0, x1, y1, fill=P["load"], width=self.px(4), arrow="last",
                             arrowshape=(self.px(13), self.px(15), self.px(7)), tags="nodeload")
            # value pill just past the arrowhead, like a tag hanging off the force
            mag = math.hypot(n.Fx, n.Fy)
            d = math.hypot(x1 - x0, y1 - y0) or 1
            ux, uy = (x1 - x0) / d, (y1 - y0) / d
            tid = self.create_text(x1, y1, text=f"{num(mag)} {f}", fill="#ffffff",
                                   font=theme.UI_BOLD, tags="nodeload")
            bb = self.bbox(tid)
            w2 = (bb[2] - bb[0]) / 2 + self.px(9)
            h2 = (bb[3] - bb[1]) / 2 + self.px(2)
            gap = abs(ux) * w2 + abs(uy) * h2 + self.px(4)  # clear of the arrowhead
            px_, py_ = x1 + ux * gap, y1 + uy * gap
            self.coords(tid, px_, py_)
            r = self.create_polygon(_pill(px_, py_, w2, h2), smooth=True, fill=P["load"],
                                    outline="", tags="nodeload")
            self.tag_raise(tid, r)

    STEEL = "#8a939c"  # bare steel, blue-grey
    FRAME = "#5d6f86"  # frame elements: a deeper blue-grey, so they read apart from bars
    # (width, shade, offset): shade < 0 darkens, > 0 lightens; the lighter, narrower layers
    # sit towards the top-left, so the bar reads as a round tube lit from there
    TUBE = [(12, -0.70, 0.0), (10, -0.40, 0.5), (8, -0.12, 1.0), (6, 0.12, 1.5),
            (4, 0.38, 2.0), (1.8, 0.75, 2.5)]

    def draw_bar(self, xa: float, ya: float, xb: float, yb: float,
                 body: str | None = None) -> None:
        """An element drawn as a round steel tube (circular hollow section), shaded across
        its width; body tints it (utilisation or force colour in Results)."""
        body = body or self.STEEL
        L = math.hypot(xb - xa, yb - ya) or 1.0
        nx, ny = -(yb - ya) / L, (xb - xa) / L
        if nx + ny > 0:  # normal towards the light, up and to the left on screen
            nx, ny = -nx, -ny
        for w, shade, off in self.TUBE:
            color = theme.mix(body, "#000000" if shade < 0 else "#ffffff", abs(shade))
            d = self.px(off)
            self.create_line(xa + nx * d, ya + ny * d, xb + nx * d, yb + ny * d, fill=color,
                             width=max(1, self.px(w) if w > 2 else round(w * self.app.dpi)),
                             capstyle="round", tags="bar")

    def draw_collars(self, nodes: list[Node]) -> None:
        """A welded collar where tubes meet, under the node marker."""
        r = self.r + self.px(4)
        for n in nodes:
            x, y = self.to_screen(n.x, n.y)
            self.create_oval(x - r, y - r, x + r, y + r, fill=theme.mix(self.STEEL, "#000000", 0.1),
                             outline=theme.mix(self.STEEL, "#000000", 0.7), width=self.px(2),
                             tags="bar")

    ANIM_MS = 16  # about 60 frames a second
    ANIM_SECONDS = 2.5  # load ramp: the load goes on gradually, like a slow test, then stays
    BOUNCE_SECONDS = 2.0  # one bounce between the unloaded and the deflected shape
    MODE_SECONDS = 2.0  # one swing of a buckling mode or a mechanism
    DRIVE_SECONDS = 6.0  # the moving load crosses the deck
    FLOW_PX = 11  # dash period of the force-flow marks

    def toggle_animation(self, kind: str | None = None) -> bool:
        """Start or stop an animation; returns True while it runs. kind: "Bounce",
        "Load ramp", "Moving load", "mode" (a buckling mode) or "mechanism"; None takes the
        buckling mode when one is shown, else the toolbar's choice."""
        if self.anim_job:
            self.stop_animation()
            return False
        self.anim_kind = kind or ("mode" if self.app.mode_u else self.app.anim_kind.get())
        self.anim_moving = None
        if self.anim_kind == "Moving load":
            from ..core.influence import deck_nodes, unit_results

            deck = deck_nodes(self.truss, "bottom")
            if len(deck) < 2:
                self.app.toast("A moving load needs two or more nodes on the bottom chord.")
                return False
            size = max((abs(n.Fy) for n in self.truss.nodes), default=0.0) or 1.0
            self.anim_moving = (deck, unit_results(self.truss, deck), size)
        self.anim_t0 = time.perf_counter()
        self.anim_job = self.after(self.ANIM_MS, self._animate)
        self.redraw()  # with anim_job set: no static deflected shape; tubes and labels hidden
        return True

    def stop_animation(self) -> None:
        if self.anim_job:
            self.after_cancel(self.anim_job)
            self.anim_job = None
            self.redraw()

    def _frame_state(self, t: float) -> tuple[dict[int, tuple[float, float]],
                                              dict[int, float] | None, str, bool]:
        """(node displacements, element forces or None, label, finished) at time t."""
        kind, res = self.anim_kind, self.app.result
        if kind == "mechanism":
            mech = self.app.mechanism
            assert mech is not None
            amp = max(0.08 * span(self.truss), self.px(40) / self.scale_)
            f = amp * math.sin(2 * math.pi * t / self.MODE_SECONDS)
            return ({k: (f * du, f * dv) for k, (du, dv) in mech.mode.items()}, None,
                    "How the truss can move: it needs another member or support", False)
        assert res is not None
        k = self.app.deform_scale
        if kind == "mode":
            f = k * math.sin(2 * math.pi * t / self.MODE_SECONDS)
            u = self.app.mode_u or {}
            return ({n: (f * a, f * b) for n, (a, b) in u.items()}, None, self.app.mode_label,
                    False)
        if kind == "Moving load":
            assert self.anim_moving is not None
            deck, results, size = self.anim_moving
            pos = (t / self.DRIVE_SECONDS) % 1.0 * (len(deck) - 1)
            j = min(int(pos), len(deck) - 2)
            w = pos - j
            u: dict[int, tuple[float, float]] = {}
            P: dict[int, float] = {}
            for r, wt in ((results[j], 1 - w), (results[j + 1], w)):
                if r is None or not wt:
                    continue
                for n, (a, b) in r.u.items():
                    ua, ub = u.get(n, (0.0, 0.0))
                    u[n] = (ua + wt * size * k * a, ub + wt * size * k * b)
                for m, p in r.P.items():
                    P[m] = P.get(m, 0.0) + wt * size * p
            na, nb = self.truss.node(deck[j]), self.truss.node(deck[j + 1])
            self.anim_load_at = (na.x + w * (nb.x - na.x), na.y + w * (nb.y - na.y), size)
            return u, P, f"Moving load {num(size)} {self.truss.units.force} at x = " \
                f"{num(self.anim_load_at[0])} {self.truss.units.length}", False
        if kind == "Load ramp":
            s = min(1.0, t / self.ANIM_SECONDS)
            f = s * s * (3 - 2 * s)
            return ({n: (f * k * a, f * k * b) for n, (a, b) in res.u.items()},
                    {m: f * p for m, p in res.P.items()}, f"Load applied {round(100 * f)} %",
                    s >= 1)
        f = 0.5 - 0.5 * math.cos(2 * math.pi * t / self.BOUNCE_SECONDS)  # Bounce
        return ({n: (f * k * a, f * k * b) for n, (a, b) in res.u.items()}, res.P,
                f"Deflection ×{num(self.app.deform_scale)}", False)

    def _animate(self) -> None:
        """One frame: the shape, coloured by force (thicker = larger), with flow marks moving
        out of tension elements and into compression ones; supports move with their node."""
        P = theme.P
        t = time.perf_counter() - self.anim_t0
        u, forces, label, done = self._frame_state(t)
        tr = self.truss
        self.delete("anim")
        pos = {n.id: self.to_screen(n.x + u.get(n.id, (0, 0))[0], n.y + u.get(n.id, (0, 0))[1])
               for n in tr.nodes}
        for n in tr.nodes:  # supports ride along with their node
            x0, y0 = self.to_screen(n.x, n.y)
            dx, dy = pos[n.id][0] - x0, pos[n.id][1] - y0
            ox, oy = self.anim_moved.get(n.id, (0.0, 0.0))
            if (dx, dy) != (ox, oy):
                self.move(f"sup{n.id}", dx - ox, dy - oy)
                self.anim_moved[n.id] = (dx, dy)
        pmax = max((abs(p) for p in (forces or {}).values()), default=0.0)
        full = max((abs(p) for p in (self.app.result.P.values() if self.app.result else ())),
                   default=0.0) or pmax
        ids = {n.id for n in tr.nodes}
        flow = self.app.show_flow.get() and forces is not None
        mech = self.anim_kind == "mechanism"
        for m in tr.members:
            if m.i not in ids or m.j not in ids:
                continue
            (xa, ya), (xb, yb) = pos[m.i], pos[m.j]
            a0, b0 = self.to_screen(tr.node(m.i).x, tr.node(m.i).y), self.to_screen(
                tr.node(m.j).x, tr.node(m.j).y)
            self.create_line(*a0, *b0, fill=P["initial"], dash=(4, 4), tags="anim")
            p = (forces or {}).get(m.id, 0.0)
            if forces is None:
                color = P["danger"] if mech else P["deformed"]
                width = self.px(3)
            elif not full or abs(p) < 1e-9 * full:
                color, width = P["initial"], self.px(2)
            else:
                color = theme.mix(P["initial"], P["tension"] if p > 0 else P["compression"],
                                  min(1.0, 0.35 + 0.65 * abs(p) / full))
                width = self.px(2 + 6 * abs(p) / full)
            self.create_line(xa, ya, xb, yb, fill=color, width=width, capstyle="round",
                             tags="anim")
            if flow and full and abs(p) >= 1e-9 * full:
                mx, my = (xa + xb) / 2, (ya + yb) / 2
                step = self.px(self.FLOW_PX)
                shift = (t * self.px(40)) % step  # marks move 40 px a second
                off = (step - shift) % step if p > 0 else shift  # out in tension, in otherwise
                for ex, ey in ((xa, ya), (xb, yb)):
                    self.create_line(mx, my, ex, ey, fill=theme.mix(color, "#ffffff", 0.7),
                                     width=self.px(1.5), dash=(2, step - 2), dashoffset=off,
                                     capstyle="round", tags="anim")
        for n in tr.nodes:
            x, y = pos[n.id]
            r = self.r
            self.create_oval(x - r, y - r, x + r, y + r, fill=P["panel"], outline=P["ring"],
                             width=1.5, tags="anim")
            self.create_text(x, y, text=str(n.id), fill=P["text"],
                             font=("Segoe UI", 9, "bold"), tags="anim")
        if self.anim_kind == "Moving load":
            lx, ly, _size = self.anim_load_at
            x, y = self.to_screen(lx, ly)
            y += self.py_load_offset(u, lx)
            self.create_line(x, y - self.px(60), x, y - self.r - self.px(2), fill=P["load"],
                             width=self.px(3), arrow="last", arrowshape=(12, 14, 6),
                             tags="anim")
        self.create_text(self.winfo_width() - self.px(16), self.px(40), anchor="ne",
                         tags="anim", fill=P["danger"] if mech else P["deformed"],
                         font=theme.UI_BOLD, text=label)
        if done:  # fully loaded: keep the final shape, like the truss
            self.anim_job = None
            self.app.anim_button.configure(text="↻ Replay")
            return
        self.anim_job = self.after(self.ANIM_MS, self._animate)

    def py_load_offset(self, u: dict[int, tuple[float, float]], x: float) -> float:
        """Screen drop of the deck under a moving load at x (follows the deflected deck)."""
        assert self.anim_moving is not None
        deck = self.anim_moving[0]
        xs = [self.truss.node(k).x for k in deck]
        vs = [u.get(k, (0.0, 0.0))[1] for k in deck]
        for k in range(len(xs) - 1):
            if xs[k] <= x <= xs[k + 1]:
                w = (x - xs[k]) / ((xs[k + 1] - xs[k]) or 1.0)
                return -(vs[k] + w * (vs[k + 1] - vs[k])) * self.scale_
        return 0.0

    def draw_results(self, members: list[Member]) -> None:
        P = theme.P
        res = self.app.result
        assert res is not None
        t = self.truss
        k = self.app.deform_scale
        pmax = max((abs(p) for p in res.P.values()), default=0.0)
        for m in members:  # colour by force: light for small forces, full colour for the largest
            p = res.P.get(m.id, 0.0)
            a, b = t.node(m.i), t.node(m.j)
            xa, ya = self.to_screen(a.x, a.y)
            xb, yb = self.to_screen(b.x, b.y)
            pcr_ratio = res.buckling.get(m.id, (0.0, 0.0))[1]
            if pcr_ratio >= 1:  # buckles: red dashed halo
                self.create_line(xa, ya, xb, yb, fill=P["danger"], width=self.px(12),
                                 dash=(6, 4))
            ratio = res.check_ratio(m.id)
            if ratio is not None:  # utilisation check on: green / amber / red
                self.draw_bar(xa, ya, xb, yb, theme.check_color(ratio))
            elif self.app.color_force.get() and pmax and p:
                full = P["tension"] if p > 0 else P["compression"]
                color = theme.mix(P["initial"], full, 0.25 + 0.75 * abs(p) / pmax)
                self.draw_bar(xa, ya, xb, yb, color)
        self.draw_diagrams(members)
        shape = self.app.mode_u or res.u  # a buckling mode replaces the analysed shape
        if self.app.show_deformed.get() and not self.anim_job:
            for m in members:
                a, b = t.node(m.i), t.node(m.j)
                ua, ub = shape.get(a.id, (0, 0)), shape.get(b.id, (0, 0))
                xa, ya = self.to_screen(a.x + k * ua[0], a.y + k * ua[1])
                xb, yb = self.to_screen(b.x + k * ub[0], b.y + k * ub[1])
                self.create_line(xa, ya, xb, yb, fill=P["deformed"], width=self.px(2),
                                 dash=(8, 5))
            for n in t.nodes:
                du, dv = shape.get(n.id, (0.0, 0.0))
                if du or dv:
                    x, y = self.to_screen(n.x + k * du, n.y + k * dv)
                    self.create_oval(x - 3, y - 3, x + 3, y + 3, outline=P["deformed"])
                    self.create_text(x + self.px(8), y + self.px(14), anchor="nw",
                                     text=f"u {num(du)}\nv {num(dv)} {t.units.length}",
                                     fill=P["deformed"], font=theme.CAPTION)
        # force arrows near each end: outward for tension, inward for compression
        for m in members:
            p = res.P.get(m.id, 0.0)
            if p == 0:
                continue
            a, b = t.node(m.i), t.node(m.j)
            xa, ya = self.to_screen(a.x, a.y)
            xb, yb = self.to_screen(b.x, b.y)
            L = math.hypot(xb - xa, yb - ya)
            if L < self.px(70):
                continue
            ux, uy = (xb - xa) / L, (yb - ya) / L
            color = P["tension"] if p > 0 else P["compression"]
            near, far = self.r + self.px(6), self.r + self.px(22)
            for sx, sy, sgn in ((xa, ya, 1), (xb, yb, -1)):
                p_near = (sx + sgn * ux * near, sy + sgn * uy * near)
                p_far = (sx + sgn * ux * far, sy + sgn * uy * far)
                tail, head = (p_far, p_near) if p > 0 else (p_near, p_far)
                self.create_line(*tail, *head, fill=color, width=self.px(2), arrow="last",
                                 arrowshape=(8, 9, 4), tags="bar")
        if self.app.show_labels.get():
            segments = []
            for m in members:
                a, b = t.node(m.i), t.node(m.j)
                segments.append((*self.to_screen(a.x, a.y), *self.to_screen(b.x, b.y)))
            placed: list[tuple[float, float, float, float]] = []
            cell = self.px(80)  # coarse screen grid, so each chip only looks at nearby lines
            index: dict[tuple[int, int], list[int]] = {}
            for k, (x0, y0, x1, y1) in enumerate(segments):
                for gx in range(int(min(x0, x1) // cell), int(max(x0, x1) // cell) + 1):
                    for gy in range(int(min(y0, y1) // cell), int(max(y0, y1) // cell) + 1):
                        index.setdefault((gx, gy), []).append(k)
            w, h = self.winfo_width(), self.winfo_height()
            hidden = 0
            for m, (x0, y0, x1, y1) in zip(members, segments, strict=True):
                if max(x0, x1) < 0 or min(x0, x1) > w or max(y0, y1) < 0 or min(y0, y1) > h:
                    continue  # off screen
                if math.hypot(x1 - x0, y1 - y0) < self.px(60):
                    hidden += 1  # too short on screen for a readable label
                    continue
                self.draw_chip(m, res.P.get(m.id, 0.0), placed, segments, (index, cell))
            if hidden:
                self.create_text(w - self.px(12), self.px(14), anchor="ne",
                                 text=f"{hidden} labels hidden, zoom in to see them",
                                 fill=theme.P["text2"], font=theme.CAPTION)

    def draw_chip(self, m: Member, p: float, placed: list[tuple[float, float, float, float]],
                  segments: list[tuple[float, float, float, float]],
                  grid: tuple[dict[tuple[int, int], list[int]], float]) -> None:
        """Chip beside the member, on the first side/position that is clear of lines."""
        P = theme.P
        t = self.truss
        a, b = t.node(m.i), t.node(m.j)
        xa, ya = self.to_screen(a.x, a.y)
        xb, yb = self.to_screen(b.x, b.y)
        L = math.hypot(xb - xa, yb - ya) or 1
        nx, ny = -(yb - ya) / L, (xb - xa) / L  # unit normal
        st = state(p)
        text = f"E{m.id} · {st} · {signed(p)} {t.units.force}"
        ratio = self.app.result.check_ratio(m.id) if self.app.result else None
        if ratio is not None:
            text += f" · {ratio:.0%}"
        color, wash = {"Tension": (P["tension"], P["tension_wash"]),
                       "Compression": (P["compression"], P["danger_wash"])}.get(
            st, (P["text2"], P["zero_wash"]))
        tid = self.create_text(0, 0, text=text, fill=color, font=theme.CAPTION, tags="bar")
        bb = self.bbox(tid)
        w, h = bb[2] - bb[0] + 12, bb[3] - bb[1] + 4
        off = self.px(8) + abs(nx) * w / 2 + abs(ny) * h / 2
        # only lines and chips near this member can collide with its chip
        reach = off + w
        area = (min(xa, xb) - reach, min(ya, yb) - reach, max(xa, xb) + reach,
                max(ya, yb) + reach)
        index, cell = grid
        near: set[int] = set()
        for gx in range(int(area[0] // cell), int(area[2] // cell) + 1):
            for gy in range(int(area[1] // cell), int(area[3] // cell) + 1):
                near.update(index.get((gx, gy), ()))
        segments = [segments[k] for k in near]
        placed_near = [r for r in placed if _rects_overlap(area, r)]
        best = None
        for frac in (0.5, 0.35, 0.65, 0.25, 0.75):
            for side in (1, -1) if ny <= 0 else (-1, 1):
                cx = xa + (xb - xa) * frac + side * nx * off
                cy = ya + (yb - ya) * frac + side * ny * off
                rect = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                hits = sum(_seg_hits_rect(sg, rect) for sg in segments) + sum(
                    _rects_overlap(rect, r) for r in placed_near)
                if best is None or hits < best[0]:
                    best = (hits, cx, cy, rect)
                if hits == 0:
                    break
            if best and best[0] == 0:
                break
        assert best is not None
        _, cx, cy, rect = best
        placed.append(rect)
        self.coords(tid, cx, cy)
        r = self.create_rectangle(*rect, fill=wash, outline=color, tags="bar")
        self.tag_raise(tid, r)

    def draw_mechanism(self) -> None:
        P = theme.P
        mech = self.app.mechanism
        assert mech is not None
        t = self.truss
        amp = max(0.08 * span(t), self.px(40) / self.scale_)
        for nid, (du, dv) in mech.mode.items():
            if not t.has_node(nid):
                continue
            n = t.node(nid)
            x, y = self.to_screen(n.x, n.y)
            gx, gy = self.to_screen(n.x + amp * du, n.y + amp * dv)
            r = self.r
            self.create_oval(gx - r, gy - r, gx + r, gy + r, outline=P["danger"], width=2,
                             dash=(4, 3))
            mx, my = (x + gx) / 2, (y + gy) / 2
            d = math.hypot(gx - x, gy - y) or 1
            cx, cy = mx - (gy - y) / d * d * 0.3, my + (gx - x) / d * d * 0.3
            self.create_line(x, y, cx, cy, gx, gy, smooth=True, fill=P["danger"],
                             width=self.px(2), arrow="last", arrowshape=(10, 12, 5))
        if not self.anim_job:  # the wobble plays only when asked
            self.create_text(self.px(16), self.winfo_height() - self.px(40), anchor="sw",
                             text="▶ Show how it moves", fill=P["danger"], font=theme.UI_BOLD,
                             tags="mechplay")

    JOINT_STEP = 0.45  # seconds between the arrows of the force polygon

    def draw_joint_polygon(self) -> None:
        """Method of joints for the selected joint: its forces drawn head to tail, one by one,
        in a box at the top left; a closed polygon means ΣFx = 0 and ΣFy = 0."""
        from ..core.reporting import joint_forces

        P = theme.P
        nid = self.joint_for
        res = self.app.result
        if nid is None or res is None:
            return
        self.delete("joint")
        forces = [(lab, fx, fy) for lab, fx, fy in joint_forces(self.truss, res, nid)
                  if abs(fx) + abs(fy) > 0]
        if not forces:
            return
        shown = min(len(forces), int((time.perf_counter() - self.joint_t0) / self.JOINT_STEP) + 1)
        pts = [(0.0, 0.0)]
        for _lab, fx, fy in forces:
            pts.append((pts[-1][0] + fx, pts[-1][1] + fy))
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        size = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
        box, pad = self.px(200), self.px(28)
        x0, y0 = self.px(16), self.px(44)
        k = (box - 2 * pad) / size
        cx = x0 + pad - min(xs) * k + ((box - 2 * pad) - (max(xs) - min(xs)) * k) / 2
        cy = y0 + pad + max(ys) * k + ((box - 2 * pad) - (max(ys) - min(ys)) * k) / 2

        def sc(p: tuple[float, float]) -> tuple[float, float]:
            return cx + p[0] * k, cy - p[1] * k

        self.create_rectangle(x0, y0, x0 + box, y0 + box + self.px(34), fill=P["panel"],
                              outline=P["border"], tags="joint")
        self.create_text(x0 + self.px(8), y0 + self.px(6), anchor="nw", font=theme.CAPTION,
                         fill=P["text"], tags="joint", text=f"Joint {nid}: forces head to tail")
        for (lab, _fx, _fy), a, b in list(zip(forces, pts, pts[1:], strict=False))[:shown]:
            color = P["load"] if lab in ("Load", "R") else (
                P["tension"] if any(m.id == int(lab[1:]) and res.P.get(m.id, 0) > 0
                                    for m in self.truss.members) else P["compression"])
            (ax, ay), (bx, by) = sc(a), sc(b)
            self.create_line(ax, ay, bx, by, fill=color, width=self.px(2), arrow="last",
                             arrowshape=(9, 11, 4), tags="joint")
            self.create_text((ax + bx) / 2 + self.px(6), (ay + by) / 2 - self.px(6),
                             text=lab, fill=color, font=theme.CAPTION, tags="joint",
                             anchor="w")
        if shown == len(forces):
            gap = math.hypot(*pts[-1])
            big = max(math.hypot(fx, fy) for _l, fx, fy in forces)
            closed = gap <= 1e-6 * big
            self.create_text(x0 + self.px(8), y0 + box + self.px(26), anchor="sw",
                             font=theme.CAPTION, tags="joint",
                             fill=P["accent"] if closed else P["danger"],
                             text="Closed: ΣFx = 0, ΣFy = 0" if closed else
                             f"Gap {num(gap)} {self.truss.units.force}: other loads act here")
        elif not self.joint_job:
            self.joint_job = self.after(int(self.JOINT_STEP * 1000), self._joint_tick)

    def _joint_tick(self) -> None:
        self.joint_job = None
        if self.joint_for is not None and self.app.tab == "Results":
            self.draw_joint_polygon()

    def _play_mechanism(self) -> None:
        if self.anim_job:
            self.stop_animation()
        elif self.app.mechanism:
            self.toggle_animation("mechanism")

    def draw_overlay(self) -> None:
        P = theme.P
        w, h = self.winfo_width(), self.winfo_height()
        dims = self.app.show_dims.get()
        ruler_l, ruler_b = (self.px(40), self.px(20)) if dims else (0, 0)
        if self.app.result and self.app.tab == "Results" and self.app.show_deformed.get():
            tid = self.create_text(self.px(14) + ruler_l, self.px(14), anchor="nw",
                                   text=f"Deformed ×{num(self.app.deform_scale)}",
                                   fill=P["deformed"], font=theme.CAPTION)
            bb = self.bbox(tid)
            r = self.create_rectangle(bb[0] - 6, bb[1] - 3, bb[2] + 6, bb[3] + 3,
                                      fill=P["panel"], outline=P["deformed"])
            self.tag_raise(tid, r)
        self._draw_greeting()
        if self.app.tab == "Model" and not self.truss.nodes and self.greeting is None:
            # empty-state hint for a new user, below the middle of the drawing area
            self.create_text(w / 2, h * 0.62, anchor="center", font=theme.HEADING,
                             fill=P["text2"], text="Start with ⋯ More → Examples or "
                                                   "New from template")
            self.create_text(w / 2, h * 0.62 + self.px(24), anchor="center", font=theme.UI,
                             fill=P["text2"], text="or press N and click to place nodes, "
                                                   "then M to join them with elements.")
        if self.app.tab == "Model":
            tid = self.create_text(w / 2, h - self.px(16) - ruler_b, anchor="s",
                                   text=HINTS[self.app.tool], fill="#ffffff",
                                   font=theme.CAPTION)
            bb = self.bbox(tid)
            r = self.create_rectangle(bb[0] - 12, bb[1] - 5, bb[2] + 12, bb[3] + 5,
                                      fill=P["hint"], outline="")
            self.tag_raise(tid, r)

    # ---------- greeting ----------
    def greet(self, name: str) -> None:
        """A brief, quiet welcome: the name fades in above a dimension-style rule."""
        import time

        self.greeting = (name, time.perf_counter())
        self._greet_tick()

    def _greet_tick(self) -> None:
        import time

        g = self.greeting
        if g is None:
            return
        if time.perf_counter() - g[1] > GREET_SECONDS:
            self.greeting = None
            self.redraw()  # brings back the empty-state hint the greeting covered
            return
        self._draw_greeting()
        self.after(30, self._greet_tick)

    def _draw_greeting(self) -> None:
        import datetime
        import time

        self.delete("greet")
        g = self.greeting
        if g is None:
            return
        name, t0 = g
        t = time.perf_counter() - t0
        P, px = theme.P, self.px

        def ease(x: float) -> float:
            x = max(0.0, min(1.0, x))
            return 1 - (1 - x) ** 3

        # fade in over 0.5 s, hold, fade out over the last 0.6 s
        alpha = ease(t / 0.5) * ease((GREET_SECONDS - t) / 0.6)
        if alpha <= 0:
            return
        w, h = self.winfo_width(), self.winfo_height()
        cx, cy = w / 2, h * 0.4 + px(8) * (1 - ease(t / 0.5))  # rises slightly into place

        def fade(color: str) -> str:
            return theme.mix(P["canvas"], color, alpha)

        self.create_text(cx, cy - px(20), text=f"Welcome, {name}", fill=fade(P["text"]),
                         font=("Segoe UI Semibold", 22), tags="greet")
        # dimension-line rule drawing outward from the centre, with end ticks
        half = px(170) * ease((t - 0.2) / 0.6)
        if half > 1:
            y = cy + px(12)
            self.create_line(cx - half, y, cx + half, y, fill=fade(P["accent"]), width=2,
                             tags="greet")
            for x in (cx - half, cx + half):
                self.create_line(x, y - px(6), x, y + px(6), fill=fade(P["accent"]),
                                 width=2, tags="greet")
        today = datetime.date.today()
        self.create_text(cx, cy + px(34), text=f"{today:%A %d %B %Y}  ·  Ready for analysis",
                         fill=fade(P["text2"]), font=theme.UI, tags="greet")


GREET_SECONDS = 2.8
SNAP_ANGLES = sorted({*range(0, 360, 30), *range(0, 360, 45)})  # Shift while drawing


def _pill(x: float, y: float, w2: float, h2: float) -> list[float]:
    """Points of a rounded rectangle (draw with smooth=True)."""
    r = min(h2, w2)
    return [x - w2 + r, y - h2, x + w2 - r, y - h2, x + w2, y - h2, x + w2, y - h2 + r,
            x + w2, y + h2 - r, x + w2, y + h2, x + w2 - r, y + h2, x - w2 + r, y + h2,
            x - w2, y + h2, x - w2, y + h2 - r, x - w2, y - h2 + r, x - w2, y - h2]


def _seg_dist(px: float, py: float, x0: float, y0: float, x1: float, y1: float) -> float:
    dx, dy = x1 - x0, y1 - y0
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(px - x0, py - y0)
    s = max(0.0, min(1.0, ((px - x0) * dx + (py - y0) * dy) / L2))
    return math.hypot(px - x0 - s * dx, py - y0 - s * dy)


def _seg_hits_rect(seg: tuple[float, float, float, float],
                   rect: tuple[float, float, float, float]) -> bool:
    """Does the line segment cross the rectangle (grown by 3 px)? Liang-Barsky clipping."""
    x0, y0, x1, y1 = seg
    dx, dy = x1 - x0, y1 - y0
    lo, hi = 0.0, 1.0
    for p, q in ((-dx, x0 - rect[0] + 3), (dx, rect[2] + 3 - x0),
                 (-dy, y0 - rect[1] + 3), (dy, rect[3] + 3 - y0)):
        if p == 0:
            if q < 0:
                return False
        else:
            t = q / p
            if p < 0:
                lo = max(lo, t)
            else:
                hi = min(hi, t)
            if lo > hi:
                return False
    return True


def _rects_overlap(a: tuple[float, float, float, float],
                   b: tuple[float, float, float, float]) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _join(t: Truss, i: int, j: int, E: float, A: float) -> None:
    if any({m.i, m.j} == {i, j} for m in t.members):
        raise ValueError(f"Nodes {i} and {j} are already joined.")
    t.members.append(Member(t.next_member_id(), i, j, E, A))
