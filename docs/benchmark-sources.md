## Published results the frame element is checked against

Each row is a test in `tests/core/test_benchmarks.py`. The solver's numbers must match the
closed-form result (to 1 part in 10⁶ for beams, 10⁴ for portals, where the formula ignores
axial shortening and the model uses a very large A).

| Test | Structure | Published result | Source |
|---|---|---|---|
| `test_fixed_fixed_beam_uniform_load` | Fixed-fixed beam, uniform w | M_end = −wL²/12, M_mid = wL²/24, δ_mid = wL⁴/(384EI), R = wL/2 | AISC Steel Construction Manual, table 3-23, case 15; Roark's Formulas for Stress and Strain, table 8.1 |
| `test_propped_cantilever_uniform_load` | Fixed + simple support, uniform w (also as a fixed end with a moment release) | R_prop = 3wL/8, M_fixed = −wL²/8, M_max = 9wL²/128 at 5L/8 | AISC table 3-23, case 12 |
| `test_fixed_fixed_beam_trapezoidal_load` | Fixed-fixed beam, load w1 → w2 | M_A = −(w1L²/12 + (w2 − w1)L²/30), M_B = −(w1L²/12 + (w2 − w1)L²/20), R_A = w1L/2 + 3(w2 − w1)L/20 | Roark table 8.1 (uniform + triangular load); AISC table 3-23 |
| `test_simple_beam_shear_and_moment_diagrams` | Simply supported beam, uniform w; inclined beam with vertical load | V = w(L/2 − x), M = wx(L − x)/2; M_max = w·cos φ·L²/8 | AISC table 3-23, case 1 |
| `test_cantilever_tip_load` | Cantilever, tip load P | δ = PL³/(3EI), θ = PL²/(2EI), M = −PL | AISC table 3-23, case 22 |
| `test_portal_frame_fixed_bases_sway` | Fixed-base portal, horizontal load H at the beam, I_b/I_c = 0.5, 1, 3 | M_base = Hh(3k + 1)/(2(6k + 1)), M_knee = Hh·3k/(2(6k + 1)), k = (I_b/I_c)(h/L) | Kleinlogel, *Rigid Frame Formulas*: rectangular frame, fixed bases |
| `test_portal_frame_pinned_bases_gravity` | Pinned-base portal, uniform w on the beam | M_knee = −wL²/(4(2k + 3)), H = M_knee/h, M_mid = wL²/8 − \|M_knee\| | Kleinlogel, *Rigid Frame Formulas*: rectangular frame, pinned bases |
| `test_pratt_with_continuous_chords_secondary_moments` | Pratt truss, chords continuous (frames), webs pinned, against the pin-jointed truss | axial forces within 3 %; secondary bending stress below 25 % of the axial stress; I → 0 gives the pin-jointed answer | Secondary stresses in trusses: Timoshenko & Young, *Theory of Structures*; the comparison with the pin-jointed truss is the check itself |
| `test_frame_pinned_at_both_ends_is_a_truss_bar` | Every bar of a Pratt truss as a frame pinned at both ends | identical to the truss | consistency of the moment releases (static condensation) |

NAFEMS frame benchmarks were not used: their documents are not freely available here.

The portal formulas were also checked by hand at their limits before use: a very stiff beam
(k → ∞) gives M = Hh/4 at both ends of each fixed-base column and M_knee → 0 for the
pinned-base frame under gravity (a simply supported beam); a very flexible beam (k → 0)
gives cantilever columns (M_base = Hh/2) and a fixed-fixed beam (M_knee = wL²/12).

## Published results the stability analysis is checked against

Each row is a test in `tests/core/test_benchmarks.py`. Buckling and P-Δ tolerances are
relative: 10⁻³ for buckling loads, 10⁻⁶ for the cantilever under P-Δ.

| Test | Structure | Published result | Source |
|---|---|---|---|
| `test_euler_column_buckling_for_each_effective_length` | Column of 10 frame elements, the four end conditions | P_cr = π²EI/(KL)² with K = 1 (pinned-pinned), 0.699 (fixed-pinned), 0.5 (fixed-fixed), 2 (fixed-free). K = 0.699 is π/4.4934, the exact root of tan x = x; the rounded 0.7 is 0.4 % off | Timoshenko & Gere, *Theory of Elastic Stability* (Euler column, end conditions) |
| `test_euler_second_mode_of_a_pinned_column_is_four_times_the_first` | Pinned-pinned column, 12 elements | second mode sin(2πy/L): P_2 = 4 P_1 | Timoshenko & Gere, *Theory of Elastic Stability* |
| `test_portal_frame_sway_buckling_with_a_rigid_beam` | Fixed-base portal, rigid beam (I_b = 10⁴ I_c), gravity on the column tops | each column sways with zero shear and zero slope at both ends (ψ = A sin kx, kL = π): P_cr = π²EI/h² per column | Kleinlogel, *Rigid Frame Formulas*; the sway case of the alignment chart (K = 1) |
| `test_braced_panel_with_tension_only_diagonal_against_the_hand_result` | Square panel, X-bracing, the compression diagonal slack | method of joints with BD slack: N_AC = √2·H, N_CD = N_BC = −H, N_AB = N_AD = 0, R_Ax = R_Ay = −H, R_By = H | hand calculation (joints A, B, C, D) |
| `test_cantilever_pdelta_against_the_closed_form` | Cantilever, sideways tip load H and compression P at the tip | δ = (HL³/3EI)·3(tan u − u)/u³, u = L√(P/EI); ten frame elements agree to 1e-9 | Timoshenko & Gere, *Theory of Elastic Stability* (beam-column with an end load) |

## Load codes (Phase 4): checked against the code text, no worked example yet

These are not structural results, so the tests compare the generated factors with the code's own
equations and tables, not with a worked example. Status:

| Test | What is compared | Source |
|---|---|---|
| `test_en_uls_set_b_matches_eqs_6_10a_and_6_10b` | 6.10a with ψ0 on the leading case, 6.10b with ξ = 0.85 on permanent load and no ψ on the leading case | EN 1990 §6.4.3.2, eqs 6.10a/6.10b; Table A1.2(B) for γG = 1.35, γQ = 1.5 |
| `test_en_sls_characteristic_frequent_quasi_permanent` | 6.14, 6.15, 6.16 | EN 1990 §6.5.3, eqs 6.14–6.16 |
| `test_asce_lrfd_all_seven_combinations` | the seven LRFD combinations with every role | ASCE 7-16 §2.3.2 |
| `test_asd_and_missing_cases_are_left_out` | ASD combinations with a missing case left out | ASCE 7-16 §2.4.1 |
| `test_mu1_table_values`, `test_snow_total_equals_mu1_sk_span` | μ1 = 0.8 up to 30°, linear to 0 at 60°; total = μ1·sk·span | EN 1991-1-3 §5.2, table 5.2 (30–60° part as remembered, to be checked against the CEN text); hand check in the test |
| `test_snow_reactions_balance_the_solved_truss` | solved reactions equal the snow total | equilibrium |

Open: the ψ values in `core/national_annex.py` and the 30–60° snow formula have not been checked
against the CEN text (the web sources found disagreed). The ASCE 7-22 text was not checked.

## Material and section data (Phase 5)

The catalogue section files (`src/trussiology/data/sections/`) are empty in this release: no
family was entered, because its numbers could not be confirmed from the published table in the
session that built them. A family is entered only with its source and edition in the file
header, and then verified as below.

| Value | Where in the code | Source | Status |
|---|---|---|---|
| S355 yield by thickness: 355 (≤ 16 mm), 345 (16–40), 335 (40–63), 325 (63–80) MPa | `GRADE_BANDS` in `core/materials.py` | SteelConstruction.info, steel material properties (EN 10025-2 minimum yield by nominal thickness) | Confirmed from the secondary source; the EN 10025-2 table itself was not read |
| S460 yield by thickness: 460, 440, 430, 410 MPa | `GRADE_BANDS` | ArcelorMittal Orange Book, resistance-table introduction (16 / 40 / 63 / 80 mm bands) | Confirmed from the secondary source only; fu not found |
| S355 fu 470 MPa (3–100 mm) | not stored (the app does not use fu) | SteelConstruction.info | Not entered |
| A992: fy 50 ksi = 345 MPa, fu 65 ksi | `MATERIALS["Steel A992"]` | AISC design value cards and SteelWise articles | fy confirmed from secondary AISC sources; E = 29 000 ksi = 200 GPa from AISC 360 §A3.1 was not in the search results and must be checked |
| A500 Gr C: round HSS fy 46 ksi = 317 MPa; rectangular HSS fy 50 ksi = 345 MPa; fu 62 ksi | `MATERIALS["Steel A500 C round"]`, `["Steel A500 C rect"]` | AISC SteelWise article (2015) and design value cards | fy confirmed from secondary AISC sources; older AISC articles give other values and are superseded |
| Buckling curves for catalogue families (IPE, HEA, HEB: b; UPN: c; CHS, SHS, RHS, AISC HSS: a; angles, AISC W and L: b) | `CURVE_OF_FAMILY` in `core/catalogue.py` | EN 1993-1-1 table 6.2 | Chosen by the table's rows; UPN is not a row of table 6.2, so curve c is an assumption |

Not yet in the app: EN 1999 aluminium grades and EN 338 timber grades beyond the existing
6061-T6 and C24 entries. The existing C24 tension value (ft,0,k = 14.5 MPa) differs from the
14 MPa in EN 338 table 1, as far as the author recalls; it has not been changed and must be
checked against EN 338 before use.
