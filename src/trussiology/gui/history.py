"""Undo / redo of whole-truss snapshots."""

from __future__ import annotations

import copy

from ..core.model import Truss


class History:
    def __init__(self, limit: int = 200) -> None:
        self.limit = limit
        self.undo_stack: list[tuple[str, Truss]] = []
        self.redo_stack: list[tuple[str, Truss]] = []

    def record(self, label: str, truss: Truss) -> None:
        self.undo_stack.append((label, copy.deepcopy(truss)))
        del self.undo_stack[: -self.limit]
        self.redo_stack.clear()

    def undo(self, current: Truss) -> tuple[str, Truss] | None:
        if not self.undo_stack:
            return None
        label, truss = self.undo_stack.pop()
        self.redo_stack.append((label, copy.deepcopy(current)))
        return label, truss

    def redo(self, current: Truss) -> tuple[str, Truss] | None:
        if not self.redo_stack:
            return None
        label, truss = self.redo_stack.pop()
        self.undo_stack.append((label, copy.deepcopy(current)))
        return label, truss

    def clear(self) -> None:
        self.undo_stack.clear()
        self.redo_stack.clear()
