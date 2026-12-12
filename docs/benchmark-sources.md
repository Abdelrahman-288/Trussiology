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

