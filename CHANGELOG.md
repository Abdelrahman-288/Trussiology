# Changelog

## 1.1.0

- A short "Welcome, Wageed" on the canvas at start-up; ⋯ More → Change name sets another name.
- Elements are drawn as structural members (edge, body and centre line).
- New app icon: the green truss mark, on the window, taskbar, title bar, exe, setup and shortcut.
- The Setup step is now called Units; the start card and the Import buttons are gone.
- Element properties (E, A, I, α, ΔT) are listed one per line, so every field is visible.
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
