"""The 3D viewport's camera: the screen mapping round-trips, zoom keeps the point under the
cursor, orbit keeps an orthonormal basis, and the work plane is found in both projections."""

import tkinter as tk

import numpy as np
import pytest

from trussiology.core.space_draw import WorkPlane, plane_point, project
from trussiology.gui.viewport3d import VIEWS, Viewport


@pytest.fixture
def view(window):
    top = tk.Toplevel(window)  # its own window: the main window is laid out with grid
    top.geometry("640x480+0+0")
    v = Viewport(top, on_draw=lambda: None)
    v.pack(fill="both", expand=True)
    top.update()
    v.fit([(0.0, 0.0, 0.0), (400.0, 300.0, 600.0)])
    yield v
    top.destroy()


@pytest.mark.parametrize("name", list(VIEWS))
def test_the_basis_is_orthonormal_in_every_named_view(view, name):
    view.set_view(name)
    r, u, v = view.basis()
    assert np.allclose([r @ r, u @ u, v @ v], 1.0)
    assert abs(r @ u) < 1e-12 and abs(r @ v) < 1e-12 and abs(u @ v) < 1e-12


def test_a_world_point_maps_to_pixels_and_back_on_the_plane(view):
    for perspective in (False, True):
        view.perspective = perspective
        M = view.get_proj()
        p = (120.0, 80.0, 60.0)
        x, y = view.px_of(p, M)
        sx, sy = view.from_px(x, y, M)
        assert project(M, p) == pytest.approx((sx, sy), abs=1e-9)
        plane = WorkPlane(normal=2, offset=60.0, grid=1.0)  # the plane through p
        found = plane_point(M, sx, sy, plane)
        assert found == pytest.approx(p, abs=1e-6)


def test_zoom_keeps_the_point_under_the_cursor(view):
    x, y = 200.0, 150.0
    before = view.world_at(x, y).copy()
    view.zoom(1.5, x, y)
    assert view.world_at(x, y) == pytest.approx(before, abs=1e-9)


def test_orbit_and_pan_change_the_view_but_not_the_basis_size(view):
    view.orbit(30.0, -10.0)
    r, u, v = view.basis()
    assert np.isclose(np.linalg.norm(v), 1.0)
    center = view.center.copy()
    view.pan(20.0, 0.0)
    assert not np.allclose(view.center, center)


def test_zoom_extents_contains_the_model(view):
    view.fit([(0.0, 0.0, 0.0), (400.0, 300.0, 600.0)])
    M = view.get_proj()
    for p in ((0.0, 0.0, 0.0), (400.0, 300.0, 600.0)):
        x, y = view.px_of(p, M)
        assert 0.0 <= x <= view.width_px() and 0.0 <= y <= view.height_px()


def test_a_right_click_without_a_drag_opens_the_menu_and_a_right_drag_pans(view):
    from types import SimpleNamespace

    opened = []
    view.on_menu = opened.append
    ev = lambda x, y: SimpleNamespace(num=3, x=x, y=y, state=0)  # noqa: E731
    view._pan_press(ev(100, 100))
    view._pan_release(ev(101, 100))
    assert len(opened) == 1
    centre = view.center.copy()
    view._pan_press(ev(100, 100))
    view._pan_drag(ev(160, 100))
    view._pan_release(ev(160, 100))
    assert len(opened) == 1 and not np.allclose(view.center, centre)
