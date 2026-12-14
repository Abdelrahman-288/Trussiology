# Changelog

## 1.5.1

- Problem sheet tutor: Solve and explain is now the only button. It reads the truss from the
  figure itself (joint dots, bars, arrows, pin and roller symbols), free and offline, draws it
  on the canvas and solves it. The numbers printed in the picture go in one line, Values from
  the figure, filled from the problem text where it gives them (README decision 702).
- Removed: Draft with AI and New drawing. The app no longer asks for an API key.

## 1.5.0

- Problem sheet tutor (⋯ More → Problem sheet tutor…): open a PDF exercise sheet, step through
  its problems with Previous and Next, see each figure, the text and the printed answer; draw
  the truss (each problem keeps its own), then Solve and explain writes a guide with the parts
  asked, the rules, every step and a check against the sheet's answer (README decisions 700–702).
- New sheet questions: is K invertible (det K), and loads from given displacements (F = K·U).
- Draft with AI (opt-in, your own Anthropic API key): drafts a plane truss from the figure for
  you to check. New dependency: pypdf.
- Supports drawn as steel bearings on concrete pads (pin, roller, fixed, inclined), matching
  the steel elements, on the canvas, in 3D, in the PDF report
  and in DXF exports (layer SUPPORTS, skipped on import). README decision 703.
- Animations, all started with Play: Bounce, Load ramp and Moving load with force-flow marks
  (out in tension, in in compression) and supports that move with their node; buckling modes
  and mechanisms swing the same way; Bounce and Load ramp in 3D too (decision 704).
- Teaching animations: the stiffness matrix assembly plays element by element, a selected
  joint draws its force polygon head to tail, and snapping or placing a support gives a short
  pulse (decision 705).

## 1.4.0

- 3D drawing with the mouse (Phase 9, item 1): a work plane (XY, XZ or YZ at an offset) with a
  snapping grid; click to add nodes, click two to add a member, select (Ctrl-click to add),
  drag selected nodes, delete, undo and redo, and copy the selection to another level. The
  text input updates as you draw. Clicks map to the plane through the view's projection
  (`core/space_draw.py`, checked against matplotlib's own drawing). The 2D app is unchanged.
- 3D tables (Phase 9, item 2): Nodes (with supports and loads as columns) and Members tabs, cell
  editing with undo, selection shared with the drawing; comments in the text input survive drawing.
- 3D loads (Phase 9, item 3): member loads (uniform and point, local or global axes) on frame
  members, self-weight from a unit weight per member, load cases and factored combinations.
  Verified against closed forms and the 2D solver (README decisions 613–619). New text lines
  `mload`, `nload`, `selfweight`, `combo`, and the optional `gamma` key; optional keys in files.
- 3D results (Phase 9, item 4): member forces at both ends (N, Vy, Vz, T, My, Mz) in a table and
  in the text report; a moment diagram (Mz or My) drawn off each frame member; checked against
  closed forms (README decisions 620–622). PDF and Excel reports for 3D are not done.
- 3D design (Phase 9, item 5): the axial check of truss bars with the 2D rules (allowable stress
  or EN 1993-1-1), and auto-size of truss bars to the lightest passing section. A planar 3D truss
  gives the same sections as 2D. Frames are not checked (as in 2D). README decisions 623–626.
- 3D stability (Phase 9, item 6): P-Δ (second-order) analysis with the `pdelta` line or the P-Δ
  switch; global buckling load factors; tension-only and compression-only truss bars (`only=`); a
  square tower template and a 3D example (examples/space_tower.json). Each is checked against a
  closed form or the 2D solver (README decisions 627–632). Mode shapes and 3D reports are not done.
- 3D window rebuilt to the reference layout: one toolbar row, tool rail, browser, plan, member card and status bar
  (GUI only; README decision 652).
- 3D window layout: result chips, storey list, checks, member card and a plan beside the 3D view
  (README decision 651).
- 3D CAD workspace, step 8 (part): 3D report to Excel and PDF with a take-off per section, and saved views
  (README decisions 649–650).
- 3D CAD workspace, step 7 (part): model checks (unjoined, repeated and zero-length members marked) and a
  Measure tool (README decisions 647–648).
- 3D CAD workspace, step 6 (part): N, Vy, Vz, T, My and Mz diagrams, reaction arrows, a deflection scale
  slider with animation, and member results in the properties (README decisions 645–646).
- 3D CAD workspace, step 5 (part): node and member labels on demand; colour by force, utilisation or section
  (README decisions 643–644).
- 3D CAD workspace, step 4 (part): AR linear array and MG merge of coincident nodes (README decisions 641–642).
- 3D CAD workspace, step 3: grids and storeys in the model (text and JSON; old files open), GRID and
  STOREY commands, grid lines with bubbles, grid crossings as snap points, and a storey filter
  (README decisions 639–640).
- 3D CAD workspace, step 2: a command line (L, N, M, E, CO, typed x,y,z or @dx,dy,dz), object snap to
  nodes and midpoints, ortho (F8), window and crossing boxes, a rubber band with length and angle,
  a properties line and a right-click menu (README decisions 636–638).
- 3D CAD workspace, step 1: the 3D view is its own viewport on a Tk canvas (no matplotlib): orbit,
  pan, zoom about the cursor, ViewCube, axes marker, zoom extents, perspective, hover tooltip, and
  tension blue / compression red from the theme (README decisions 634–635).
- The 3D editor is a tab of the main window (the 3D tab); Support is a drawing mode that sets a
  node's pin, fixed or free support on a click (README decision 633).
- Not yet in 3D: loads in a table of their own, axial member loads, temperature, settlement,
  springs, results of member loads and self-weight, load cases, results
  diagrams and reports, design checks, buckling and P-Δ (see the user guide and README
  decision 600 onward).

## 1.3.0

- Sections and groups (Phase 5): the section picker in the Elements step offers a family, then
  a size. Catalogue families are bundled CSV files with their source and edition in the header;
  none is entered yet (no published table could be confirmed), so the picker is unchanged for now
  (decision 201).
- Design groups: name a group, assign elements in the Elements step, and auto-size gives each
  group one section, the lightest that passes for all its members. The text report lists the
  groups. Two optional keys (`groups`, `group`) in `.truss` files.
- Material grades by thickness: S355 and S460 yield strengths by band (`material_in(..., thickness_mm)`),
  and A992 and A500 Gr C added. Timber and EN 1999 aluminium unchanged.
- 3D (Phase 6): a space truss (3 DOF per node) and 3D frame elements (6 DOF, torsion and
  bending, rolled member axes, end releases). File > New 3D model opens a window with a text
  input, the results, and a 3D view (turn, zoom, pan). A 3D project has the optional key
  `"dim": 3`; 2D files are unchanged. Benchmarks: a tripod, a cantilever with torsion, a
  four-leg tower (symmetry). Not yet in 3D: loads on members, self-weight, springs, load
  cases, design checks, buckling and P-Δ (see README decision 305).
- Scale (Phase 7): a sparse linear solver for large models (`core/sparse.py`, numpy only):
  reverse Cuthill–McKee ordering and a blocked banded Cholesky. A 100,000 DOF truss solves in
  about 40 s and a 100,000 DOF rigid frame grid in about 80 s (the dense solver took 139 s for
  6,000 DOF and 478 s for 9,000 DOF at 3000 nodes). It is used by the Python API above 3000 DOF; the app keeps the dense solver.
- Node lookup by id is cached and checked on every use (it was a linear search, which made
  large solves quadratic).
- IFC4 export and import of members and sections, as plain-text STEP (`persistence/ifc.py`,
  no library): a structural analysis model with member axes, E, A, I and frame flags in SI.
- Python API (`trussiology.api`, documented in docs/api.md): build, solve, read and save a
  model without the window; the parametric study example runs as a test.
- Verification manual: `docs/verification-manual.pdf`, written from the benchmark tests by
  `scripts/make_verification_manual.py`: for each problem, its source, expected and computed
  values and the difference. Benchmarks now record these values with `bench.check`.
- Update check (⋯ More → Check for updates, off by default): the app's only network call. It
  reads `version.txt` from the latest release, offers the download page if a newer version
  exists, and never downloads or installs. `build.ps1` writes `version.txt`.
- Code signing hook: `scripts/sign.ps1` signs the two exes only when a certificate thumbprint
  is set (`docs/code-signing.md`). No certificate is included.
- Support: `docs/support.md` (how to report a problem, the log file, the version) and
  ⋯ More → Open log folder.
- Stability (Phase 2): global buckling analysis with load factors and mode shapes for truss
  bars and frames (⋯ More → Buckling modes…; the mode is drawn and swung on the canvas).
- Second-order (P-Δ) analysis, a Design checks option; iterated to convergence, with the
  amplification in the steps; "does not converge" when the load is at or above critical.
- Tension-only and compression-only members (cables, X-bracing), set per element in the
  Elements step; they are switched on and off until the set settles, and slack members are
  named in the steps. Two new optional keys (`only`, `second_order`) in `.truss` files.
- Verified against Euler columns (K = 1, 0.699, 0.5, 2 and the second mode), a portal sway
  buckling load, a braced panel with a tension-only diagonal (hand result), and the closed
  form of a cantilever under P-Δ (docs/verification.md).
- Dynamics (Phase 3, `core/dynamics.py`, `core/spectrum.py`): consistent (default) and
  lumped mass matrices for truss bars and frame elements, from self-weight (γ/g) and an
  optional nodal mass (`mass` key, written only when used).
- Modal analysis: natural frequencies (Hz) and periods, mass-normalised mode shapes, and the
  participation factors and effective mass ratios in x and y. No new dependency: the
  eigenproblem is solved with numpy's Cholesky and eigh.
- EN 1998-1 response spectrum: type 1 and type 2 elastic and design spectra, ground types A–E,
  importance classes I–IV, behaviour factor q, 5 % damping; SRSS and CQC modal combination;
  seismic displacements, reactions, base shear, bar forces and frame end forces and N, V, M
  diagrams per direction.
- Verified against the simply supported beam (closed-form frequencies and participation),
  a two-storey shear frame (Chopra), base shear = m_eff·Sa, and the EN 1998-1 spectrum
  clauses (docs/verification.md).
- Not yet: mode shapes on the canvas (drawing and animation), the modal and seismic results
  in the Results tabs, and combination with gravity loads in the GUI (see README decisions).
- Load combinations from the codes: EN 1990 STR set B (eqs 6.10a/b) at ULS and characteristic,
  frequent and quasi-permanent at SLS, and ASCE 7-16 LRFD and ASD. **Fill from code** in the
  Loads step writes them into the Combination field, so the envelope takes them.
- Load categories per case (optional `load_kinds`), and a national annex table of partial and ψ
  factors (optional `annex`, saved only when changed from the defaults).
- Snow on a duo- or mono-pitch roof (EN 1991-1-3, uniform arrangement), as node loads on the
  top chord (core only, no panel yet).
- Not done in this release: wind, the EN 1993-1-1 net-section, angle, N + M and LTB checks,
  AISC 360-22, gusset connections. None has a published worked example to verify it against yet
  (README decision 134).

- Frame elements (beam-columns): axial force plus bending, 3 DOFs per node (u, v, θ), mixed
  with truss bars in one model; each frame end rigid or pinned.
- Fixed supports, with moment reactions.
- Uniform and trapezoidal loads along frame elements (per load case, factored in
  combinations), with exact fixed-end forces; frame self-weight is a load along the element.
- N, V and M diagrams on the Results canvas (Diagram list), in plot exports and in the PDF
  report; end forces and the largest moment in the text report and CSV.
- Teaching views for frames: local 6 × 6 [k'] and [k] = Tᵀk'T, step-by-step K with
  6 × 6 blocks, quiz questions on the end moments, hand check with shear at rigid joints.
- New example: steel portal frame.
- Verified against AISC/Roark beam formulas, Kleinlogel portal frames and a Pratt truss with
  continuous chords (docs/verification.md).

## 1.2.0

- Every feature is now linked to tests that check its results (docs/verification.md), with
  independent hand methods, a published EN 1993-1-1 example and a cross-check against anaStruct.
- Fixed: with several combinations, deflection, slenderness and buckling now take the worst
  combination; deflection ignores support settlement; influence lines carry the load at an
  inclined roller; DXF import skips block definitions; auto-size re-checks its final choice;
  pre-camber ignores temperature and settlement; EN 1993 with a non-steel material warns.
- Exports are named with the date ("Pratt footbridge – report – 2026-12-12.pdf"), and file
  dialogs open in the last folder used.
- Pre-camber and Repeat no longer ask questions: Repeat adds one bay per press, Ctrl+Z undoes.
- A new, empty truss shows where to start; the Supports panel fits a 1366 × 768 screen.
- One-page Getting started guide (docs/getting-started.pdf).
- Elements look like shaded round steel tubes with welded joints.
- Start-up screen: the logo draws itself, then the name fades in.
- The load animation applies the load once and holds, instead of swinging.
- Spring supports (kx, ky), drawn as springs.
- EN 1993-1-1 member check: tension, compression with buckling curves a/b/c.
- Connection forces per joint; pre-camber for dead load.
- Moving loads and influence lines along the deck.
- Report options (choose PDF sections, company logo); Excel workbook export.
- Animated deformed shape; step-by-step assembly of K; quiz mode for element forces.
- Examples menu with four new projects.
- Internal: the main window code is split into app, files and actions.
- kN·m, kN·mm and kip·ft units; material library (S235, S275, S355, aluminium 6061-T6, timber C24).
- Auto-size members: the lightest library section that passes, for every element.
- Envelope of several combinations (separate them with ;), with the governing combination.
- Effective-length factor K, slenderness KL/r and a deflection check (span / limit).
- Member list with total length and weight; method-of-joints hand check in the reports.
- Mirror and repeat picked nodes; DXF import and export.
- Benchmarks against closed-form textbook results.
- Utilisation check: allowable stress, worst of stress and buckling ratio, green/amber/red.
- Section library: round bars, tubes, boxes and angles set A and I.
- Self-weight from a unit weight γ.
- Load cases, combinations (1.2D + 1.6L) and loads spread along elements.
- New from template: Pratt, Howe, Warren and Fink trusses.
- Key results at the top of the summary; project number and "Prepared by" in the PDF.
- Keyboard shortcuts list; Shift snaps elements to 30° and 45° steps; green "iology" wordmark.
- A short "Welcome, Wageed" on the canvas at start-up; ⋯ More → Change name sets another name.
- Elements are drawn as structural members (edge, body and centre line).
- New app icon: the green truss mark, on the window, taskbar, title bar, exe, setup and shortcut.
- The Setup step is now called Units; the start card is gone; Import from Excel/CSV was removed.
- Element properties (E, A, I, α, ΔT) are listed one per line, so every field is visible.

## 1.1.0

- One-file `Trussiology-setup.exe` installer window for laptops without Python.
- Dark mode by default (the choice is remembered); "New project ● unsaved" instead of "Untitled".
- Autosave every minute with restore after a crash; Open recent; `.truss` project files.
- Buckling check (Euler) for compression elements; elements coloured by force size.
- Inclined roller supports, support settlement and temperature loads.
- Dimension lines and axis rulers on the canvas.
- Box-select, move several nodes at once, copy/paste and delete a selection.
- Per-user installer (Install.cmd) with Start-menu shortcut, `.truss` file type and uninstaller.
- Much faster with large trusses (300 nodes: analysis 69 s → 1.5 s, redraw 31 s → 0.3 s).
- Fixed: crash when every DOF is restrained; long Results values were cut off.
- The project is now under git.

## 1.0.x (unreleased changes before 1.1)

- Supports drawn as bracket, plate, wheels and hatched ground, in the app, plots and PDF.
- Delete supports from the list (one or all), the Delete tool, a right-click menu and the model tree.
- PDF report export: title band, summary, drawing, input and results tables, and every stiffness matrix, with page numbers.
- Stiffness matrix tab redrawn as four colour-coded matrix cards.
- Load arrows start at the node and carry a value label.
- Simpler window: Model / Results / Stiffness matrix / Report tabs, a model tree on the left, and a step-by-step panel on the right (Setup → Nodes → Elements → Supports → Loads → Run analysis) with editable rows and + Add buttons.
- Loads are entered as a size and a direction (Down, Up, Left, Right or a custom angle).
- Removed the inspector, the step rail and the load dialog.
- Fixed a freeze: clicking an item in the model tree rebuilt the window in an endless loop.
- Drag from node i to node j to add an element.
- All supports are drawn on the ground under the node; symbols are larger.
- Light theme by default, big icon buttons, no menu bar (⋯ More instead), a start card for an empty truss, and a shorter status bar.

## 1.0.0

- First release.
- Direct stiffness method for 2D trusses (10 lecture steps), shown step by step.
- Table entry and canvas drawing, both editing the same truss, with undo and redo.
- Support picker, mechanism detection with motion display, input validation with "Go to" links.
- Results drawer, text report, CSV export and plot export.
- Units: N·cm, N·m and lb·in. Dark and light themes.
- Project files in JSON, written atomically.
- Standalone Windows build (PyInstaller onedir).
