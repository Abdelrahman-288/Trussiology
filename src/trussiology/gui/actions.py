"""Editing actions of the main window: every change goes through edit() for undo."""

from __future__ import annotations

import copy
import logging
from collections.abc import Callable
from tkinter import messagebox

from .. import config
from ..core.camber import camber
from ..core.design import auto_size as size_members
from ..core.formatting import num
from ..core.geometry import length
from ..core.materials import material_in
from ..core.model import Node, Support, Truss
from ..core.patterns import mirror, repeat
from ..core.results import SolveError
from ..core.sections import section_in
from ..core.units import factors, unit_system
from .files import USER_NAME

log = logging.getLogger(__name__)


class ActionsMixin:
    """Mixed into MainWindow; uses its state (truss, history, canvas…)."""

    def edit(self, fn: Callable[[Truss], object], label: str = "edit") -> bool:
        snapshot = copy.deepcopy(self.truss)
        try:
            fn(self.truss)
        except (ValueError, KeyError) as exc:
            self.truss = snapshot
            self.toast(str(exc).strip("'\""))
            return False
        self.history.record(label, snapshot)
        self.result = None
        self.mechanism = None
        self.input_error = False
        self.dirty = True
        self.refresh()
        return True

    def undo(self) -> None:
        self._restore(self.history.undo(self.truss), "Undid")

    def redo(self) -> None:
        self._restore(self.history.redo(self.truss), "Redid")

    def _restore(self, entry: tuple[str, Truss] | None, verb: str) -> None:
        if entry is None:
            self.toast(f"Nothing to {verb[:-1].lower()}.")
            return
        label, self.truss = entry
        self.result = None
        self.mechanism = None
        self.input_error = False
        self.dirty = True
        self.canvas.chain = None
        self.refresh()
        self.toast(f"{verb}: {label}")

    def add_node(self, x: float, y: float) -> None:
        nid = self.truss.next_node_id()
        if self.edit(lambda t: t.nodes.append(Node(nid, x, y)), "add node"):
            self.select(("node", nid))

    def set_support(self, nid: int, sup: Support, spring: bool = False) -> None:
        """Change a support; spring=True makes a free node sit on springs in x and y."""
        def change(t: Truss) -> None:
            n = t.node(nid)
            if n.support != sup:  # a settlement belongs to the support it was given for
                n.settle_u = n.settle_v = 0.0
            n.support = sup
            if sup == Support.INCLINED or (sup == Support.FREE and not spring):
                n.kx = n.ky = 0.0
            ru, rv = sup.restrained
            n.kx, n.ky = (0.0 if ru else n.kx), (0.0 if rv else n.ky)
            if spring and not (n.kx or n.ky):  # a start value of the same order as the bars
                n.ky = max((m.E * m.A / length(t, m) for m in t.members), default=1.0)
        self.edit(change, "spring support" if spring else
                  "delete support" if sup == Support.FREE else "change support")

    def delete_all_supports(self) -> None:
        if not any(n.support != Support.FREE or n.kx or n.ky for n in self.truss.nodes):
            self.toast("There are no supports to delete.")
            return

        def clear(t: Truss) -> None:
            for n in t.nodes:
                n.support = Support.FREE
                n.settle_u = n.settle_v = n.kx = n.ky = 0.0
        self.edit(clear, "delete all supports")

    def select_all(self) -> None:
        self.canvas.picked = {n.id for n in self.truss.nodes}
        self.canvas.redraw()

    def delete_picked(self) -> None:
        ids = sorted(self.canvas.picked)
        self.canvas.picked = set()

        def remove(t: Truss) -> None:
            for k in ids:
                if t.has_node(k):
                    t.remove_node(k)
        self.edit(remove, "delete node" if len(ids) == 1 else f"delete {len(ids)} nodes")

    def copy_nodes(self) -> None:
        """Copy the picked nodes (or the selected one) with the elements between them."""
        ids = set(self.canvas.picked)
        if not ids and self.selection and self.selection[0] == "node":
            ids = {self.selection[1]}
        if not ids:
            self.toast("Select nodes first: drag a box around them.")
            return
        t = self.truss
        self.clipboard = (copy.deepcopy([n for n in t.nodes if n.id in ids]),
                          copy.deepcopy([m for m in t.members if m.i in ids and m.j in ids]))
        self.toast(f"Copied {len(ids)} node(s) and {len(self.clipboard[1])} element(s).")

    def paste_nodes(self) -> None:
        clip = self.clipboard
        if not clip:
            self.toast("Nothing copied yet. Select nodes and press Ctrl+C.")
            return
        nodes, members = clip
        g = 2 * self.truss.units.grid_major  # shifted, so the copy is easy to see and drag
        new_ids: list[int] = []

        def paste(t: Truss) -> None:
            ids: dict[int, int] = {}
            for n in nodes:
                c = copy.deepcopy(n)
                c.id = ids[n.id] = t.next_node_id()
                c.x += g
                t.nodes.append(c)
            for m in members:
                c = copy.deepcopy(m)
                c.id, c.i, c.j = t.next_member_id(), ids[m.i], ids[m.j]
                t.members.append(c)
            new_ids[:] = ids.values()
        self.edit(paste, "paste")
        self.canvas.picked = set(new_ids)
        self.canvas.redraw()

    def delete_node(self, nid: int) -> None:
        self.edit(lambda t: t.remove_node(nid), "delete node")

    def delete_element(self, mid: int) -> None:
        self.edit(lambda t: t.remove_member(mid), "delete element")

    def set_load(self, nid: int, fx: float, fy: float) -> None:
        def change(t: Truss) -> None:
            t.node(nid).Fx, t.node(nid).Fy = fx, fy
        self.edit(change, "edit load" if fx or fy else "delete load")

    def apply_EA_to_all(self, E: float, A: float) -> None:
        def change(t: Truss) -> None:
            for m in t.members:
                m.E, m.A = E, A
        self.default_E, self.default_A = E, A
        self.edit(change, "apply E and A to all elements")

    def set_material(self, name: str) -> None:
        """E (new and existing elements), allowable stress and unit weight from the library."""
        E, allow, gamma = material_in(name, self.truss.units)

        def change(t: Truss) -> None:
            t.material, t.allowable, t.unit_weight = name, allow, gamma
            for m in t.members:
                m.E = E
        self.default_E = E
        if self.edit(change, f"material {name}"):
            self.toast(f"{name}: E, allowable stress and unit weight set for every element.")

    def pattern(self, kind: str) -> None:
        """Mirror or repeat the nodes picked on the canvas (with their elements).

        Repeat adds one bay per press, with no dialog: the pick moves to the new bay, so the
        next press continues to the right, and Ctrl+Z takes a bay off.
        """
        ids = set(self.canvas.picked)
        added = 0

        def change(t: Truss) -> None:
            nonlocal added
            added = mirror(t, ids) if kind == "mirror" else repeat(t, ids, 1)
        if not self.edit(change, kind):
            return
        if kind == "repeat":
            xs = [self.truss.node(k).x for k in ids]
            dx = max(xs) - min(xs)
            tol = 1e-6 * (dx or 1.0)
            moved = set()
            for k in ids:  # the copy of each picked node, one bay to the right
                n = self.truss.node(k)
                moved |= {m.id for m in self.truss.nodes
                          if abs(m.x - n.x - dx) <= tol and abs(m.y - n.y) <= tol}
            self.canvas.picked = moved
            self.canvas.fit()
            self.toast(f"Added a bay ({added} nodes). Press Repeat again for another, "
                       "Ctrl+Z to take it off. Check the supports and loads.")
        else:
            self.canvas.fit()
            self.toast(f"Added {added} nodes. Check the supports and loads; Ctrl+Z undoes it.")

    def auto_size(self) -> None:
        try:
            choice, failing = size_members(self.truss)
        except (ValueError, SolveError) as exc:
            messagebox.showerror("Auto-size", str(exc), parent=self)
            return

        def change(t: Truss) -> None:
            for m in t.members:
                if m.id in choice:  # frame elements keep their section
                    m.A, m.I = section_in(choice[m.id], t.units)
        if self.edit(change, "auto-size members"):
            self.run_analysis()
            if failing:
                messagebox.showwarning(
                    "Auto-size", "No library section passes for element(s) "
                    + ", ".join(f"E{k}" for k in failing) + ". They got the largest section; "
                    "add a support or change the geometry.", parent=self)
            else:
                self.toast("Every element now has the lightest section that passes.")

    def pre_camber(self) -> None:
        """Raise every node by its dead-load sag, so the loaded truss ends up level."""
        try:
            offsets = camber(self.truss)
        except (ValueError, SolveError) as exc:
            messagebox.showerror("Pre-camber", f"The dead-load analysis failed:\n{exc}",
                                 parent=self)
            return
        if not offsets:
            self.toast("No sag under dead load: nothing to camber.")
            return
        nid = max(offsets, key=lambda k: abs(offsets[k]))
        u = self.truss.units

        def lift(t: Truss) -> None:
            for k, dv in offsets.items():
                t.node(k).y += dv
        if self.edit(lift, "pre-camber"):
            self.toast(f"Cambered {len(offsets)} nodes up by their dead-load sag, largest "
                       f"{num(offsets[nid])} {u.length} at node {nid}. Ctrl+Z undoes it.")

    def set_units(self, key: str) -> None:
        new, old = unit_system(key), self.truss.units
        if new == old:
            return
        convert = False
        if self.truss.nodes:
            answer = messagebox.askyesnocancel(
                "Change units",
                f"Convert every value from {old.key} to {new.key}?\n\n"
                "Yes converts the numbers.\nNo keeps the numbers and only changes the units.",
                parent=self)
            if answer is None:
                self.refresh()
                return
            convert = answer
        if convert:
            ff, lf = factors(old, new)
            self.default_E *= ff / lf**2
            self.default_A *= lf**2
            self.edit(lambda t: t.convert_to(new), f"convert units to {new.key}")
        else:
            if not self.truss.nodes:
                self.default_E, self.default_A = new.default_E, new.default_A
            self.edit(lambda t: setattr(t, "units", new), f"change units to {new.key}")
        self.canvas.fit()

    def change_name(self) -> None:
        """The name in the start-up welcome."""
        from tkinter import simpledialog

        old = config.get_setting("user_name", USER_NAME)
        name = simpledialog.askstring("Change name", "Name shown in the welcome:",
                                      initialvalue=old, parent=self)
        if name and name.strip():
            config.set_setting("user_name", name.strip())
            self.canvas.greet(name.strip())
