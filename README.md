# Trussiology

Trussiology is a Windows desktop app for 2D truss and frame analysis with the direct stiffness method. You enter a structure in tables or draw it on a canvas. It then computes displacements, reactions, member forces and stresses (and N, V, M diagrams for frame elements), and shows every step of the method with your numbers.

- Units: N·cm (default), N·m (SI) and lb·in. Every value shows its unit, and values are never converted without asking.
- Supports: Free, Roller (x), Roller (y), Normal (pin), inclined roller, springs and Fixed.
- Elements: truss bars and frame elements (beam-columns, with pinned or rigid ends), mixed in one model, with uniform or trapezoidal loads along frames.
- Mechanism detection: the app shows how the truss can move and does not change your input.
- Stability: buckling load factors and mode shapes, P-Δ (second order), and cables or braces
  that carry tension or compression only.
- Output: a results drawer, a step-by-step stiffness matrix view, a text report, CSV and a plot.
- No network calls, no license key.

## Project layout

```
src/trussiology/
  core/          pure math: units, model, geometry, validation, results, formatting, solver,
                 frame (beam-column element, DOF layout, fixed-end loads, N/V/M diagrams),
                 stability (P-Δ, tension/compression-only members, buckling modes),
                 reporting, loads, load_codes (EN 1990 / ASCE 7 combinations),
                 national_annex, snow (EN 1991-1-3), checks (EN 1993), design (auto-size,
                 design groups), influence (moving loads), camber, materials (thickness
                 bands), sections, catalogue (section tables), templates, patterns, dxf,
                 xlsx, dynamics (mass matrices, modal analysis), spectrum (EN 1998-1
                 response spectrum)
  persistence/   project files (.truss, JSON inside)
  gui/           Tk windows and widgets (app, actions, files, canvas_view, steps,
                 results_panels, matrix_view, moving, quiz, dialogs, model_tree, drawer,
                 theme, widgets/)
  plotting/      matplotlib figure export and the PDF report
  config.py      app data folder, log file, autosave recovery file, recent files
  resources.py   bundled files (examples) in development and in the build
examples/        example1.json (N·cm), example2.json (lb·in), example3–7.truss (features)
packaging/       PyInstaller spec; installer/ (Install.cmd, install.ps1, uninstall.ps1, Inno Setup script)
scripts/         build.ps1, make_icon.py, make_examples.py (rebuilds examples 3–7),
                 time_models.py (timings of large models), verify_features.py, cross_check.py
tests/           core, persistence, gui, architecture
docs/            method.md, user-guide.md
```

`core` never imports the GUI, and a test checks this. Panels and tools never call the solver: they call `app.edit(...)`, and the main window decides what to recalculate.

## Developer install

You need 64-bit Python 3.12 on Windows. The build checks for 64-bit and stops if it is missing.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
```

## Run

```powershell
.venv\Scripts\python -m trussiology
```

To open a project at start: `python -m trussiology path\to\project.truss`.

## Test, lint, type-check

```powershell
.venv\Scripts\python -m pytest
```

```powershell
.venv\Scripts\ruff check src tests
```

```powershell
.venv\Scripts\mypy
```

`mypy` runs in strict mode on `core` and `persistence`. GUI tests carry the `gui` marker and are skipped when no display is available.

## Build and package

```powershell
.\scripts\build.ps1 -Python "C:\path\to\python312\python.exe"
```

The script changes to the project folder, creates `.venv`, installs the project with the dev extras, runs pytest, runs PyInstaller with `packaging\trussiology.spec`, and zips the result. The default for `-Python` is `python` on PATH.

Output:

- `dist\Trussiology\Trussiology.exe`, with its libraries next to it (onedir, windowed)
- `dist\Trussiology-windows.zip`, the whole `dist\Trussiology` folder, including `Install.cmd`
- **`dist\Trussiology-setup.exe`**, one file to hand out: the installer window with the whole app
  inside (built by PyInstaller; by Inno Setup instead, if Inno Setup 6 is installed)

CI (`.github/workflows/ci.yml`) runs ruff, mypy and pytest on `windows-latest` with Python 3.12. It then builds and uploads the zip as an artifact.

## Run on another laptop

The target needs Windows 10 or 11, 64-bit. It does not need Python or any other install.

1. Copy **`Trussiology-setup.exe`** to the laptop (USB stick, e-mail, cloud drive) and double-click it.
2. Click **Install**, then **Start Trussiology**.

It installs for the current user, with no administrator rights, to
`%LOCALAPPDATA%\Programs\Trussiology`. It adds a Start-menu shortcut, opens `.truss` files with
Trussiology, and lists the app in **Settings → Apps → Installed apps**, where **Uninstall** removes it
again. Saved projects and `%APPDATA%\Trussiology` are never touched.

Without the setup file: extract `Trussiology-windows.zip` and double-click `Install.cmd` (same
result), or just run `Trussiology.exe` from the extracted folder.

Keep the exe inside its folder, because it needs the files next to it. Logs go to `%APPDATA%\Trussiology\logs\trussiology.log`. Projects are saved where you choose.

### SmartScreen

The exe is **not signed**, so Windows may show "Windows protected your PC". Click **More info**, then **Run anyway**. Windows usually asks only the first time.

### Antivirus

Some antivirus tools flag unsigned PyInstaller apps. If the exe is blocked or quarantined, add an exclusion for the folder. In Windows Security, go to **Virus & threat protection** → **Manage settings** → **Exclusions** → **Add or remove exclusions** → **Add an exclusion** → **Folder**, then choose the `Trussiology` folder. Restore the file from **Protection history** if it was quarantined. The build stays onedir: it is not changed to avoid detection.

## Clean-machine test

Result: **passed** in a Python-free environment. See "Clean-machine test record" below. Windows Sandbox was not available.

## Method (short)

For each member i → j: L = √(Δx² + Δy²), φ = atan2(Δy, Δx), l = cos φ, m = sin φ, and k = EA/L. The member matrix k_e (DOF order uᵢ, vᵢ, uⱼ, vⱼ) is added into the global K. Restrained DOFs are removed, and K_ff·U_f = F_f is solved. Reactions are R = K·U − F at restrained DOFs. Member forces are P = (EA/L)[l(uⱼ − uᵢ) + m(vⱼ − vᵢ)], with tension positive, and stresses are σ = P/A. See [docs/method.md](docs/method.md). For how to use the app, see [docs/user-guide.md](docs/user-guide.md).

## Verified against

`tests/core/test_benchmarks.py` compares the solver with closed-form results:

- Two equal bars carrying a load at their joint: N = P/(2 sin θ), δ = P·L/(2·E·A·sin²θ).
- The classic statically indeterminate three-bar problem (Timoshenko, *Strength of Materials*): N_mid = P/(1 + 2cos³θ), N_side = P·cos²θ/(1 + 2cos³θ), δ = P·h/(EA(1 + 2cos³θ)), at θ = 20°, 30° and 45°.
- A bar held between two walls and heated: P = −E·A·α·ΔT.
- A Pratt truss, method of sections: bottom chord force = M/h.
- 3D (Phase 6): a tripod space truss (closed form for the legs and the apex drop), a 3D cantilever with a tip force and a torque (PL³/3EI and ML/GJ), and a four-leg pyramid tower (symmetry closed form). A 3D frame in the x-y plane matches the 2D portal.
- Euler buckling of a pinned strut, P_cr = π²EI/(KL)², for K = 1 and K = 0.5.
- Frame elements: fixed-fixed, propped-cantilever, simply supported and cantilever beams (uniform, trapezoidal and point loads; AISC Manual table 3-23, Roark table 8.1), fixed- and pinned-base portal frames (Kleinlogel's rigid-frame formulas), and a Pratt truss with continuous chords against the pin-jointed truss (secondary moments). Sources: [docs/verification.md](docs/verification.md).

Every PDF report also prints a hand check: the method of joints at the most loaded node, whose x and y parts add up to zero.

## Keyboard shortcuts

| Key | Action |
|---|---|
| V | Select tool |
| N | Node tool (hold Alt to place off the grid) |
| M | Element tool (hold Shift for 0°/45°/90°; Esc finishes) |
| S | Support tool |
| L | Load tool |
| Del | Delete tool; with nodes box-selected, deletes them |
| Ctrl+A / Ctrl+C / Ctrl+V | Select all nodes / copy the selected nodes and their elements / paste a shifted copy |
| Ctrl+Z / Ctrl+Y | Undo / redo |
| Ctrl+R or F5 | Run analysis |
| Ctrl+N / Ctrl+O / Ctrl+S | New / open / save |
| Esc | Cancel the current action |
| Enter | Commit a field |
| Tab | Move through fields |
| Mouse wheel / middle or right drag | Zoom / pan |
| Drag on empty canvas (Select tool) | Box-select nodes; Shift-click adds or removes one |
| Right-click | Menu to change or delete the support, load, node or element under the cursor |

Single-letter shortcuts do nothing while you are typing in a field.

## Decisions

These are the choices made where the spec was unclear or contradicted itself.

1. **Example 1, member 1 is in tension (+60.2 N, +1228 N/cm²).** The spec said "−60.2 N (compression)" and called the lecture's +1228 wrong. But the spec's own step-9 formula, applied to its own expected displacements (u2 = 8.28×10⁻⁴, v2 = −1.81×10⁻⁴), gives l·Δu + m·Δv = 0.832·8.28×10⁻⁴ − 0.555·1.81×10⁻⁴ > 0, which is tension. Its expected reactions R1 = (−50, −33.39) N also only balance a tension member. The app follows the method, and the lecture value is right. Member 2 is −33.4 N (compression), as the spec says.
2. Example 1 uses E = 3×10⁷ N/cm², which is the N·m version's 3×10¹¹ Pa.
3. Displayed negative numbers use the typographic minus "−" (U+2212), matching the spec's examples (`sci(−1.81e-4)` → "−1.81 × 10⁻⁴"). Typed input accepts "-", "−", `3e7` and the "× 10ⁿ" form. CSV uses plain `-1.810000e-04`.
4. Changing units on a truss that has nodes asks: **Yes** converts every value, **No** keeps the numbers and only changes the unit labels, **Cancel** does nothing. Nothing is converted silently.
5. Stress and modulus units: N/cm² (N·cm), Pa (N·m), psi (lb·in). Grid (minor/major): 0.5/5 cm, 0.5/5 m, 1/12 in.
6. E and A for new members come from the Units step. They are session settings and are not saved in the file. Defaults are steel-like: 2×10⁷ N/cm² and 1 cm², 2×10¹¹ Pa and 1×10⁻⁴ m², 30×10⁶ psi and 1 in². After a file is opened, they are taken from its first member.
7. The spec puts the app data folder at `%APPDATA%\Trussiology` and also says no file is written inside "the app folder". The second rule is read as the install folder (`dist\Trussiology`): nothing is ever written there. Logs go to `%APPDATA%\Trussiology\logs`.
8. Step panels (the wizard tables) sit in a 270 px column left of the canvas. Stiffness matrix and Report are text-heavy, so they use the full body width and hide the canvas.
9. Choosing the Node, Member, Support or Load tool also opens the matching step. This keeps the support picker beside the canvas while drawing supports.
10. **Del** selects the Delete tool, as listed in the spec. It does not delete the current selection. The tables have Delete buttons for keyboard-only use.
11. Tk tables cannot draw a badge inside one cell. In the Member forces table, the State column shows the word, and the row text is blue (tension) or red (compression).
12. The window opens at 1150 × 760 px with the model tree (240 px), the canvas and the step panel (300 px) side by side. (The earlier inspector was removed; see 28.)
13. `Issue` has an extra `step` field, so the step buttons and the model tree can show a red dot and "Go to" opens the right panel.
14. `Result` has extra fields (`residual`, `cond`, `determinacy`) for the Checks tab. Input errors at solve time raise `InputError(SolveError)`. A mechanism raises `UnstableStructure`, which carries `unstable_dofs` and one motion mode for drawing.
15. Mechanism test: `numpy.linalg.matrix_rank` on K_ff divided by its largest entry, with tolerance 1×10⁻¹⁰. The named DOFs are those that take part in the null space.
16. Round-off noise is shown as an exact 0. That means values below 1×10⁻⁹ times the largest load or reaction (for forces), or times the largest displacement (for displacements).
17. The automatic deformed scale is rounded to 1, 2 or 5 × 10ⁿ, so the chip reads cleanly.
18. Load arrows are 35 to 80 px long, scaled by magnitude.
19. The node ring is white in dark mode. In light mode it is near-black, because a white ring is invisible on the white canvas.
20. Input fields show numbers with the formatting rule, for example "3.00 × 10⁷". A field commits only when its text changes, so display rounding never changes a stored value.
21. Added New, the two examples, Save as and Exit (now under **⋯ More** in the title bar), and zoom, pan and Fit. The spec shows zoom in the status bar but did not say how to change it.
22. Plot export (PNG, SVG, PDF) is in the Report step and uses the light palette. matplotlib loads only when you export.
23. Fixed pixel sizes (bars, panels, nodes) scale with Windows DPI, and the process is DPI-aware, so text stays sharp at 125% and 150%.
24. The app has a `--self-test OUT` option. It drives the real window through the clean-machine checks and writes PASS/FAIL lines to OUT. It is used for the packaged-app test below.
25. GUI tests share one Tk window. Creating a second `Tk()` in one process sometimes fails with `invalid command name "tcl_findLibrary"`.
26. Node hit targets are the 18 px circle plus 5 px all round, which gives 28 px.
27. The app calls truss members **elements** everywhere you see them: the step is named Elements, the tool Element (M), the drawer tab Element forces, and the chips E1, E2, …. Code names (`Member`, `truss.members`) and the project-file key `members` are unchanged, so existing project files still open.

28. The window was simplified to follow a step-by-step layout: tabs (Model, Results, Stiffness matrix, Report) replace the nine-step rail; a model tree on the left lists everything in the truss; the right panel walks through Setup → Nodes → Elements → Supports → Loads with editable rows, an **+ Add** button and Back/Next, and the last step ends in **Run analysis**. Loads are entered as a size and a direction (Down, Up, Left, Right or a custom angle) and stored as Fx and Fy as before. The inspector and the load dialog were removed. Reference apps that add supports automatically ("auto-correct") were not copied: the spec says the app never changes input, so a mechanism is still only reported.

29. To make the app friendlier the window opens in a **light theme** (dark mode is under ⋯ More). The menu bar is gone: Open, Save, Undo, Redo and Run analysis sit in the title bar, and the rest is under ⋯ More. Tools and steps are big icon buttons. An empty truss shows a start card with the five steps and a **Go to Nodes** button. The status bar shows only the state and the counts.

30. Every support symbol is drawn on the ground under its node. Roller (x) used to sit on the node's left; it is now an open triangle on a hatched ground line with a stop on each side, so it still reads as "blocks sideways". The Element tool also joins nodes by dragging from node i to node j.

31. The Stiffness matrix tab draws the matrices as colour-coded grids in four cards (element [k], global [K] / reduced [K_ff], the solve, {U}) instead of a text listing. To feed it without the GUI redoing any math, `Result` gained an optional `matrices` field (DOF names, K, free DOFs, F, U and each element's k). Load arrows now start at the node and point the way the force acts, with the size in a solid label at the head; they keep the spec's load colour. The **PDF report** (`plotting/report_pdf.py`) is made with matplotlib's PDF backend, so it adds no dependency.

32. Supports are drawn like the reference app: a grey bracket under the node on a plate (blue for a pin, orange for a roller), three wheels for rollers, and a hatched ground block; Roller (x) adds a wall on each side. They are drawn beneath the elements. Supports can be deleted from the list (per row or all), with the Delete tool on the symbol, from a right-click menu on the canvas (right-drag still pans), and from the model tree (right-click or Delete key).
33. Version control: the project is a git repository; `dist/`, `build/` and `.venv/` are ignored.
34. Autosave: every 60 s, unsaved work with at least one node is written to `%APPDATA%\Trussiology\recovery\`. A save or a clean exit deletes it. If it is there at the next start (and no file was given on the command line), the app asks whether to restore it; the restored truss is marked unsaved. Nothing is ever written inside the app folder.
35. Recent files: the last 8 opened or saved projects, under ⋯ More → Open recent; missing files drop off. Stored in `%APPDATA%\Trussiology\recent.json`.
36. Project files are now `.truss` (the same JSON inside, schema unchanged). Optional keys (`support_angle`, `settle_u`, `settle_v`, `I`, `alpha`, `dT`) are written only when used, so 1.0 files open unchanged and simple projects stay simple. `.json` files still open.
37. Inclined roller: a support type with a surface angle (degrees from +x). The node's two DOFs are rotated into t (along the surface) and n (normal); n is restrained. K_ff, F_f and U_f are shown in these node axes; U, reactions and forces are reported in global x, y. A load with a component into the surface, or a settlement on an inclined roller, is an input error. The support tool's click cycle skips it, because it needs an angle.
38. Settlement: a prescribed displacement in a restrained direction (u and/or v), solved as F_f − K_fs·U_s. A settlement in a free direction is an input error. Changing or deleting a support clears its settlements, because they belong to that support.
39. Temperature: per element α and ΔT add the end forces EA·α·ΔT·(−l, −m, l, m) to the load vector, and the element force is P = (EA/L)·[l(uⱼ − uᵢ) + m(vⱼ − vᵢ)] − EA·α·ΔT.
40. Buckling: every compression element is checked against Euler's P_cr = π²EI/L² (pinned ends, K = 1). If I is left blank, the element is taken as a solid round bar of area A: I = A²/(4π). Elements with |P| ≥ P_cr are flagged as BUCKLES (red dashed halo on the canvas and in plots); the result is otherwise unchanged.
41. Colour by force (Results toolbar, on by default): each element is shaded from light to full blue (tension) or red (compression) in proportion to |P| / max|P|.
42. Dimensions and rulers (⋯ More, on by default): x spacings of the nodes are dimensioned under the truss and y spacings to its left (Model tab only); rulers along the bottom and left edges are labelled at the major grid lines.
43. Several nodes: box-select with the Select tool, Shift-click to add or remove; dragging one picked node moves all of them in one undoable step. Ctrl+C copies the picked nodes with the elements between them (supports and loads included); Ctrl+V pastes them two major grid steps to the right and picks the copy.
44. Import from Excel/CSV was added in 1.1 and removed again at the user's request (the Import buttons are gone, and so is the code behind them).
45. Installer: no installer tool was installed on the build machine, and none is downloaded by the build. `Trussiology-setup.exe` is a small PyInstaller one-file window (`packaging/installer/setup_app.py`) with the app zip inside; it unpacks it to a temporary folder and runs the per-user `install.ps1` (PowerShell, no admin, HKCU only). The zip also carries `Install.cmd` and an uninstaller. Windows' built-in IExpress was tried first but produced no file when run unattended. `packaging/installer/trussiology.iss` is used instead when Inno Setup 6 is present. The exes stay unsigned: signing needs a paid certificate.
48. Dark mode is the default. Switching under ⋯ More is remembered in `%APPDATA%\Trussiology\settings.json`.
49. A project that has never been saved is called "New project" (it was "Untitled"), and unsaved changes show as "● unsaved" next to the name (and "*" in the window title). A new truss is named "My truss".
46. Large trusses: force labels are skipped for elements shorter than 60 px on screen or off screen (a note says how many; zoom in to see them). Results lists longer than 30 rows use one text box. The text report prints [K] and [K_ff] only up to 40 DOFs, the Stiffness matrix tab draws at most the top-left 60 × 60 block of [K], and the PDF prints [K] and [K_ff] up to 60 DOFs and element matrices for up to 30 elements (else the first 10). Measured for 301 nodes / 599 elements: analysis 1.5 s, redraw 0.3 s, edit 0.4 s.
47. Fixed in 1.1: a truss with every DOF restrained crashed while printing its empty [K_ff]; long values in the Results summary were cut off and now wrap to a second line.
50. The start card ("Build your truss") is gone: a new truss opens on the empty canvas with the tool hint.
51. The first step is called **Units** (it was Setup). At each start the canvas shows a quiet 2.8 s welcome, "Welcome, Wageed" (Wageed is the default; ⋯ More → **Change name…** sets another, kept in `settings.json`), with a dimension-line rule, the date and "Ready for analysis". A field to type the name, and a confetti version, were tried and removed at the user's request.
52. With element properties on, E, A, I, α and ΔT sit one per line, so every field fits the panel.
53. App icon: the green truss mark from `assets/logo/wordmark.svg`. `scripts/make_icon.py` draws it with Pillow into `assets/icon/` (a multi-size `.ico` for the exes and shortcut, and PNGs for the window, taskbar and title bar), so no SVG library is needed. Run it again only if the logo changes.
54. Elements are drawn like steel members: a dark edge, a solid body and a thin light centre line. Results keep the same shape in the tension/compression colours.
55. Utilisation check: one allowable stress for the whole truss (Units step). Each element's utilisation is the worst of |σ|/σ_allow and the Euler buckling ratio |P|/P_cr, shown green up to 80 %, amber up to 100 % and red above, on the canvas, in the summary and in both reports. It is a simple check, not a design-code check (no resistance factors, slenderness limits or effective lengths).
56. Section library (`core/sections.py`): round bars, CHS tubes, SHS boxes and equal angles, with A and I calculated from the dimensions with sharp corners, so slightly above catalogue values for rolled shapes. I is the weak axis (v-v for angles), as buckling needs. Picking a section sets the element's A and I; E stays as it is..
57. Self-weight: a unit weight γ (force/length³) in the Units step adds γ·A·L/2 downward at both end nodes of every element. In a combination it takes the factor of case D when the combination has one, otherwise 1.
58. Load cases: the nodes always hold the active case's loads, and the other cases wait in the project (`cases`), so the solver, the drawing and the tables did not need to change. A combination such as `1.2D + 1.6L` is analysed when set; blank analyses the active case. `core/loads.prepared()` builds the analysed truss (combined loads plus self-weight) at the start of `solve()`, and the reports show those loads.
59. Load along elements: a w (force/length) on chosen elements is turned into nodal loads (w·L/2 at each end) in the active case at once. It is not stored as a distributed load, so it is edited afterwards like any nodal load.
60. Templates: Pratt and Howe (an even number of panels, so they are symmetric), Warren (no verticals) and Fink (three bottom panels). Each gets a pin on the left and a roller on the right, and is statically determinate. The template replaces the current truss (with the usual unsaved-changes question).
61. PDF title block: project number (Units step, saved in the project), "Prepared by" (the welcome name from ⋯ More → Change name), date and units.
62. Shift while drawing an element snaps to multiples of 30° and 45°. ⋯ More → Keyboard shortcuts lists the keys. The wordmark in the top bar is "Truss" in white and "iology" in green, as in the logo.
63. Not done from the suggestion list: code signing (needs a paid certificate), a test on a second laptop, and the GitHub release (waiting on the GitHub CLI sign-in).
64. Units: kN·m (stress kN/m²), kN·mm (kN/mm²) and kip·ft (ksf) were added to N·cm, N·m and lb·in; stress is always force per area of the same system, so no hidden factors.
65. Materials (`core/materials.py`): the allowable stress is the design strength: steel fy with γM0 = 1.0 (EN 1993-1-1), aluminium 6061-T6 f0/γM1 = 240/1.1 MPa, timber C24 ft,0,k·kmod/γM = 14.5·0.8/1.3 MPa. Picking a material sets E on every element, the allowable stress and γ (one undo step). Engineers using another code type their own allowable stress.
66. Slenderness: KL/r with r = √(I/A), limit 200 in compression and 300 otherwise (the usual AISC recommendations). K (default 1) also sets the buckling length, P_cr = π²EI/(KL)². Slenderness is part of the utilisation (KL/r ÷ limit).
67. Deflection check: the largest vertical displacement against span/limit, where the span is the width of the truss (leftmost to rightmost node). It is a serviceability check of its own, not part of the utilisation.
68. Envelope: several combinations in the Combination field, separated by `;`. Each is solved separately; each element keeps its largest and smallest force and its worst check, with the combination that caused it. The drawing, displacements and reactions show the governing combination (the one with the highest utilisation, or the largest force without one).
69. Auto-size: for every element, the lightest library section (smallest A) that passes stress, buckling and slenderness, using the envelope when there is one. The truss is re-analysed after each round until the choice stops changing (at most 12 rounds), because the forces of an indeterminate truss, and the self-weight, depend on the sections. Bars no section can satisfy get the largest one and are reported. It needs an allowable stress, and it is one undo step.
70. Member list: section (by matching A and I to the library, else Custom), length, A and weight γ·A·L, with totals, in the summary and both reports.
71. Mirror and repeat act on the nodes picked with the Select tool. Mirror reflects about the vertical line through the right-most picked node; repeat copies to the right by the picked width. Copies that land on an existing node join it, so shared verticals are not doubled. Elements and loads are copied (mirrored loads flip Fx); supports are not, so the user decides them.
72. DXF: plain-text DXF written and read without a library. Export writes LINEs (layer MEMBERS) and node numbers (layer NODES). Import reads LINE and LWPOLYLINE entities; ends closer than a millionth of the drawing size become one node; one drawing unit is one length unit of the truss; E and A are the defaults. Supports and loads are added afterwards.
73. The Units step scrolls, so it fits a 1366 × 768 laptop screen.
74. Version 1.2.0 holds everything added after the 1.1.0 release.
75. `gui/app.py` was split: file work (new, open, save, recovery, PDF, Excel, DXF) is in `gui/files.py` and editing actions in `gui/actions.py`, as mixins of the main window. Nothing else changed.
76. Spring supports: a stiffness kx, ky (force per length) at a node is added to the diagonal of K. Reactions are computed from the elements' K alone, so a spring's force appears as its reaction. Springs show only in the directions a support leaves free; "Spring" makes a node free with springs in both. Its start value is the stiffness EA/L of the stiffest element, to be overwritten.
77. Code check: EN 1993-1-1 only (AISC would double the work and each code needs its own verification). Tension N/(A·fy), compression N/(χ·A·fy), γM0 = γM1 = 1.0, fy = the allowable-stress field. Buckling curves (table 6.2): a for hot-finished tubes and boxes, b for angles, c for solid bars and custom sections. Euler buckling and KL/r stay in the check. Not covered: net area at bolt holes, cold-formed sections, angles connected by one leg (6.2.3, BB.1.2), so the report says what is checked. `core/checks.py` holds the check, so the solver and auto-size can never disagree.
78. Connection forces: per joint, the force each element brings in (what its bolts or welds must carry) and the support reaction. It is the force, not a bolt design.
79. Pre-camber: the node offsets are minus the displacements under case D with self-weight, unfactored (camber is for permanent load, not design load). It moves the nodes as one undo step; the user then analyses the cambered shape.
80. Moving loads: influence lines are found by a unit downward load at each deck node (the lowest or highest row of nodes). Between nodes a load reaches the truss through simply supported stringers, so influence lines are straight between nodes. A vehicle is axle loads with spacings; it crosses left to right in 400 steps plus every position with an axle exactly on a node (where the extremes of a piecewise-linear line are). Live load only: the model's own loads, heat, settlement and self-weight are left out.
81. Report options: the summary is always in the PDF; input, results, member list/hand check and the matrices can be left out, and sections are renumbered. The logo (PNG or JPG) sits on a white card in the title block. Both are kept in settings.json, not in the project.
82. Excel: a real .xlsx written with the standard library (no new dependency): six sheets, numbers stored as numbers, bold frozen header row. Checked by opening it in Excel.
83. Animation: the load is applied once, from 0 to 100 % over 2.5 s with an ease-in-out curve (like a slow load test), and the truss then stays in its deflected shape; the analysis is linear, so each frame is the final deflection times the load fraction. An earlier version swung back and forth, which looked bouncy. "Load applied n %" shows the progress; ↻ Replay runs it again. About 60 frames/s, by moving the existing canvas lines.
84. Step-by-step K: the global matrix after the first n elements, with the cells of element n ringed; springs are noted at the last step.
85. Quiz: the truss is solved inside the quiz window, so the answers never show on the canvas. Within 2 % of the answer, or 0.1 % of the largest force for zero-force members, counts as right.
86. Examples: four feature examples (Pratt footbridge, Fink roof with wind, braced panel on a spring, heated chord with settlement) made by `scripts/make_examples.py`, so they can be rebuilt after a model change. The loads are realistic but illustrative, not taken from a real project.
87. Start-up screen: while the main window is built, a 520 × 320 dark card shows the truss mark drawing itself stroke by stroke, then the name and a subtitle fading in, with a progress line and the version. About 2.7 s in all, then it fades out; a click skips it. It is drawn with Tk shapes, so it stays sharp at any display scaling. Only the real start-up shows it (not the self-test or the tests). After it, the window opens maximized (not true full screen, so the Windows taskbar and the window buttons stay).
88. Elements are drawn as round steel tubes: six stacked lines from dark edge to a highlight offset towards the top-left, so they read as lit cylinders, with a welded collar under each joined node. Chosen over angles with gusset plates (cluttered on large trusses, and suggests bolts the app never designs) and painted boxes (green paint clashes with green = OK). In Results the same tube is tinted by utilisation or force.
89. Proof of features: `tests/feature_map.py` links each of the 71 features to the tests that check its results, and `scripts/verify_features.py` runs them and writes `docs/verification.md`. Results are checked against independent methods (method of joints, virtual work, lever rule, direct load placement), a published EN 1993-1-1 worked example (Designers' Guide example 6.7) and a second program, anaStruct (`scripts/cross_check.py`, a scratch install only, not a dependency). The installer is checked by hand (`docs/manual-checks.md`).
90. Envelopes: strength picks the governing combination, but deflection, slenderness (limit 200 if any combination compresses the member) and buckling take the worst combination of their own, so one combination cannot hide another's failure.
91. Deflection is measured from the straight line between the outermost supports, so support settlement (a rigid movement) is not sag; a truss with no width has no deflection check.
92. Fewer pop-ups: Pre-camber and Repeat ask nothing. Repeat adds one bay per press and moves the pick to the new bay; a toast says what changed and Ctrl+Z undoes it.
93. Exports are named "<truss> – <what> – <date>.ext" (characters Windows does not allow are dropped), and every Open, Save and Export dialog starts in the last folder used (`last_dir` in settings.json).
94. `scripts/build.ps1 -Out <folder>` builds somewhere other than dist, so a build can run while a copy in dist is open.
95. **Frame elements (Phase 1).** A member is a truss bar or a frame (`Member.frame`), so old files and every truss result are unchanged. A frame is the 6 × 6 Euler-Bernoulli beam-column (no shear deformation, no second-order P-Δ effects, small displacements). Project keys added, all optional: `frame`, `hinge_i`, `hinge_j` on members and a top-level `member_loads` list; support value `fixed`.
96. **Rotation DOFs only where needed.** A node gets θ only if a frame end is rigidly joined to it. A pure truss keeps the u1, v1, u2, v2 … numbering (so every teaching view and lecture example is unchanged), a node where all frame ends are pinned has no θ (it would otherwise be a singular rotation), and a mixed model numbers u, v, θ node by node.
97. **Pinned frame ends** are moment releases removed by static condensation at element level, not extra nodes. The element matrix shown is the condensed one: 6 × 6 with both ends rigid, 5 × 5 with one pinned end. A frame pinned at both ends is exactly a truss bar in stiffness but may still carry a load along it (it then bends as a simply supported beam).
98. **Fixed support** restrains u, v and θ. At a node with no rotation DOF (only truss bars or pinned frame ends) it acts as a pin, and its moment reaction is not listed. The support-tool click cycle now ends Normal → Fixed → Free.
99. **Loads along elements** are stored per load case (`MemberLoad.case`), so switching cases does not move them; combinations factor them like node loads. w is per unit length of the element (not of its horizontal projection), linear from w at node i to w at node j, in a global direction, or "Across" (local, to the right of i → j). Only frame elements take them: on a truss bar it is an input error, and the old "spread to the nodes" behaviour stays for truss bars. Applied nodal moments and point loads between nodes are not available (put a node there).
100. **Self-weight on frames** is a uniform load γA along the element (dead-load factor applies); truss bars keep γAL/2 at each node.
101. **Sign convention.** N > 0 tension; M > 0 sagging, i.e. tension on the local −y side (the right of i → j, the underside of a beam drawn left to right); V = dM/dx. M is drawn on the tension side, N and V on the local +y side when positive. "P" for a frame (labels, colours, buckling, envelope) is the end axial force with the larger magnitude.
102. **No member check for bending.** Utilisation, EN 1993-1-1 and auto-size cover axial force only, so frame elements get no utilisation (instead of a misleading axial-only "OK") and auto-size leaves their sections; a warning says so when an allowable stress is set. Euler buckling and KL/r are still reported for compressed frames. Combined N + M checks (EN 1993-1-1 6.2.1 and 6.3.3) need section moduli and are left for a later phase.
103. **Envelope with frames**: the drawing, diagrams and end forces are those of the governing combination; there is no envelope of M or V along the members yet.
104. **Timings** (`scripts/time_models.py`, braced grid, dense numpy solver, this PC): 300 nodes / 821 elements: 0.7 s as a truss, 1.3 s with rigid frame horizontals and verticals. 3008 nodes / 8773 elements: 112 s as a truss, 288 s as a rigid frame grid (9024 DOFs). The time goes into dense work that grows with n³: the SVDs for the mechanism test and the condition number, T·K·Tᵀ, and copying K into lists for the teaching views. A sparse solver (scipy, already approved) with a cheaper stability test is the fix; it was not done in this phase.
105. Frame benchmarks were taken from published closed forms (AISC table 3-23, Roark table 8.1, Kleinlogel). NAFEMS frame benchmarks were not used because their documents are not available here. The Pratt "continuous chords" comparison has no published number: the check is against the same truss pin-jointed (and that I → 0 recovers it).
106. A seventh example, the steel portal frame (`example7.truss`), shows fixed bases, loads along the beam in cases D and L, wind in case W, and two combinations.
107. The mechanism test (decision 15) now scales K_ff by its diagonal (D^−½ K D^−½) instead of by its largest entry, because with rotations K mixes force/length and force·length terms and a slender frame could look singular. The tolerance is unchanged (1 × 10⁻¹⁰); every earlier mechanism test gives the same answer.
108. **Buckling (Phase 2)** solves K φ = λ(−K_g) φ on the free DOFs, with K_g from the element forces of the analysed loads (the governing combination for an envelope). λ multiplies those loads; the mode shapes are scaled to a largest component of 1. It is dense (Cholesky, then `numpy.linalg.eigh`), so no scipy: a sparse eigensolver would need the dependency approved first. Each element's K_g is the consistent geometric matrix (cubic, 6/5 and L/10 terms), with hinged ends condensed the same way as K, which gives the truss bar's (P/L)·[1 −1; −1 1] exactly.
109. **Euler tests and effective lengths.** The fixed-fixed column (K = 0.5) cannot take its compression at a fixed top (the same node would carry the load in v), so the test gives the element forces directly. This is exact for an inextensible column, whatever the load's place. The fixed-pinned case is K = 0.699 (π/4.4934), not the rounded 0.7.
110. **P-Δ** uses the element forces of the previous pass in K_g and repeats until the largest displacement change is 10⁻⁹ of the largest displacement (at most 100 passes). Two cases say "does not converge": a pass that grows past 10⁶ times the first-order displacement, and a converged state whose K + K_g is not positive definite (Cholesky fails), which is what happens at and above the critical load. The amplification (largest second-order over first-order displacement) is in the steps.
111. **Tension-only and compression-only members** (`only` on a member, "tension" or "compression") are switched from the elongation they have at the current displacements, also when they are slack (the force they would carry if active). Zero forces keep their state. A slack member has no stiffness and no load, and its matrix is shown as zero. The passes stop when no state changes; a state that returns to an earlier one, or 50 passes, says the members do not settle. The steps name the slack members. A mechanism left by slack members is still reported as a mechanism.
112. **One field, not two.** `only` is a single value (blank, "tension" or "compression"), so a member cannot be both. Old `.truss` files open (no key = both ways); `second_order` is written only when on, and so is `only`. The elongation test applies to frame members too (their chord strain), and a slack frame loses its bending stiffness as well.
113. **P-Δ and the mechanism check.** The mechanism test uses the linear stiffness (unchanged). A second-order stiffness that is not positive definite is reported by the P-Δ check (decision 110), not as a mechanism.
114. **Slender truss (Phase 1 known issue).** Span/depth 1000 with four bays solves (smallest scaled singular value 1.6 × 10⁻⁹). The margin is thin: span/depth 2000 with two bays gives 1.25 × 10⁻¹⁰ against the tolerance of 10⁻¹⁰ in `find_mechanism`. That check is not part of the buckling work, so it is left as it was. A relative tolerance (about 10⁻¹² of the largest singular value) would give more room; not done here.
115. **Buckling window.** ⋯ More → **Buckling modes…** lists the three lowest load factors. **Show mode** draws the shape on the canvas and swings it (2 s per swing, until ■ Stop). The tables keep the analysed loads; the shape is the canvas's only. Mode shapes show node translations; the rotations of frame ends are not drawn.
116. **Timings, Phase 2** (`scripts/time_models.py`, same braced grid, this PC): 300 nodes / 821 elements: truss solve 0.8 s to 1.4 s (two runs), rigid frame grid 1.5 s to 2.3 s, buckling modes (3 requested, dense) 4.6 s, P-Δ solve of the frame grid 7.5 s. 3008 nodes / 8773 elements: truss solve 139 s, rigid frame grid 478 s (Phase 1 recorded 288 s for the frame grid on this model; the difference is not explained, and the run was not repeated). Buckling and P-Δ were not timed at 3000 nodes: the dense eigenproblem is 9000 × 9000 and a P-Δ solve costs one full solve per pass (about 8 minutes per pass for the frame grid), so both need a sparse solver first.
117. **Phase 3, dynamics, runs from code.** `core/dynamics.py` (mass, modal analysis) and `core/spectrum.py` (EN 1998-1 spectrum, combination) are pure core modules. The window does not show modes, animation or seismic results yet (see Not done in the report). The solver and the GUI are unchanged, except for the optional `mass` key on nodes.
118. **Mass source.** Element mass is γ·A·L/g, with g = 9.80665 m/s² in the project's length unit (so γ is the unit weight and no density is typed). A nodal mass `Node.mass` (force·s²/length, in x and y) is added on top. Changing units scales the nodal mass like a force over length, so 1 N·s²/cm becomes 100 N·s²/m. Old files without the key open unchanged.
119. **Consistent mass is the default.** The element's cubic and linear shape functions give the exact mass of the element in its own axes; a rigid translation carries exactly ρAL. The lumped form puts half the element mass at each end, translation only, and gives no rotary inertia.
120. **Massless DOFs are condensed.** A rotation with no mass (every frame rotation in the lumped form) is removed from K by static condensation before the eigenproblem. For lumped frames this is exact, because a DOF with no inertia has a purely static equilibrium. A pinned frame end is condensed in the same way as its stiffness (the element is the same whichever form is used), so its total mass stays ρAL.
121. **Supports carry no mass.** The eigenproblem runs on the free DOFs only. Mass placed on a restrained DOF (an element end or nodal mass at a support) is left out of the dynamic model but counted in the total mass, so the mass ratios add to less than 100 %. A pinned support that carries a frame's mass is the usual case.
122. **Natural frequencies** are solved with numpy only: L⁻¹KL⁻ᵀ with M = LLᵀ, then eigh. No dependency was added. The dense solver is O(n³) in the free DOFs; the 3000-node timing in decision 131 shows the cost. A sparse solver (scipy eigsh) would remove the limit, and it needs your approval before it is added.
123. **Mode shapes** are mass-normalised (φᵀMφ = 1) for the analysis and scaled so the largest translation is 1 for drawing. Their sign is arbitrary. Participation Γ = φᵀ M r with r the unit ground translation in x or y; the effective mass is Γ² and the ratio is Γ²/(total mass).
124. **Number of modes.** The spectrum analysis uses the fewest modes whose effective mass reaches 90 % in both directions (EN 1998-1 cl. 4.3.3.3.1); the user may also set a fixed number. The rule of 3√n modes is not applied, because a truss has no storey count. The 90 % check is reported, so a short list is visible.
125. **Spectrum inputs.** agR is the reference peak ground acceleration as a fraction of g; ag = γI·agR with γI from Table 4.3 (I 0.8, II 1.0, III 1.2, IV 1.4). Ground type A–E and spectrum type 1 (Ms > 5.5) or 2 (Ms ≤ 5.5) give S, TB, TC, TD from EN 1998-1 Tables 3.2 and 3.3. η = √(10/(5+ξ)) with 5 % damping (η = 1), q is the behaviour factor, β = 0.2.
126. **Design spectrum for q = 1.** The cl. 3.2.2.5 formulas divide by q; for q = 1 the elastic spectrum is used instead, because the 2/3 branch is not an elastic value.
127. **Directions and combinations.** x and y are analysed separately. EN 1998-1 combines them with the 30 % rule or with SRSS; the code does not add them, and it does not combine seismic effects with gravity. Use the combination field with the seismic case when that is needed.
128. **Combined values are magnitudes.** A modal combination has no sign, so displacements, reactions, bar forces, end forces and N, V, M diagrams are shown as absolute values per point. Base shear is combined the same way; per mode it equals m_eff·Sa, which is checked in the benchmarks.
129. **Modal forces** use the pseudo-static load p = Γ·M·φ·Sa, whose static solution is u = Γφ·Sa/ω². Bar forces, end forces and reactions come from that displacement with the usual element matrices and zero member loads.
130. **CQC** uses the Der Kiureghian correlation coefficient with equal damping in all modes. With well-separated frequencies it equals SRSS to within 10⁻⁴, and with equal frequencies the modes add.
131. **Timings** (`scripts/time_models.py`, the same braced grid as decision 104, dense numpy, this PC, unit weight γ for the mass): 300 nodes / 821 elements, truss: static 1.9 s, modal (540 modes) 3.2 s, spectrum (10 modes) 5.0 s; 300 nodes, rigid frame grid: static 3.9 s, modal (840 modes) 7.4 s, spectrum 11.3 s. 3008 nodes / 8773 elements, truss: static 233 s, modal (5828 modes, all of them, dense) 400 s, spectrum 424 s. The spectrum figure includes a second modal analysis, because `analyse()` recomputes the modes; it could reuse them. The 3000-node frame grid was still running when this was written.
132. **Verification sources.** The simply supported beam (closed form, consistent mass with 80 elements, first three symmetric modes and 8/(n²π²) participation within 2 %), the two-storey shear frame (Chopra, within 1 %), and the EN 1998-1 spectrum branches (hand values from the clauses, tests in `tests/core/test_benchmarks.py`). The published EN 1998 numerical example (JRC EUR 25204, 2012, periods and modal masses) was found but not checked here: its text could not be read in this session, so no number is taken from it.
133. **Not done in Phase 3:** mode shapes and their animation on the canvas, modal and seismic tabs in the Results drawer, the teaching view of M beside K, and the sparse eigensolver. Each is listed in the CHANGELOG as not yet done.

134. **Phase 4: load codes, and what is not done.** Added: EN 1990 combinations (STR set B at ULS; characteristic, frequent and quasi-permanent at SLS), ASCE 7-16 LRFD and ASD combinations, a national annex table, and EN 1991-1-3 snow on a uniform roof. The **Fill from code** control in the Loads step writes the combinations into the Combination field, where the envelope takes them. **Not done:** wind (EN 1991-1-4), the EN 1993-1-1 checks (net section at bolt holes, angles by one leg, N + M, lateral-torsional buckling), the AISC 360-22 member checks, gusset-plate connections (EN 1993-1-8), a GUI for the annex and the load categories, and a snow panel. Each check needs a published worked example before its results can be shown, and none was available offline: a search for a net-section example returned one whose arithmetic does not agree with itself. A wrong design check is worse than a missing one, so none were added.
135. **EN 1990 STR set B.** Eq. 6.10a (γG = 1.35 on permanent, ψ0 on every variable case) and eq. 6.10b (ξ = 0.85 on permanent, γQ = 1.5 on the leading case), each variable case taking the lead in turn. Only unfavourable permanent load (γG,sup) is generated; the favourable combinations with γG,inf = 1.0 are not, so a favourable dead load (for example a lifting wind) can be under-checked. Add them by hand (for example `1.0D + 1.5W`) if that matters.
136. **Load categories.** A case's EN category comes from the project's `load_kinds` (permanent, A–H, snow, wind, temperature), else from its name: D permanent, L category B (offices), Lr roof category H, S snow, W wind, T temperature. A case with no category is an error that names it. The category B for L is a default, not a judgement about the building: a shop (D), storage (E) or a category C hall needs `load_kinds` set in the file, because the panel has no control for it yet.
137. **ψ factors and the annex.** The values are EN 1990 Table A1.1 as listed in `core/national_annex.py`: categories A/B 0.7/0.5/0.3, C/D/F 0.7/0.7/0.6, E 1.0/0.9/0.8, G 0.7/0.5/0.3, H (roof) 0/0/0, snow 0.5/0.2/0, wind 0.6/0.2/0, temperature 0.6/0.5/0 (ψ0/ψ1/ψ2). The sources found for this disagreed on the snow, wind and roof values, and the CEN text itself was not available, so these must be checked against the CEN text and the national annex before use. The annex overrides (`annex` in the file) store only the values that differ from these defaults; γM2 = 1.25 is kept there for the net-section check that is not built yet.
138. **ASCE 7.** The LRFD combinations (ASCE 7-16 §2.3.2, seven) and the ASD combinations (§2.4.1, nine) are written from ASCE 7-16 and checked against that list in the tests; the text of ASCE 7-22 was not checked. A group "(Lr or S or R)" gives one combination per case that exists; a term marked optional (written with ?) is dropped when none of its cases exists; a combination with a required missing case (for example 1.0E with no E) is not generated. ASD combination 7 uses 0.75 × 0.7 = 0.525 on E.
139. **Envelope.** Generated combinations are joined with `;` into the Combination field, so each is solved on its own and the worst result governs, as in decision 68. An empty list (no case fits) is reported instead of writing an empty field.
140. **Snow, EN 1991-1-3.** s = μ1·Ce·Ct·sk with Ce = Ct = 1. μ1 = 0.8 up to 30°, 0.8(60° − α)/30 between 30° and 60°, 0 from 60°; the 30–60° formula is from the clause table as remembered, the search returned only the 0.8 plateau, so verify it against the CEN text. Each top-chord node carries μ1·sk times half the horizontal distance to each neighbour, in the truss's force/length² units. Only the uniform arrangement is generated; the asymmetric arrangement, drifting, and the exposure and thermal coefficients are not, and the roof must be given as a list of top-chord nodes.
200. **Catalogue files (Phase 5).** Each catalogue family is one CSV in `src/trussiology/data/sections/`, read by `core/catalogue.py` and bundled with the app. The header names the source and edition and states the units (mm). The parser refuses a file with a missing header line, a wrong column list, a blank or repeated name, a non-positive A, I, W or mass, Imin above the larger of Iy and Iz, or an i that is not √(I/A) to 3 %. A family with no file has no sizes and is not in the Elements picker, so the picker is unchanged until a family is entered.
201. **No catalogue numbers are entered yet.** The published EN 10365 / EN 10210 / EN 10219 and AISC tables were not available in the session that built this phase; the search tools returned secondary extracts with garbled columns. The rule is to enter a value only from a table that can be cited, so IPE, HEA, HEB, UPN, CHS, SHS, RHS, the EN angles and the AISC W, HSS and L shapes are all left out. Entering a family means adding its CSV (the format is in that folder's README.md) and a check of several sizes against the table, cited in docs/benchmark-sources.md.
202. **One I per element.** A catalogue size keeps A and I = Imin, the axis that buckles (the weak axis, or v-v for an unequal angle). Frame bending uses the same I, so a strong-axis IPE is analysed with its weak-axis stiffness: conservative for deflections and moments, but not the full biaxial behaviour, which needs a second I in the model.
203. **Buckling curves for the catalogue** (EN 1993-1-1 table 6.2): IPE, HEA, HEB, angles and AISC W and L use b; CHS, SHS, RHS and AISC HSS use a; UPN uses c, because channels are not a row of the table (an assumption, stated in docs/benchmark-sources.md).
204. **Design groups.** An element has an optional `group` and the project keeps the names in `groups`. Auto-size gives every element of a group one section: the lightest in the list that passes for all of them, each with its own forces and K·L. Elements outside a group are sized one by one, as before, and frame elements keep their sections.
205. **Group summary** in the text report (section, elements, length, weight per group; "mixed" when the sections differ). The CSV, Excel and PDF reports do not list groups yet.
206. **Picker by family.** The Elements step offers a family first, then the size. The calculated families (Round bar, Tube, Box, Angle) are always there; a catalogue family appears only when its file has sizes. Custom is shown when the A and I match no library size.
207. **Thickness bands.** `material_in(name, units, thickness_mm)` takes the yield strength of the band the thickness falls in: S355 (355, 345, 335, 325 MPa at 16, 40, 63, 80 mm) and S460 (460, 440, 430, 410 MPa). A thickness above 80 mm is an error. The GUI does not ask for a thickness yet, so it uses the thinnest band (≤ 16 mm), as before; for thicker plates that is not conservative, and the user must set the allowable stress by hand.
208. **New grades: A992 and A500 Gr C** (round 46 ksi, rectangular 50 ksi). Their yield values come from AISC secondary sources. E = 200 GPa for A992 was not in the sources and must be checked against AISC 360 §A3.1 before use. US grades go through the EN 1993 formula (fy / γM0), not AISC 360; the design code says so in the report.
209. **Optional keys, old files open.** `groups` (list of names) on the project and `group` on an element; a file without them loads as before, and a wrong type is a file error.
210. **Not changed, to check:** the existing C24 tension value ft,0,k = 14.5 MPa differs from the 14 MPa that EN 338 gives, as far as the author recalls. It is not changed here, since the change would alter the allowable stress of timber models.

300. **3D is a separate model** (`core/space.py`, `Space`), not a 2D `Truss` with a z. A project is 3D only by the optional key `"dim": 3`. The 2D loader refuses a 3D file, and the 3D loader refuses a 2D file. 2D files and code are unchanged, and old `.truss` files still open.
301. **Input is text, one node or member per line** (`node id x y z fix=… load=…`, `member id i j E A frame G= J= Iy= Iz= roll= relI= relJ=`), in the 3D window. No table editor and no 3D library: the view is matplotlib's 3D axes. Parse errors name the line.
302. **DOFs.** Translations (ux, uy, uz) are at every node. The three rotations are at a node when a frame end there keeps any rotation, so a truss node in a frame model is still stiff. Releases are rotations in each member's local axes. A rotation that every member releases (a hinge) has no stiffness and is not a DOF; a load there is an error. A node with no members, or a mechanism, is reported with the DOF names.
303. **Local axes and roll.** x runs from node i to node j. y lies in the vertical plane through the member, with a positive global Z component (a vertical member takes global X for y). Roll turns the pair about x. A horizontal member's y is global up, so a vertical load bends it about I_z.
304. **Stability check.** The scaled K_ff is Cholesky-factored; a failed or tiny pivot (below 10⁻¹³) is a mechanism. A condition number would need an SVD, which is too slow at 9000 DOFs.
305. **Not in 3D yet** (2D only): member loads and self-weight, temperature, support settlement, springs, load cases and combinations, design checks, buckling and P-Δ, tension-only members, section catalogues, and PDF, Excel and DXF output of 3D models. The 3D window shows results as text and in the view.
306. **Verification sources.** The tripod and the cantilever with torsion are closed forms. The tower is a four-leg pyramid checked by symmetry: no textbook tower with printed numbers was found, so the check is not a textbook benchmark.
307. **3D view.** Left-drag turns the model (matplotlib), the wheel zooms, and right-drag pans the centre in world x and y (approximate: it is not screen-aligned at other views). Tension is red, compression blue, the deflected shape is dashed (scaled to a tenth of the model's size).
308. **Timings, Phase 6** (`scripts/time_space.py`, this PC): 300 nodes / 2723 bars (truss, 900 DOFs): 1.3 s. 300 nodes as a rigid frame grid (1800 DOFs): 3.8 s. 3000 nodes / 32996 bars (truss, 9000 DOFs): 35.8 s, with the dense K of about 650 MB. The 3000-node frame grid (18000 DOFs, about 2.6 GB per dense copy) was not run: it needs the sparse solver of Phase 7.
600. **3D drawing, work plane (Phase 9, item 1).** A work plane is perpendicular to x, y or z at an offset, with a grid spacing (`core/space_draw.py`, `WorkPlane`). A click is mapped to the plane by the 3 × 3 linear system from the view's projection matrix: the two view rows of M (with the click's projected coordinates) fix the view ray, and the plane is the third equation. The projected coordinates are the ones `mpl_toolkits` gives (`proj_transform`), and `ax.transData` maps them to pixels. The mapping is not the −1…1 axes box: a test renders a marker and checks it lands within 2.5 px of the computed point.
601. **Drawing edits are whole-model edits.** Each edit (add node, add member, delete, copy, a drag) parses the text input, applies one pure function from `core/space_draw.py` (each returns a new `Space`), writes the text back with `to_text`, and solves. The undo stack keeps the text before each edit. Typed comments are lost on the first drawing edit, because the text is regenerated; typing still works in between.
602. **Modes and rotation.** Turn (the default) leaves left-drag to matplotlib. The other modes call `mouse_init(rotate_btn=[])`, so a drag does not turn the view; a click is a press and release within 4 px. Right-drag pan and the wheel zoom are unchanged.
603. **Picking.** Nodes within 10 px, members within 6 px of the segment, in screen pixels. A Select drag of a selected node moves the whole selection by the snapped delta from the press point, so the nodes keep their spacing and the move is one undo step.
604. **New members** take the section and material of the last member (or E = 2 × 10⁷ and A = 1.0, the example's values in N and cm, for the first); they are not given releases or a roll. A member between two nodes that already have one is refused, and so is a node on an existing node.
605. **Copy to level** copies the chosen nodes along the plane's normal and every member whose two ends are copied; a copy that would land on a node is refused and nothing changes. Member IDs and node IDs continue from the largest in use.
606. **Empty model.** Solving a model with no nodes returned an error (the stiffness matrix had no entries to take a maximum of); it now solves to nothing, so the window can start empty. Found by the drawing tests, not by any user report.
607. **Grid lines** are drawn over the view's extent with the grid step, doubled until there are at most 40 lines in each direction; they are a guide only, and do not snap anything else.
608. **Not done (drawing).** Node and member tables and their editing (item 2), a hover marker that shows the snapped point before a click, and a visual check of the drawing on a real screen (the tests drive the handlers and the mapping, not the pixels).
609. **3D tables (Phase 9, item 2).** The Input text tab has two more tabs, Nodes and Members. Nodes show id, x, y, z, the fix pattern (supports), and Fx to Mz (loads); members show id, i, j, E, A, frame, G, J, Iy, Iz, roll and the releases. Supports and loads are columns of the node table, not separate tables, so one row is one node. Double-click edits a cell; the edit is one undo step and goes through `core/space_draw.set_field`, which refuses bad text with a message. Selecting rows selects them in the drawing; Delete removes them.
610. **Comments in the text input.** A drawing edit keeps the full-line comments (lines that begin with #) at the top of the text; a comment after an item is lost with that item (decision 601 is updated by this).
611. **Text output.** `to_text` writes `fix=` only when a node has a restraint, so free nodes read `node 1 0 0 0`. Parsing is unchanged.
612. **Not done (item 2).** Adding rows from the tables (drawing does that), sorting, and a table for springs or settlement, which do not exist in 3D yet.
613. **3D loads (Phase 9, item 3).** Three kinds of load are stored in `Space.loads`: nodal loads (vector Fx…Mz at a node), member loads (uniform q per length, or a point P at a distance from node i), and self-weight (a direction; the weight is γ·A per length of each member, γ being the member's `gamma=` unit weight). Each load belongs to a case; a load given no case, and every `load=` on a node, is case `L`. Text: `mload`, `nload`, `selfweight`, and `combo NAME CASE=factor …`. Member loads are for frame members only, and their axial component is an error (a truss takes nodal loads); the axes are local (the member's own) or global.
614. **Equivalent loads.** A uniform load gives the consistent nodal loads ∫N·q (qL/2, ±qL²/12 for the rotations, with the sign of the rotation's direction for z); a point load uses the Hermite shape functions at its position. Released ends are condensed (`frame.condense`), so a pin-ended member carries its load exactly. End actions are k·u − f_eq, so the shears and moments are those of the loaded member; the member's N is unchanged, since there is no axial load.
615. **Self-weight of a truss bar** is half of γ·A·L at each end, the same lumped convention as the 2D solver (decision 100). A frame member's self-weight is a uniform load, so a frame and its uniform load give the same result.
616. **Combinations and the default.** A solve is for one combination, or for every case together when none is chosen (the window's "Solve for" box). A combination's load vector is the factored sum of its cases, so the solve is linear and each combination is one solve; the tests check this against the separate cases (superposition).
617. **Verified.** Cantilever under uniform load (qL⁴/8EI) and tip load (PL³/3EI), a pin-ended beam under a midspan load (PL³/48EI), the reactions of a point load on a pin-ended span (Pb/L and Pa/L, exact at any mesh), a hanging bar's lumped weight (N = W/2, total reaction W), a planar cantilever with two elements against the 2D solver (tip deflection to 10⁻⁹), global and local axes of one load, superposition, and equilibrium with member loads and self-weight together. The closed forms are in `tests/core/test_benchmarks.py`; the rule tests in `tests/core/test_space_loads.py`.
618. **Pin-ended members need torsion restraint.** A pin-ended beam in 3D must have one end that restrains rx (`fix=xxxx--`). Without it, the rigid rotation of the whole beam about its axis is a mechanism, and the solver reports it as one; this is correct, not a bug.
619. **Not done (item 3).** Loads have no table of their own in the window (they are edited in the text input; the node loads are in the Nodes table), no axial or torsional member loads, no temperature, settlement or springs in 3D, and the results and diagrams for member loads are item 4.
620. **3D internal forces (Phase 9, item 4).** `core/space_results.member_profile` gives N, Vy, Vz, T, My and Mz at stations from node i to j, from the end actions and the member's loads (uniform, point, self-weight), by statics on the piece from node i to each station, with the sign flipped. Sign: N tension positive; Mz and My sagging positive (the 2D convention, decision 101); Vy = dMz/dx. A truss bar has N only (the other quantities are zero). The results tab "Member forces" lists the two ends of each member; the **Diagram** box draws Mz or My as a purple line off the member, scaled to 15 % of the view.
621. **Checked.** A cantilever under uniform load has −qL²/2 at the wall and V = qL (the hogging moment, so the sign is right), a pin-ended span under uniform load has +qL²/8 at midspan, a pin-ended span under a point load has Pab/L at the load, and dM/dx matches V across a station. The closed forms are in `tests/core/test_benchmarks.py`.
622. **Not done (item 4).** The PDF and Excel reports for 3D models (the text report lists the reactions, N, σ and the end forces, which is the only report for now), the result diagrams for N and shear as drawn shapes (N is shown by colour, the shear is not drawn), envelopes over combinations (one combination is solved at a time), and the deflected shape along the members (only the nodes are moved, as before, decision 307).
623. **3D design checks (Phase 9, item 5).** Truss bars get the 2D axial check: `core/space_design.py` calls the 2D functions (`checks.passes`, `strength_ratio`), with the bar's length as the buckling length (K = 1), I = min(Iy, Iz), and the buckling curve from the section named by `section=` (the 2D family rule, decision 203). The allowable stress and code are `design allowable=… [code=en]`; the code is "" (allowable stress) or EN 1993-1-1, as in 2D. Frame members are not checked (decision 102). A bar with no Iy and Iz has no buckling check, so it is not checked, and the summary says so.
624. **Auto-size** works as in 2D (`design.auto_size`): each truss bar gets the lightest section that passes, the forces are taken from one solve per round, and the rounds repeat until the choice settles (at most 12). It sets A, Iy = Iz and the `section=` name. The window's **Auto-size bars** button applies the choice as one undo step, and names the bars that fail even with the largest section.
625. **Cross-check.** A planar triangle sized by the 2D `auto_size` and by the 3D one gives the same section for every bar, under both the allowable-stress and the EN 1993-1-1 rule (`tests/core/test_benchmarks.py`). A tension bar's utilisation is N/(A·allowable), checked in closed form.
626. **Not done (item 5).** The 2D rules for design groups, the bending and combined checks (N + M, lateral-torsional buckling), and the EN checks not in 2D (decision 134), are not in 3D. Sections are not checked for frames, as in 2D.
627. **3D P-Δ (Phase 9, item 6).** `design` is unchanged; the `pdelta` line (or the **P-Δ** switch in the window) turns on the second-order analysis. Each pass adds the geometric stiffness of the member forces of the previous pass to the frame and truss bars, until the displacements settle (relative 1e-9). Bars are local: the transverse N/L term for a truss bar, and the standard 12 × 12 frame term (P/30L) in both bending planes. It is the 2D rule (`core/stability.py`, decision 110) in 3D. A displacement a million times the first-order one means buckling, and the solve says so.
628. **Checked.** A cantilever column buckles at π²EI/(4L²) in both bending planes, with the next mode at 9× (`test_euler_buckling_of_a_cantilever_column_in_3d`). Its tip sway under compression P and tip load H matches (H/P)(tan kL/k − L) with k = √(P/EI) to 1e-4 (`test_pdelta_tip_deflection_matches_the_beam_column_closed_form`). The formula is derived from the beam-column equation with the tip moment.
629. **Buckling (3D).** `buckling_factors` solves K φ = λ(−K_g) φ with the first-order member forces, as in 2D, and returns the lowest λ (the loads times λ buckle). Frame members with released ends use the unreleased geometric term (a shortcut, noted in the code). The window reports the three lowest λ when anything is in compression.
630. **Tension-only and compression-only bars (3D).** The `only=tension` or `only=compression` option on a truss bar is switched on and off as in 2D (decision 111): a bar with the wrong force goes off, and an off bar whose elongation would give the force it may carry comes back on. A planar truss with two X bracing bars that are tension-only gives the same forces and slack bar as the 2D solver (`test_tension_only_bars_match_the_2d_solver`). The window lists the slack bars.
631. **Templates and examples.** `core/space_templates.tower` makes a square tower (a ring at each level, legs and an X brace in each face), pinned at the four base corners. Under a symmetric load on the top corners, each base carries a quarter of the load: the closed form in `test_symmetric_tower_shares_a_symmetric_load_equally`. The Tower… button in the window makes one; `examples/space_tower.json` is a 3D example file.
632. **Not done (item 6).** Buckling mode shapes are not drawn (only the λ values). The P-Δ is not drawn as a deformed shape. The 3D P-Δ has no member loads on the deflected shape (member loads are applied at the undeformed position, as in 2D). Torsional geometric stiffness is not included, so a frame in torsion-buckling is not captured. Tower is the only template (the 2D Pratt, Howe, Warren and Fink have no 3D form yet). Tension-only switching for a non-settling set reports the bars, but no example makes it happen. PDF and Excel reports for 3D are still missing.
633. **The 3D editor is a tab of the main window (Phase 9, item 7).** `SpaceWindow` is a frame in the main window's wide area; the **3D** tab (and File > New 3D model) shows it, and the same editor comes back with its model when you return. Its results and the 2D tabs do not share state. **Support** is a drawing mode: click a node to set pin, fixed or free (`fix=`), one undo step. Placing nodes is still on the work plane (XY, XZ or YZ, at an offset), not free in space.
634. **3D viewport (CAD rebuild, step 1).** The 3D view is `gui/viewport3d.py`, an orbit camera drawn on a Tk canvas (no matplotlib, which supersedes decision 301's view). The camera has a view direction, screen right and screen up, all unit vectors; the projection is parallel (default) or perspective. `get_proj` returns the 4 × 4 matrix that `core.space_draw` uses for picking and the work plane, so both projections use the same maths. Middle-drag pans, Shift + middle-drag orbits, left-drag orbits in Turn mode, and the wheel zooms about the cursor. The ViewCube (top right) turns the view to a face, the axes marker (bottom left) shows X, Y and Z, and **Zoom extents** fits the model. Colours come from the live theme: tension blue (#378ADD) and compression red (#E24B4A). Hovering shows the node or member number.
635. **Not done (step 1).** Wire and solid display (solid needs the extruded sections of step 5). Free 3D placement (still on the work plane).
636. **3D drawing (CAD rebuild, step 2).** Typed input works on the Line (L) and Node (N) tools: `x,y,z` is an absolute point and `@dx,dy,dz` is relative to the last point. The command line also takes M (select), E (erase) and CO (copy to a level). The pure helpers (`parse_point`, `ortho_point`, `midpoints`) are in `core/space_draw.py`, so core never imports the GUI. Object snap (on by default) finds nodes and member midpoints within 12 px before the grid. Ortho (F8) keeps a line on the horizontal or vertical axis of the work plane, from the pending node.
637. **Selection and feedback (CAD rebuild, step 2).** A drag on empty space in Select mode draws a box: left to right is a window (only what is fully inside), right to left is a crossing (anything it touches). The line being drawn shows a rubber band with its length and angle in the work plane. A properties line states the one selected node or member, or counts the selection. A right click without a drag opens the menu; a right drag still pans.
638. **Not done (step 2).** Mirror (MI) and array (AR) are reported as later steps. The movable work plane (UCS) and the work plane taken from the model are not built, so the plane stays the one in the Plane box. The properties line is a read-out, not editable fields.
639. **Grids and storeys (CAD rebuild, step 3).** A model keeps `grid name x|y at` lines (numbered grids are x lines, lettered grids are y lines) and `storey name z` levels, in the text input and as optional `grids` and `storeys` keys in the 3D JSON file. Files without them open as before. Grid crossings are snap points on the working level (plane XY only) and are named lettered first, as A-1. GRID and STOREY on the command line add them through the same undo step as every drawing edit. Model grid lines are drawn dashed with a bubble at one end.
640. **Storey filter and plan and elevation (CAD rebuild, step 3).** The Storey box in the view bar draws only the nodes on the chosen storey, and the members between them. Plan and elevation are the Top and Front views that already exist. Not done: hiding by group (3D members have no groups yet) and hiding by selection, and the model browser as a tree (the properties line lists storeys and grids instead).
641. **Modelling speed, part 1 (CAD rebuild, step 4).** `AR dx,dy,dz count` makes `count` copies of the selected nodes and the members between them, copy k shifted by k·dx (a linear array). It refuses a copy that would sit on a node already there. `MG` joins nodes at the same place: the first keeps its id and takes the restraints (any) and loads (summed); members that then repeat or join a node to itself are dropped, with their member loads. Both are one undo step each.
642. **Not built yet (CAD rebuild, step 4).** Polar array, replicate, dividing members at intersections, the tower, space truss, portal-frame building and 3D roof truss generators (the tower exists from Phase 9 item 6), and DXF import and export. Mirror (MI) is still a later step.
643. **Display (CAD rebuild, step 5).** The Labels box draws node numbers (N1) and member numbers (M1) on demand. Colour by has three choices: force (tension blue, compression red, as before), utilisation (green up to 0.8, amber up to 1.0, red above; grey for a bar with no ratio) and section (one colour per section name). A bar has no utilisation until the model has an allowable stress and the bar has Iy and Iz, as the design check needs them.
644. **Not built (CAD rebuild, step 5).** Sections drawn as extruded shapes oriented by roll (members are still lines), and colouring by material or group (3D members have no group or material name yet). The model browser is still the properties line.
645. **Results in 3D (CAD rebuild, step 6).** The Diagram box draws N, Vy, Vz, T, My and Mz per member (the bending diagrams in the plane of the action) and, as its last choice, reaction arrows at each restrained node, each labelled with its force. The Deflection slider scales the dashed deflected shape (0 to 200 % of the automatic scale), and Animate swings it through zero and back. A selected member's properties line gives N, the largest My and Mz, and its utilisation when checked. Each edit already solves the model, so the results are live.
646. **Not built (CAD rebuild, step 6).** Buckling mode shapes and comparing two solves. The N+M interaction check (6.3.3) is not built and is not shown anywhere in the 3D window.
647. **Trust in 3D (CAD rebuild, step 7).** `core/space_checks.py` finds nodes that join no member (and carry no load), members that repeat another between the same nodes, and members of zero length. The window rings those nodes in red, dashes those members in red, and names the first issue in the properties line. The Measure tool gives the distance between two points (nodes or snapped plane points), the steps along each axis and the angle in the work plane.
648. **Not built (CAD rebuild, step 7).** Autosave (needs a decision on where the backup file goes) and PNG export (needs Pillow, which is not a dependency yet; asking before adding one). Undo, which already covers every edit, is unchanged.
649. **Report and take-off in 3D (CAD rebuild, step 8).** Export report… writes the model's nodes, members, and, once solved, the member forces, reactions and a take-off per section (member count, total length, weight gamma·A·L) as an Excel workbook (the project's own writer, no new dependency) or a PDF (matplotlib text pages). The take-off weight uses the unit weight gamma written on each member. Save view… keeps the camera (direction, centre, zoom, projection) under a name, and the box beside it recalls it. Saved views live in the window for the session; they are not written to the file.
650. **Not built (CAD rebuild, step 8).** Section cut (a plane through the model that hides what is on one side). The PDF is text tables, not drawings, so it does not include the 3D picture.
651. **3D workspace layout (professional view).** The 3D tab now has a chip row (Model, Utilisation, Deflection, N, My, Mz, Reactions) that sets the colour, diagram and deflection together, a left panel with the storeys (click to filter), grids, sections, checks (model issues, bars failing or near the limit) and view controls, the 3D view with a plan of the chosen storey beneath it, a member card on the right (the selected member's N, largest My and Mz, utilisation and case; the model summary when nothing is selected), and a colour key along the bottom above the command line. The input text, tables and results stay on the right. Not built: the N + M (6.3.3) check shown in the reference design, groups, the "try a bigger section" suggestion, and the editing toolbars are still rows above the workspace, not a tool rail.
652. **3D window rebuilt to the reference layout (GUI only).** One toolbar row (Top, Front, Iso, Extents; the result modes Model, Utilisation, Deflection, N, My, Mz; the load case; Live solve and Solve). A 34 px tool rail with tooltips: Select, Line, Node, Move, Copy, Delete, Support and Measure are live; Mirror, Array, Divide and Load are shown but not built, and say so. A browser with storeys (click to filter), grids (add with +), groups (marked not built: members carry no group key yet), sections, saved views (add, rename, delete), checks (click "n fail" or "n near" to select those members), display controls and the work plane. The 3D view sits over a plan of the chosen storey; a click on the plan selects a node or member. The member card shows section, modulus, area, roll and releases, a force diagram with its peak, the axial check and the case; a red "Fails · auto-size" bar when the bar fails (it auto-sizes the whole model, not the one member). With nothing selected it shows the model summary and the design settings. The status bar holds Snap, Grid, Ortho, Osnap, the UCS, the utilisation key and the live cursor position; the command line shows LINE … when a line is started. No engine code changed. Not built: the N + M (6.3.3) check, editable card fields, a group isolate, plan drawing, and the top bar (it belongs to the main window, shared with 2D, and is unchanged).

## Clean-machine test record

Run on 2026-12-11 on the build machine (Windows 11 Home, 64-bit).

- **Windows Sandbox was not available.** It is not part of Windows 11 Home, and no second machine without Python was available. The closest clean setup was used instead:
  1. Extract `dist\Trussiology-windows.zip` to a new folder outside the project.
  2. Start `Trussiology.exe` from a shell whose PATH is only `C:\Windows\System32;C:\Windows`, with `PYTHONHOME`, `PYTHONPATH` and `VIRTUAL_ENV` cleared, so no Python install can be found.
  3. Run it as `Trussiology.exe --self-test result.txt`. This drives the real window.
- Result, all **PASS**:
  - open the bundled `examples/example1.json`
  - run the analysis: the drawer shows u2 = 8.28 × 10⁻⁴ cm
  - draw a small truss (3 nodes, 3 members, pin + roller, one load) and run the analysis
  - save the project, then reopen it: same truss
- The app folder had exactly the same files before and after the run. The log went to `%APPDATA%\Trussiology\logs`.
- Still to do: a run on a machine that has never had Python, plus a manual click-through.
