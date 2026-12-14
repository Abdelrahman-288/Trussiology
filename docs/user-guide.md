# Trussiology user guide

## The window

From top to bottom:

- **Title bar:** the file name (a dot means unsaved changes), Open, Save, Undo, Redo, **⋯ More** (new truss, open recent, examples, Save as, export PDF, dark mode, dimensions and rulers, grid, snap, exit), **Export PDF** and **Run analysis**.
- **Tabs:** **Model** (build the truss), **Results**, **Stiffness matrix** (every method step) and **Report**.
- **Toolbar:** on the Model tab, big buttons for the drawing tools, the five steps with their counts, and Fit view. On the Results tab, the deformed-shape, label and **Colour by force** toggles and the deformation scale.
- **Body:** the model tree on the left, the canvas in the middle, and the step panel on the right. Problems with the model are listed under the canvas, each with a **Go to** link.
- **Status bar:** the state (Ready, Edited, Solved, Mechanism, Input error), the counts and the units.

A new truss opens on an empty canvas. Type the nodes in the Nodes step, or pick the Node tool and click on the canvas.

The list and the canvas edit the same truss. A change in one shows in the other at once. Click any item in the model tree to open it in the right panel.

## Build a truss step by step

The right panel walks you through five steps. Each has a short explanation, a list you can edit, an **+ Add** button and **Back** / **Next** buttons.

1. **Units:** type the truss name, pick the units, and set E and A for new elements.
2. **Nodes:** click **+ Add node**, then type x and y. Press Enter or leave the field to apply it. The ✕ at the end of a row deletes the node.
3. **Elements:** click **+ Add element**, then pick the start and end node. Length and angle are shown under each row. Tick **Element properties: E, A, I and temperature** to edit E, A, the second moment of area I (leave it blank for a solid round bar), and α and ΔT for a temperature change.
4. **Supports:** click **+ Add support** to pin the next free node. Pick the node and choose **Pin**, **Roller y**, **Roller x** or **Inclined** (then type the surface angle, in degrees from +x). Pins and rollers can also be given a **settlement**: a small prescribed movement in a blocked direction.
5. **Loads:** click **+ Add load** (10 downwards to start), then type the force and pick a direction: Down, Up, Left, Right, or Custom for any angle measured anticlockwise from +x. The row shows the Fx and Fy it stores.
6. Click **Run analysis** (or Ctrl+R / F5). The app opens the Results tab.

Every list can be used with the keyboard. Use Tab to move between fields and Enter to apply a field.

## Draw a truss

| Tool | Key | What it does |
|---|---|---|
| Select | V | Click a node or element to select it. Drag a node to move it. A tooltip shows its coordinates. |
| Node | N | Click to place a node. It snaps to the grid. Hold **Alt** to place it freely. |
| Element | M | Drag from one node to another to join them, or click one node and then the other. Letting go on empty space adds a new node there, already joined. With clicks, click empty space to add a node and keep chaining. Hold **Shift** to snap the direction to 0°, 30°, 45°, 60° or 90° (and their mirrors). **Esc** finishes the chain. |
| Support | S | Click a node to cycle Free → Roller (x) → Roller (y) → Normal (pin). |
| Load | L | Click a node to add a load of 10 downwards, then set its size and direction in the Loads list. |
| Delete | Del | Click a node, element or load arrow to remove it. Deleting a node also removes its elements. |

- With the Select tool, drag on empty canvas to draw a box around nodes, or Shift-click nodes to add or remove them. Drag any picked node to move them all. **Delete** removes them, **Ctrl+C** / **Ctrl+V** copy and paste them (with the elements between them), and **Ctrl+A** picks every node.
- Dimension lines show the node spacings, and rulers along the edges show the coordinates. Turn them off under ⋯ More → **Dimensions and rulers**.
- Double-click a node or element to open its row in the right panel.
- Scroll to zoom. Drag with the middle or right mouse button to pan. **Fit** shows the whole truss.
- **Ctrl+Z** undoes and **Ctrl+Y** redoes every change. A short message names the action, for example "Undid: delete element".
- **Esc** cancels the current action.

## Choose supports

Each support is drawn under its node: a grey bracket on a plate, standing on a hatched ground block.

| Support | Looks like | Blocks |
|---|---|---|
| Free | nothing | Nothing. The node moves in both directions. |
| Normal (pin) | bracket on a **blue** plate | Both directions: u = 0 and v = 0 |
| Roller (y) | bracket on an **orange** plate with three wheels | Vertical movement: v = 0 |
| Roller (x) | the same with a wall on each side of the wheels | Horizontal movement: u = 0 |
| Fixed | a dark square clamp on a blue plate | u, v and the rotation θ. It holds rotation only where a frame element is rigidly joined; at a node with only truss bars it acts as a pin. |

### Delete a support

- **Supports list:** click **🗑 Delete** on its row, or **Delete all** at the bottom.
- **Canvas:** pick the **Delete** tool and click the support symbol. Only the support goes; the node stays. (Clicking the node itself deletes the node.)
- **Right-click** a node or its support: choose another support type, **Delete support**, **Delete load** or **Delete node**. Right-click an element to delete it. Dragging with the right button still pans.
- **Model tree:** right-click a support and choose **Delete support**, or select it and press **Delete**. Right-click the Supports group to delete them all.

Every delete can be undone with **Ctrl+Z**.

A truss needs at least three restraints in total to stop rigid-body motion. For example, one pin (two restraints) plus one roller (one restraint) is enough.

## Frames: beams and columns that bend

A **truss bar** carries only an axial force. A **frame** element (a beam-column) also bends,
so it can carry loads along its length and hold a joint rigid. You can mix both in one model.

1. In the **Elements** step, set an element's type to **Frame**. Its ends are rigid: the
   element turns with the node. Tick **Pin at i** or **Pin at j** for a pinned end (a hinge);
   a pinned end carries no moment. Frames are drawn in a deeper blue-grey, and a pinned end
   shows a small open circle.
2. Frames need **I** (tick *Element properties* and type it, or pick a section). Left blank,
   I is taken from a solid round bar of area A, as for buckling.
3. In **Supports**, **Fixed** also stops the node turning (a column base cast in, a
   cantilever wall). A frame on pins only, with nothing to stop it turning, is reported as a
   mechanism that names the rotation θ.
4. In **Loads**, **Load along elements…** puts a real load on frame elements: **w** at node i
   and **w at j** at node j (leave it blank for a uniform load; different values give a
   trapezoid or a triangle). The direction is Down, Up, Left, Right (per unit length of the
   element, whatever its slope) or **Across** the element, to the right of i → j. These
   loads belong to the load case shown and are listed under the button, each with **✕** to
   delete it. On truss bars the same dialog still shares the load out to the two nodes.

After **Run analysis**, the Results toolbar's **Diagram** list draws **M**, **V** or **N**
along every frame (None hides it), with the largest value labelled. The bending moment is
drawn on the tension side; M is positive when it sags (tension on the right of i → j, the
bottom of a beam drawn left to right), and V = dM/dx. Fixed supports report a moment
reaction **M** with Rx and Ry. The PDF report and **Save plot** show the same diagrams, the
text report and CSV list N, V and M at both ends and the largest |M| with its position.

Things to know:

- The member checks (utilisation, EN 1993-1-1, auto-size) do not cover bending yet, so frame
  elements get **no** utilisation and auto-size leaves their sections alone. A warning says
  so. Check frames by hand from N, V and M.
- With self-weight on, a frame carries its own weight as a load along it (a truss bar still
  puts half on each node).
- The deformed shape joins the moved nodes with straight lines; a frame's curve between
  its nodes is not drawn.

## Templates

⋯ More → **New from template…** builds a whole truss: pick Pratt, Howe, Warren or Fink, type the span, height and number of panels, and click **Create**. It comes with a pin on the left and a roller on the right; add the loads next.

## Design checks

In the **Units** step:

- **σ allow**: the allowable stress. After Run analysis, every element shows its utilisation, the worst of |σ|/σ_allow and the buckling ratio |P|/P_cr. Green is up to 80 %, amber up to 100 %, and red means it fails. Leave it blank to switch the check off.
- **γ**: the unit weight of the material, for self-weight (steel is about 0.0785 N/cm³, 78 500 N/m³ or 0.284 lb/in³). Each element puts half its weight on each end node. Leave it blank for no self-weight.
- **Project no.**: printed in the PDF title block with "Prepared by" (your name from ⋯ More → Change name).

With **Element properties** ticked in the Elements step, the **Section** pair sets A and I from a steel section: first pick the family (round bars, tubes, boxes and angles, plus any catalogue family that is installed), then the size. Custom means the A and I match no listed size.

**Material** (Units step) fills in E for every element, the allowable stress and γ for steel S235, S275, S355, S460, A992, A500 Gr C (round or rectangular), aluminium 6061-T6 or timber C24. Steel S355 and S460 have yield strengths that depend on thickness; the Units step uses the thinnest band (up to 16 mm), so for thicker plates set the allowable stress yourself. **Deflection span /** (for example 250) checks the largest vertical deflection against span/250. Each element's **K** (Elements step, with properties ticked) sets its buckling length KL; slenderness KL/r must stay under 200 in compression and 300 in tension.

After Run analysis, **Auto-size members** (Results summary, when an allowable stress is set) gives every element the lightest library section that passes, re-runs the analysis and tells you about any element that cannot pass. Undo puts the old sections back.

The summary and the reports also list every member with its section, length and weight, and the PDF has a hand check (the method of joints at the most loaded node).

## Sections, groups and materials

Each element can belong to a **design group** (Elements step, **Group**; **New group…** names a new one, for example *Top chord*). A group gets one section when you **Auto-size members**: the lightest in the list that passes for every element of the group, each with its own forces. Elements outside a group are sized one by one. The text report lists each group with its section, length and weight; a group whose elements have different sections shows *mixed*.

Catalogue sections (IPE, HEA, UPN, hollow sections, angles, AISC shapes) come from bundled tables. A family appears in the **Section** list only when its table is installed. The folder `src/trussiology/data/sections` says how a table is written. In this release no catalogue table is installed, so only the calculated sections are listed.

## Mirror, repeat and DXF

Pick nodes with the Select tool (drag a box), then ⋯ More:

- **Mirror picked nodes** reflects them, with their elements and loads, about the right-most picked node. Draw half a symmetric truss and mirror it.
- **Repeat picked nodes (one bay)** copies them one bay to the right and moves the pick to the copy, so pressing it five times turns one panel into six. Ctrl+Z takes a bay off.
- **Import DXF drawing…** turns the lines of an AutoCAD drawing into elements (1 drawing unit = 1 length unit). **Export DXF drawing…** saves the truss as lines with node numbers.

## More engineering

- **Spring supports.** In Supports, a pin or roller shows a **Spring** field for each direction it leaves free; the **Spring** button puts a node on springs in both directions. Type the stiffness in force per length.
- **EN 1993-1-1 check.** In Units, set **Check to = EN 1993-1-1**. The allowable field becomes **fy**; compression uses the buckling reduction χ (curve a for tubes and boxes, b for angles, c otherwise).
- **Connection forces.** The reports list, for every joint, the force each element brings in and the reaction.
- **Pre-camber.** ⋯ More → **Pre-camber for dead load** raises every node by its sag under case D (with self-weight), so the truss is level when loaded. It asks nothing: a message says how much it moved, and Ctrl+Z puts it back. Temperature and support settlement are left out, because they are not dead-load sag.
- **Moving load.** ⋯ More → **Moving load and influence lines…**: pick the deck (bottom or top chord) and a vehicle such as `100@0, 150@4.3, 150@8.6` (load@distance behind the first axle). You get each element's largest tension and compression with the vehicle's position, and the influence line of any element.

## Teaching

- **Animate** (Results toolbar) applies the load gradually over about 2.5 s and then holds the loaded shape; the button becomes **↻ Replay**.
- **Build step by step** (Stiffness matrix tab, card 2) shows [K] after each element is added, with that element's cells ringed. Use **Next element ›**.
- **Quiz** (⋯ More → **Quiz: element forces…**): type each element's force, then **Check**. Within 2 % counts as right; **Show answers** reveals them. Frame elements also ask the bending moment at each end (M_i, M_j, + sagging).
- **Frame matrices.** For a frame element, card 1 shows its local 6 × 6 [k'] (with 12EI/L³, 6EI/L², 4EI/L and 2EI/L; a pinned end's rotation condensed out) and then the global [k] = [T]ᵀ[k'][T]. Step-by-step K adds 6 × 6 (or 5 × 5 with one pinned end) blocks.

## 3D models

The 3D tab (or File > New 3D model) opens the 3D editor in the main window. It has its own file (saved as JSON with a
`"dim": 3` key), so the 2D project is not touched. The input is text, one line per node or
member:

    node 1 0 0 300 load=0,0,-1000,0,0,0
    node 2 200 0 0 fix=pin
    member 1 1 2 2e7 1.5
    member 2 1 3 2e7 1.5 frame G=7.7e6 J=3 Iy=2 Iz=4 roll=30 relI=r--

- `fix=` is free, pin (ux, uy, uz), fixed, or six of x and - for ux uy uz rx ry rz.
- `load=` is Fx,Fy,Fz,Mx,My,Mz. A moment needs a frame end at that node.
- A member is a truss bar unless `frame` is given. `relI=` and `relJ=` release the rotations
  at each end (rx, ry, rz in the member's own axes: r = released).
- `roll=` turns the member about its axis, in degrees.

Click Solve: errors name the line or the problem, and the results list the reactions, each
member's N and σ (tension positive), and the largest movement. The view turns with a left
drag, zooms with the wheel, and pans with a right drag. Red members are in tension, blue in
compression, and the dashed lines are the deflected shape.

### Draw in 3D

The row under the toolbar picks the mode. Drawing rewrites the text input, so the two stay
the same, and Ctrl+Z / Ctrl+Y undo and redo each edit. The first drawing edit drops comments
typed in the text input (the text is regenerated).

- **Plane**: the work plane is XY, XZ or YZ. `at` is its offset along the normal (z for XY,
  y for XZ, x for YZ), and `grid` is the spacing that clicks snap to.
- **Node**: a click adds a node on the plane at the nearest grid point. A click on an
  existing node adds nothing.
- **Member**: click a node (or an empty grid point, which makes a node), then the other end.
  The member takes the section and material of the last member; the chain continues from the
  new end. Esc stops the chain.
- **Select**: click a node or member (Ctrl-click adds or removes it). Drag a selected node
  to move every selected node by the same grid steps. Delete removes the selection and the
  members attached to deleted nodes.
- **Copy selected to level**: copies the selected nodes by the distance in `copy by`, along
  the plane's normal (for a storey, use XY and the storey height). Members whose two ends are
  both copied are copied too.

In Node, Member and Select modes a left drag does not turn the view; right-drag pans and the
wheel zooms in every mode.

### Tables

The Nodes and Members tabs (next to Input text) list every node and member. Double-click a
cell to change it; each change is one undo step. Supports (`fix`) and loads (Fx…Mz) are columns
of the Nodes table. Selected rows are selected in the drawing, and Delete removes them.

### Loads in 3D

Text lines, one per load (a load with no `case=` is case L):

    nload node=2 load=10,0,-40,0,0,0 case=L
    mload member=2 uniform q=0,0,-1.5 case=D
    mload member=2 point P=0,0,-20 at=150 axes=local case=L
    selfweight dir=0,0,-1 case=D
    combo ULS D=1.35 L=1.5

- `mload` is for frame members (`frame`): q is force per length, P a force at `at` from node i.
  `axes=global` (the default) means the direction is global; `axes=local` means the member's own.
  Axial member loads are an error.
- `selfweight` puts γ·A per length on every member with `gamma=` (the unit weight) in the
  direction `dir`; a truss bar takes half its weight at each end.
- `combo` is a factored sum of cases. **Solve for** in the window picks a combination, or all
  cases together.

Not in 3D yet: loads in a table of their own, temperature, settlement, springs, design checks,
buckling, P-Δ, and PDF, Excel or DXF output. Member load results (diagrams) are not drawn yet.

### Design and results in 3D

- **Member forces** (the tab): N, Vy, Vz, T, My and Mz at both ends of each member. The
  **Diagram** box draws the bending moment of the frame members. Tension is positive.
- **Allowable** and **Auto-size bars**: set a stress in the same units as E (for example 23500 in
  N and cm), and the bars get the lightest section that passes. Frame members are not checked.
  Its **Utilisation** lines in the results give each bar's ratio (1 = at the limit).
  Add `design allowable=23500 code=en` to the text to use the EN 1993-1-1 rule.

### Stability in 3D

- **P-Δ**: tick the P-Δ box (or add a `pdelta` line). The frame and truss forces then act on
  the deflected shape until it settles. Above the buckling load the solve says the frame buckles.
- **Buckling**: when any member is in compression, the results list the lowest three buckling load
  factors (the loads times the factor buckle the frame).
- **Tension-only and compression-only bars**: add `only=tension` (for example a cable or an X
  brace) or `only=compression` to a truss bar line. The solver switches the bar off when it would
  carry the wrong force, and the results list the slack bars.
- **Tower…**: makes a square tower of pin-jointed bars from width, height and levels, pinned at
  the base. Add the loads after it.

## Examples

⋯ More → **Examples** opens ready projects: the two lecture examples, a Pratt footbridge (load cases, EN 1993 check, auto-sized), a Fink roof with wind (envelope), a braced panel on a spring (indeterminate), a heated chord with a settling support, and a steel portal frame (fixed bases, roof load along the beam, wind).

## Load cases and combinations

In the **Loads** step, **Load case** shows which case the loads belong to (D to start with). **+ New case** adds another, for example L for live load, and switches to it; switch back at any time. Type a **Combination** such as `1.2D + 1.6L` to analyse the factored sum; leave it blank to analyse the case shown. Several combinations separated by `;` (for example `1.4D; 1.2D + 1.6L; 0.9D + 1.0W`) give an **envelope**: each element's largest and smallest force over all of them, with the combination that caused it.

**Load along elements…** turns a load per length on chosen truss bars into node loads (each passes w·L/2 to each end); on frame elements it stays a real load along the element (see *Frames*).

### Combinations from a code

Pick a code next to **Fill from code** in the Loads step and press it. The Combination field then holds every combination of that code that fits the load cases in the truss, joined with `;`, so the results are the envelope.

- **EN 1990 STR (ULS, set B)**: 1.35 on permanent load (D) and 1.5 on variable load, with ψ0 for the cases that do not lead; both eqs 6.10a and 6.10b are made. A case's category is taken from its name: L is category B (offices), S snow, W wind, T temperature, Lr roof. If a case has another name, the message says it needs a category, which the file (not the panel yet) sets.
- **EN 1990 SLS**: characteristic, frequent and quasi-permanent combinations.
- **ASCE 7 LRFD** and **ASCE 7 ASD**: the cases D, L, Lr, S, R, W and E, with the combinations that need a case you do not have left out.

Combinations with only favourable permanent load (γG = 1.0) are not made; add them by hand if a lifting wind needs them. The factors are the code's recommended values, and a national annex may differ (see README decision 137). Check the result against your code before you use it.

## Buckling and colours

After **Run analysis**, the Results summary lists every element in compression with its Euler buckling load P_cr = π²EI/L² and how much of it is used. An element that would buckle is marked **BUCKLES** and drawn with a red dashed halo. With **Colour by force** on, stronger colours mean larger forces: blue for tension, red for compression.

## Stability: buckling, second order and tension-only members

- **Buckling modes** (⋯ More → **Buckling modes…**): the lowest load factors λ of the analysed loads. The structure buckles when the loads are multiplied by λ. **Show mode** draws the mode on the canvas and swings it; **■ Stop** ends it. The tables keep the analysed loads.
- **Second-order (P-Δ) analysis**: tick it in the **Design checks and report** box of the **Units** step. The axial forces then change the stiffness, and the analysis repeats until the displacements settle. The steps print the amplification (second-order over first-order displacement). If the load is at or above the critical load, the app says so instead of giving a number.
- **Tension-only and compression-only members**: in the **Elements** step, choose *Tension only* or *Compression only* for a member (a cable, an X-bracing diagonal). The app switches the slack ones off until the set settles; a slack member carries no force, and the steps name it. If the switching never settles, the app says which members keep changing.
- Buckling and P-Δ are for linear elastic members with small displacements. The buckling check uses the analysed loads (the governing combination for an envelope). The mode shapes show the nodes' translations, not the frame curves.

## Your work is kept safe

Every minute, unsaved work is copied to the app's own folder. If Trussiology closes before you save, it offers to restore that work the next time it starts. ⋯ More → **Open recent** lists the last projects you opened or saved. Projects are saved as `.truss` files; after you run **Install.cmd**, double-clicking one opens it in Trussiology.

## Check the answers: the verification manual

`docs/verification-manual.pdf` lists every benchmark with its source (a textbook formula or a published
result), the expected value, the value the solver computed and the difference. It is generated from the
tests, so it matches the code you have.

## Updates, the log and support

- **⋯ More → Check for updates** is off by default. When you turn it on, Trussiology looks once at start-up
  for a newer release. If there is one, it asks whether to open the download page. It never downloads or
  installs anything, and it is the only time the app uses the internet.
- **⋯ More → Open log folder** opens `%APPDATA%\Trussiology\logs`, where the log file is.
- To report a problem, follow [support.md](support.md): the issues link, the `.truss` project and the log.

## Read the element labels

After a solve, each element carries a chip such as **E1 · Tension · +60.09 N** or **E2 · Compression · −33.33 N**:

- **E1** is the element name.
- The state is written in words. Blue chips are tension. Red chips are compression.
- The force is P in your force unit. Positive is tension, negative is compression.

Small arrows near each end of an element show the same thing. Tension arrows point outward, away from the middle. Compression arrows point inward, toward the middle.

The amber dashed shape is the deformed truss, scaled so the largest movement is about 10% of the span. The chip at the top left shows the scale, for example "Deformed ×1000". Change it with **Scale** in the Results toolbar. Hide the element labels with **Element force labels** in the Results toolbar.

## Read the mechanism warning

If the truss can move without stretching any element, the analysis stops. Then:

- The state chip turns red and reads **Mechanism**.
- A red banner says "The truss can move without stretching any element" and names each free node and direction, for example "Node 3 u (horizontal)".
- The canvas draws a red dashed ghost of each node that can move, with a red arrow showing the direction.
- The model tree's Analysis box reads **Unstable: mechanism**.

The app shows the motion but does not change your truss. To fix it, add a support or an element that blocks the motion, then run again.

## Input errors

If something is wrong when you click **Run analysis**, the app lists the errors and moves focus to the first bad field. Invalid nodes and elements get a dashed red ring on the canvas, and the list under the canvas shows each issue with a **Go to** link.

## The stiffness matrix tab

After a solve, this tab shows the method as four cards:

1. **Element stiffness matrix [k]:** pick an element. The card shows k = EA/L times the direction matrix (built from l = cos θ and m = sin θ), and the resulting 4 × 4 numbers.
2. **Global stiffness matrix [K]:** all elements added together. Grey rows and columns belong to restrained DOFs. Switch to **[K_ff] reduced** to see only the free DOFs.
3. **Solve:** {U_f} = [K_ff]⁻¹ {F_f}, and the reactions.
4. **Displacement vector {U}:** every DOF, with a bar showing its size.

Blue cells are positive, orange cells negative, and a dot is zero. When the numbers are very large or very small, a common factor such as 10⁵ × is pulled out in front of the matrix.

## Dynamics: mass, modes and the seismic spectrum

The window does not show this yet. The calculations are in the core and are run from Python
(`trussiology.core.dynamics` and `trussiology.core.spectrum`); the results are the same numbers
the window would show.

- **Mass.** A structure's mass is its self-weight, γ·A·L/g per element, where γ is the unit
  weight in the Units step and g is 9.80665 m/s² in the project's length unit. A node can
  carry an extra mass (`Node.mass`, in x and y), in units of force·s²/length. Projects without
  a unit weight or a nodal mass have no mass and cannot be analysed dynamically.
- **Mass form.** The default is the consistent mass, which is exact for the element's own shape
  functions. The lumped form puts half of each element's mass at each end and has no rotary
  inertia.
- **Modes.** The natural frequencies (Hz) and periods (s), the mode shapes (largest
  translation scaled to 1), and the share of the total mass each mode moves in x and in y.
  Supports carry no mass, so the shares add up to less than 100 % when supports carry mass.
- **Spectrum.** EN 1998-1 elastic or design spectrum from a reference ground acceleration (as a
  fraction of g), ground type A–E, spectrum type 1 or 2, importance class I–IV and the
  behaviour factor q. The modal results are combined by CQC (default) or SRSS at 5 % damping.
  The result gives the displacements, the reactions, the base shear, bar forces, frame end
  forces and N, V, M diagrams in x and in y. The values are magnitudes.
- **Not included.** Gravity is not added to the seismic effects; combine them with your load
  cases. A ±30 % or SRSS combination of the two directions is left to you.

## Reports

⋯ More → **Report options…** chooses which PDF sections to include and adds your company logo to the title block. **Export Excel…** (Report tab, or ⋯ More) saves a workbook with one sheet per table.


Click **⤓ Export PDF** in the title bar, or **Export PDF report…** on the Report or Results tab, and pick where to save it. The PDF opens when it is ready. It has A4 pages with:

- a title band, a summary of the key results, and a drawing of the truss with the deformed shape and element forces
- the input: nodes, elements, supports and loads
- the results: displacements, element forces (tension in blue, compression in red) and reactions
- the method: each element's stiffness matrix, the global [K], the reduced [K_ff] and the solution

Every page has a footer with the project name, the date and the page number.

The Report tab also shows a plain-text version. You can copy the report or the CSV to the clipboard, save either one to a file, or save a plot (PNG, SVG or PDF).

## Large models, IFC and scripting

**Large models.** A model with more than 3000 degrees of freedom (for example 1500 nodes in a truss, or about 1000 in a rigid frame grid) is solved by the sparse solver when you use the Python API (below). It gives the displacements, reactions, element forces and stresses in about 40 s for 100,000 DOF truss and 80 s for a frame grid, on the development PC. It does not write the step-by-step text, the matrices or the code checks (utilisation, EN 1993-1-1, buckling), so the app keeps the dense solver for models you draw and teach with. Inclined rollers, envelopes of several combinations, P-Δ and tension-only members are not in the large solver; the API then uses the dense one (or says so).

**IFC.** The members of a truss can go to other BIM and structural programs as an IFC4 structural analysis model. Each member is written with its axis, its E, A, I and frame flags, in SI units. Import reads the members back, with their nodes and properties. Supports and loads are not exchanged. The files are plain text, written by Trussiology itself, so they are not checked by the buildingSMART validator here.

**Python.** `trussiology.api` builds, solves, reads and saves a model from a script, with the same engine as the app. The guide with a parametric study is [docs/api.md](api.md); it runs as a test.

```python
from trussiology import api

t = api.new_truss("Triangle", units="N·m")
a = api.add_node(t, 0, 0, "normal")
b = api.add_node(t, 8, 0, "roller_y")
apex = api.add_node(t, 4, 2, Fy=-10_000.0)
for i, j in ((a, apex), (apex, b), (a, b)):
    api.add_member(t, i, j, E=2.0e11, A=2.0e-3)
print(api.solve(t).u[apex])
```
