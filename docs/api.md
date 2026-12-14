# Python API

`trussiology.api` builds, solves, reads and saves a model without the window. It is a thin
layer over `core`: the same model, solver and files as the app. Nothing is converted between
unit systems, and every value is in the truss's own units.

Install the project first (see the README), then:

```python
from trussiology import api
```

## Build a model

```python
t = api.new_truss("Triangle", units="N·m")          # N·cm, N·m, lb·in, kN·m, kN·mm, kip·ft
a = api.add_node(t, 0, 0, "normal")                  # support: "free", "roller_x", "roller_y",
b = api.add_node(t, 8, 0, "roller_y")                #   "normal", "fixed" (or the Support enum)
apex = api.add_node(t, 4, 2, Fy=-10_000.0)           # nodal loads Fx, Fy
api.add_member(t, a, apex, E=2.0e11, A=2.0e-3)       # truss bar
api.add_member(t, apex, b, E=2.0e11, A=2.0e-3)
api.add_member(t, a, b, E=2.0e11, A=2.0e-3)
```

A frame element takes `frame_element=True` and an `I`; `hinge_i` and `hinge_j` release the
moment at an end. A load along a frame element is `api.add_member_load(t, member_id, w1, w2)`
(per unit length, down by default).

## Solve and read

`api.solve(t)` returns the core `Result`:

- `r.u[node_id]` is `(u, v)`, and `r.R[node_id]` the reaction `(Rx, Ry)` at a restrained node;
- `r.P[member_id]` is the axial force (tension positive) and `r.sigma[member_id]` the stress;
- `r.deflection` is `(largest vertical deflection, allowed, node)` when the truss has a limit.

Small models use the dense solver, which also fills `r.steps` and `r.matrices` (the teaching
output). A model above `trussiology.core.sparse.DENSE_DOFS` (3000) degrees of freedom uses the sparse
solver when it can: `r.steps` then holds only a summary, and the code checks are not run.
Force the choice with `api.solve(t, large=True)` or `large=False`.

## Files

```python
import tempfile
from pathlib import Path

folder = Path(tempfile.mkdtemp())
api.save(t, folder / "triangle.truss")      # the app's project format; old files still open
t2 = api.load(folder / "triangle.truss")
api.export_ifc(t, folder / "triangle.ifc")  # IFC4 structural analysis model, SI units
t3 = api.import_ifc(folder / "triangle.ifc")  # members and sections; supports and loads are not read
```

## Parametric study

This example changes the height of the apex and collects the deflection and the largest
force. It runs as a test (`tests/test_api.py`), so the code here stays correct.

```python
from trussiology import api

heights = [1.0, 1.5, 2.0, 2.5]
deflections = []
for h in heights:
    t = api.new_truss(f"Triangle {h} m", units="N·m")
    a = api.add_node(t, 0, 0, "normal")
    b = api.add_node(t, 8, 0, "roller_y")
    apex = api.add_node(t, 4, h, Fy=-10_000.0)
    for i, j in ((a, apex), (apex, b), (a, b)):
        api.add_member(t, i, j, E=2.0e11, A=2.0e-3)
    r = api.solve(t)
    deflections.append(-r.u[apex][1])
    biggest = max(abs(p) for p in r.P.values())
    print(f"h = {h} m: apex {deflections[-1] * 1000:.3f} mm down, "
          f"largest force {biggest / 1000:.1f} kN")

assert all(d1 > d2 for d1, d2 in zip(deflections, deflections[1:]))  # taller is stiffer
```
