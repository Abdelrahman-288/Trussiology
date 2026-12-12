# Verification

Run on 12 December 2026 by `scripts/verify_features.py`: 149 tests, 149 passed. 84 of 85 features proven by passing tests.

Each feature lists the tests that check its *results* (not only that it opens). The map is `tests/feature_map.py`; a test fails if a feature points at a test that does not exist.

| # | Area | Feature | Tests | Result |
|---|---|---|---|---|
| 1 | Analysis | Direct stiffness solver | `test_example1`, `test_example2`, `test_two_bar_symmetric_truss`, `test_matches_an_independent_solver` | pass |
| 2 | Analysis | Step-by-step method (matrices and steps) | `test_result_keeps_the_method_matrices`, `test_text_report_has_every_section_and_the_method_steps` | pass |
| 3 | Analysis | Mechanism detection with motion | `test_mechanism_single_pin`, `test_mechanism_is_an_error`, `test_mechanism_state` | pass |
| 4 | Analysis | Input validation with Go to links | `test_no_support`, `test_member_i_equals_j`, `test_duplicate_node_id`, `test_load_in_restrained_direction` | pass |
| 5 | Analysis | Determinacy degree | `test_determinacy_degree` | pass |
| 6 | Supports and loads | Inclined rollers | `test_inclined_roller_equals_a_rotated_truss`, `test_inclined_at_0_and_90_match_the_plain_rollers` | pass |
| 7 | Supports and loads | Support settlement | `test_settlement` | pass |
| 8 | Supports and loads | Temperature loads | `test_heated_bar_between_pins`, `test_restrained_bar_heated` | pass |
| 9 | Supports and loads | Spring supports | `test_spring_in_series_with_bar`, `test_spring_only_node_round_trips`, `test_spring_support_independent` | pass |
| 10 | Supports and loads | Self-weight | `test_self_weight_is_carried_by_the_supports` | pass |
| 11 | Supports and loads | Load cases | `test_cases_switch_and_combine` | pass |
| 12 | Supports and loads | Combinations | `test_parse_combo`, `test_bad_combination_is_an_input_error` | pass |
| 13 | Load codes | EN 1990 combinations (STR set B at ULS; SLS: characteristic, frequent, quasi-permanent) | `test_en_uls_set_b_matches_eqs_6_10a_and_6_10b`, `test_en_sls_characteristic_frequent_quasi_permanent`, `test_en_category_comes_from_load_kinds` | pass |
| 14 | Load codes | ASCE 7 combinations (LRFD and ASD) | `test_asce_lrfd_all_seven_combinations`, `test_asd_and_missing_cases_are_left_out`, `test_generated_text_is_read_by_the_existing_parser_and_envelope` | pass |
| 15 | Load codes | National annex table (editable factors, saved only when changed) | `test_annex_override_changes_the_factors`, `test_annex_rejects_unknown_keys`, `test_load_kinds_and_annex_are_optional_keys` | pass |
| 16 | Load codes | Fill from code (Loads step) | `test_fill_from_code_writes_the_combination` | pass |
| 17 | Load codes | Snow load on a duo- or mono-pitch roof (EN 1991-1-3, uniform) | `test_mu1_table_values`, `test_snow_total_equals_mu1_sk_span`, `test_snow_reactions_balance_the_solved_truss`, `test_steep_roof_has_no_snow` | pass |
| 18 | Supports and loads | Envelope of combinations | `test_envelope_takes_the_worst_of_each_combination`, `test_envelope_takes_the_worst_deflection_slenderness_and_buckling` | pass |
| 19 | Supports and loads | Loads along elements | `test_template_spread_load_and_cases` | pass |
| 20 | Checks | Euler buckling | `test_euler_buckling_load`, `test_buckling` | pass |
| 21 | Checks | Allowable-stress utilisation | `test_utilisation_is_stress_over_allowable_or_buckling` | pass |
| 22 | Checks | EN 1993-1-1 member check | `test_ec3_buckling_reduction`, `test_ec3_compression_ratio_uses_chi`, `test_ec3_against_a_worked_example`, `test_check_to_en1993_from_the_units_step`, `test_en1993_with_timber_warns`, `test_unknown_design_code_is_dropped` | pass |
| 23 | Checks | K factor and slenderness | `test_slenderness_and_deflection_checks`, `test_k_and_design_fields_round_trip` | pass |
| 24 | Checks | Deflection check | `test_slenderness_and_deflection_checks`, `test_deflection_ignores_settlement_and_zero_span` | pass |
| 25 | Design tools | Auto-size members | `test_auto_size_picks_the_lightest_passing_section`, `test_material_autosize_envelope_and_summary`, `test_auto_size_failures_match_the_returned_sections` | pass |
| 26 | Design tools | Section library | `test_sections_match_hand_values_and_units` | pass |
| 27 | Design tools | Material library | `test_materials_in_units` | pass |
| 28 | Design tools | Six unit systems | `test_six_unit_systems`, `test_new_unit_systems_convert_consistently`, `test_unit_conversion_matches` | pass |
| 29 | Bridges | Moving loads | `test_moving_load_two_axles`, `test_moving_load_against_direct_placement` | pass |
| 30 | Bridges | Influence lines | `test_influence_line_of_bottom_chord_matches_sections`, `test_influence_line_against_direct_solves`, `test_influence_at_an_inclined_roller_uses_the_part_along_the_surface` | pass |
| 31 | Bridges | Pre-camber | `test_camber_is_minus_dead_load_sag`, `test_pre_camber_lifts_nodes`, `test_camber_ignores_heat_and_settlement` | pass |
| 32 | Bridges | Connection forces | `test_connection_forces_list_every_element_at_a_joint` | pass |
| 33 | Frames | Frame elements (axial + bending, 6 × 6) | `test_fixed_fixed_beam_uniform_load`, `test_cantilever_tip_load`, `test_portal_frame_fixed_bases_sway`, `test_dof_layout_adds_rotation_only_at_rigid_frame_ends`, `test_mixed_model_matrices_end_forces_and_equilibrium` | pass |
| 34 | Frames | Pinned frame ends (moment releases) | `test_propped_cantilever_uniform_load`, `test_frame_pinned_at_both_ends_is_a_truss_bar` | pass |
| 35 | Frames | Fixed supports and moment reactions | `test_portal_frame_fixed_bases_sway`, `test_frame_mechanism_names_the_rotation` | pass |
| 36 | Frames | Uniform and trapezoidal loads along elements | `test_fixed_fixed_beam_trapezoidal_load`, `test_portal_frame_pinned_bases_gravity`, `test_combination_factors_member_loads_and_frame_self_weight`, `test_member_load_on_a_truss_bar_is_an_input_error`, `test_unit_conversion_scales_member_loads` | pass |
| 37 | Frames | N, V and M diagrams (canvas, plot, PDF) | `test_simple_beam_shear_and_moment_diagrams`, `test_mixed_model_matrices_end_forces_and_equilibrium`, `test_frame_in_the_window` | pass |
| 38 | Frames | Secondary moments in a truss with continuous chords | `test_pratt_with_continuous_chords_secondary_moments` | pass |
| 39 | Frames | Hand check at a rigid joint | `test_hand_check_balances_a_rigid_joint_with_shear` | pass |
| 40 | Frames | Frame matrices, step-by-step K and quiz | `test_frame_in_the_window` | pass |
| 41 | Frames | Frame projects in .truss files | `test_frame_project_round_trips_and_old_files_still_open` | pass |
| 42 | Modelling | Canvas drawing | `test_draw_with_tools_and_undo`, `test_drag_element_and_tree_click_does_not_loop` | pass |
| 43 | Modelling | Step panels with editable rows | `test_build_with_step_lists` | pass |
| 44 | Modelling | Model tree | `test_drag_element_and_tree_click_does_not_loop` | pass |
| 45 | Modelling | Undo and redo | `test_draw_with_tools_and_undo` | pass |
| 46 | Modelling | Box-select and move | `test_box_select_move_copy_paste_delete` | pass |
| 47 | Modelling | Copy and paste | `test_box_select_move_copy_paste_delete` | pass |
| 48 | Modelling | Delete tool and right-click menu | `test_right_click_menu`, `test_delete_supports` | pass |
| 49 | Modelling | 30°/45° angle snap | `test_grid_and_angle_snap` | pass |
| 50 | Modelling | Grid snap | `test_grid_and_angle_snap` | pass |
| 51 | Modelling | Dimension lines and rulers | `test_dimension_lines_and_tube_drawing` | pass |
| 52 | Modelling | Templates | `test_templates_are_stable_and_determinate`, `test_pratt_and_howe_diagonals` | pass |
| 53 | Modelling | Mirror | `test_mirror_and_repeat`, `test_mirror_repeat_and_dxf` | pass |
| 54 | Modelling | Repeat | `test_mirror_and_repeat` | pass |
| 55 | Modelling | DXF import | `test_dxf_round_trip_and_polylines`, `test_dxf_ignores_block_definitions` | pass |
| 56 | Modelling | DXF export | `test_dxf_round_trip_and_polylines`, `test_mirror_repeat_and_dxf` | pass |
| 57 | Modelling | Examples menu | `test_feature_examples_open_and_solve`, `test_open_example_and_solve` | pass |
| 58 | Results | Deformed shape with auto scale | `test_auto_scale_labels_and_drawer` | pass |
| 59 | Results | Element force labels | `test_auto_scale_labels_and_drawer` | pass |
| 60 | Results | Colour by force | `test_inclined_settlement_temperature_and_force_colours` | pass |
| 61 | Results | Utilisation colours | `test_material_autosize_envelope_and_summary` | pass |
| 62 | Results | Results summary with key results | `test_material_autosize_envelope_and_summary` | pass |
| 63 | Results | Results tables (drawer) | `test_auto_scale_labels_and_drawer` | pass |
| 64 | Teaching | Load animation | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 65 | Teaching | Stiffness matrix cards | `test_stiffness_matrix_tab` | pass |
| 66 | Teaching | Step-by-step K | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 67 | Teaching | Quiz mode | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 68 | Output | PDF report | `test_pdf_report`, `test_section_picker_and_pdf_title_block`, `test_export_names_have_the_date_and_the_last_folder_is_remembered` | pass |
| 69 | Output | Report options and logo | `test_pdf_with_some_parts_and_a_logo`, `test_report_options_reach_the_pdf` | pass |
| 70 | Output | Text report | `test_text_report_has_every_section_and_the_method_steps` | pass |
| 71 | Output | CSV export | `test_csv_holds_the_same_numbers_as_the_result` | pass |
| 72 | Output | Excel export | `test_xlsx_has_one_sheet_per_table`, `test_springs_animation_quiz_moving_and_teaching` | pass |
| 73 | Output | Plot export | `test_plot_saves_png` | pass |
| 74 | Output | Member list with weight | `test_member_list_and_joint_check` | pass |
| 75 | Output | Hand check | `test_member_list_and_joint_check` | pass |
| 76 | App | .truss project files | `test_round_trip`, `test_bad_values`, `test_invalid_json`, `test_wrong_schema` | pass |
| 77 | App | Autosave and crash recovery | `test_autosave_recovery_and_recent` | pass |
| 78 | App | Open recent | `test_autosave_recovery_and_recent` | pass |
| 79 | App | Installer | — | checked by hand (below) |
| 80 | App | Dark and light themes | `test_dark_mode_switch` | pass |
| 81 | App | Keyboard shortcuts | `test_keyboard_shortcuts` | pass |
| 82 | App | Start-up screen | `test_start_up_screen_calls_back_once` | pass |
| 83 | App | Welcome name and Change name | `test_welcome`, `test_change_name` | pass |
| 84 | App | Member and support drawings | `test_dimension_lines_and_tube_drawing` | pass |
| 85 | App | Self-test mode | `test_self_test_mode` | pass |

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



## Independent program: anaStruct

The same trusses solved by anaStruct 1.7.1 (https://github.com/ritchie46/anaStruct), an independent open-source structural analysis program, with `scripts/cross_check.py`. Differences are relative to the largest value.

| Truss | Nodes / elements | Structure | Largest force | Force difference | Displacement difference | Reaction difference | Result |
|---|---|---|---|---|---|---|---|
| Example 3: Pratt footbridge, 1.35D + 1.5L | 12 / 21 | Statically determinate | 159.8 kN | 7.5e-15 | 1.2e-08 | 5.7e-15 | agree |
| Example 4: Fink roof with wind, 1.35D + 1.5W | 7 / 11 | Statically determinate | 10.19 kN | 4.0e-15 | 1.2e-08 | 3.7e-15 | agree |
| Example 5: Braced panel on a spring | 4 / 6 | Statically indeterminate (degree 2) | 49.81 kN | 1.0e-15 | 1.7e-16 | 4.0e-16 | agree |
| Howe truss, uneven vertical and sideways loads | 16 / 29 | Statically determinate | 1.759e+04 N | 1.2e-14 | 3.0e-09 | 4.7e-15 | agree |
| Warren truss, uneven vertical and sideways loads | 11 / 19 | Statically determinate | 1.026e+04 N | 8.8e-08 | 8.1e-08 | 3.2e-09 | agree |
| Three-bar indeterminate, inclined load | 4 / 3 | Statically indeterminate (degree 1) | 33.07 N | 3.5e-16 | 7.0e-16 | 3.2e-16 | agree |


## Manual checks

### Installer: install, use, uninstall (2026-12-12)

Run on the build machine (Windows 11 Home, 64-bit), with the real `Trussiology-setup.exe`
of version 1.2.0, driven by a script that presses Install in the setup window.
No second laptop was available, so this is the same PC.

| Step | Result |
|---|---|
| Setup window → Install | Installed in 8 s to `%LOCALAPPDATA%\Programs\Trussiology`, no administrator prompt; it replaced the earlier 1.1.0 |
| Start-menu shortcut, `.truss` file type, Settings → Installed apps entry | all present; the Installed apps entry shows version 1.2.0 |
| Installed `Trussiology.exe --self-test` | 7 PASS, 0 FAIL |
| Double-click a `.truss` file | opens in the installed app |
| Uninstall, using the Installed apps command | folder, shortcut, file type and Installed apps entry all removed |
| Settings and logs in `%APPDATA%\Trussiology` | kept, as documented |
| Install again | works the same (8 s) |

Still worth doing by hand on a second laptop without Python: run the setup, accept
"Windows protected your PC → More info → Run anyway" (the file is not code-signed),
and open one example.

