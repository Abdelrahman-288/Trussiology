# Verification

Run on 12 December 2026 by `scripts/verify_features.py`: 153 tests, 153 passed. 87 of 88 features proven by passing tests.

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
| 13 | Supports and loads | Envelope of combinations | `test_envelope_takes_the_worst_of_each_combination`, `test_envelope_takes_the_worst_deflection_slenderness_and_buckling` | pass |
| 14 | Supports and loads | Loads along elements | `test_template_spread_load_and_cases` | pass |
| 15 | Checks | Euler buckling | `test_euler_buckling_load`, `test_buckling` | pass |
| 16 | Checks | Allowable-stress utilisation | `test_utilisation_is_stress_over_allowable_or_buckling` | pass |
| 17 | Checks | EN 1993-1-1 member check | `test_ec3_buckling_reduction`, `test_ec3_compression_ratio_uses_chi`, `test_ec3_against_a_worked_example`, `test_check_to_en1993_from_the_units_step`, `test_en1993_with_timber_warns`, `test_unknown_design_code_is_dropped` | pass |
| 18 | Checks | K factor and slenderness | `test_slenderness_and_deflection_checks`, `test_k_and_design_fields_round_trip` | pass |
| 19 | Checks | Deflection check | `test_slenderness_and_deflection_checks`, `test_deflection_ignores_settlement_and_zero_span` | pass |
| 20 | Design tools | Auto-size members | `test_auto_size_picks_the_lightest_passing_section`, `test_material_autosize_envelope_and_summary`, `test_auto_size_failures_match_the_returned_sections` | pass |
| 21 | Design tools | Section library | `test_sections_match_hand_values_and_units` | pass |
| 22 | Design tools | Material library | `test_materials_in_units` | pass |
| 23 | Design tools | Six unit systems | `test_six_unit_systems`, `test_new_unit_systems_convert_consistently`, `test_unit_conversion_matches` | pass |
| 24 | Bridges | Moving loads | `test_moving_load_two_axles`, `test_moving_load_against_direct_placement` | pass |
| 25 | Bridges | Influence lines | `test_influence_line_of_bottom_chord_matches_sections`, `test_influence_line_against_direct_solves`, `test_influence_at_an_inclined_roller_uses_the_part_along_the_surface` | pass |
| 26 | Bridges | Pre-camber | `test_camber_is_minus_dead_load_sag`, `test_pre_camber_lifts_nodes`, `test_camber_ignores_heat_and_settlement` | pass |
| 27 | Bridges | Connection forces | `test_connection_forces_list_every_element_at_a_joint` | pass |
| 28 | Frames | Frame elements (axial + bending, 6 × 6) | `test_fixed_fixed_beam_uniform_load`, `test_cantilever_tip_load`, `test_portal_frame_fixed_bases_sway`, `test_dof_layout_adds_rotation_only_at_rigid_frame_ends`, `test_mixed_model_matrices_end_forces_and_equilibrium` | pass |
| 29 | Frames | Pinned frame ends (moment releases) | `test_propped_cantilever_uniform_load`, `test_frame_pinned_at_both_ends_is_a_truss_bar` | pass |
| 30 | Frames | Fixed supports and moment reactions | `test_portal_frame_fixed_bases_sway`, `test_frame_mechanism_names_the_rotation` | pass |
| 31 | Frames | Uniform and trapezoidal loads along elements | `test_fixed_fixed_beam_trapezoidal_load`, `test_portal_frame_pinned_bases_gravity`, `test_combination_factors_member_loads_and_frame_self_weight`, `test_member_load_on_a_truss_bar_is_an_input_error`, `test_unit_conversion_scales_member_loads` | pass |
| 32 | Frames | N, V and M diagrams (canvas, plot, PDF) | `test_simple_beam_shear_and_moment_diagrams`, `test_mixed_model_matrices_end_forces_and_equilibrium`, `test_frame_in_the_window` | pass |
| 33 | Frames | Secondary moments in a truss with continuous chords | `test_pratt_with_continuous_chords_secondary_moments` | pass |
| 34 | Frames | Hand check at a rigid joint | `test_hand_check_balances_a_rigid_joint_with_shear` | pass |
| 35 | Frames | Frame matrices, step-by-step K and quiz | `test_frame_in_the_window` | pass |
| 36 | Frames | Frame projects in .truss files | `test_frame_project_round_trips_and_old_files_still_open` | pass |
| 37 | Modelling | Canvas drawing | `test_draw_with_tools_and_undo`, `test_drag_element_and_tree_click_does_not_loop` | pass |
| 38 | Modelling | Step panels with editable rows | `test_build_with_step_lists` | pass |
| 39 | Modelling | Model tree | `test_drag_element_and_tree_click_does_not_loop` | pass |
| 40 | Modelling | Undo and redo | `test_draw_with_tools_and_undo` | pass |
| 41 | Modelling | Box-select and move | `test_box_select_move_copy_paste_delete` | pass |
| 42 | Modelling | Copy and paste | `test_box_select_move_copy_paste_delete` | pass |
| 43 | Modelling | Delete tool and right-click menu | `test_right_click_menu`, `test_delete_supports` | pass |
| 44 | Modelling | 30°/45° angle snap | `test_grid_and_angle_snap` | pass |
| 45 | Modelling | Grid snap | `test_grid_and_angle_snap` | pass |
| 46 | Modelling | Dimension lines and rulers | `test_dimension_lines_and_tube_drawing` | pass |
| 47 | Modelling | Templates | `test_templates_are_stable_and_determinate`, `test_pratt_and_howe_diagonals` | pass |
| 48 | Modelling | Mirror | `test_mirror_and_repeat`, `test_mirror_repeat_and_dxf` | pass |
| 49 | Modelling | Repeat | `test_mirror_and_repeat` | pass |
| 50 | Modelling | DXF import | `test_dxf_round_trip_and_polylines`, `test_dxf_ignores_block_definitions` | pass |
| 51 | Modelling | DXF export | `test_dxf_round_trip_and_polylines`, `test_mirror_repeat_and_dxf` | pass |
| 52 | Modelling | Examples menu | `test_feature_examples_open_and_solve`, `test_open_example_and_solve` | pass |
| 53 | Results | Deformed shape with auto scale | `test_auto_scale_labels_and_drawer` | pass |
| 54 | Results | Element force labels | `test_auto_scale_labels_and_drawer` | pass |
| 55 | Results | Colour by force | `test_inclined_settlement_temperature_and_force_colours` | pass |
| 56 | Results | Utilisation colours | `test_material_autosize_envelope_and_summary` | pass |
| 57 | Results | Results summary with key results | `test_material_autosize_envelope_and_summary` | pass |
| 58 | Results | Results tables (drawer) | `test_auto_scale_labels_and_drawer` | pass |
| 59 | Teaching | Load animation | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 60 | Teaching | Stiffness matrix cards | `test_stiffness_matrix_tab` | pass |
| 61 | Teaching | Step-by-step K | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 62 | Teaching | Quiz mode | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 63 | Output | PDF report | `test_pdf_report`, `test_section_picker_and_pdf_title_block`, `test_export_names_have_the_date_and_the_last_folder_is_remembered` | pass |
| 64 | Output | Report options and logo | `test_pdf_with_some_parts_and_a_logo`, `test_report_options_reach_the_pdf` | pass |
| 65 | Output | Text report | `test_text_report_has_every_section_and_the_method_steps` | pass |
| 66 | Output | CSV export | `test_csv_holds_the_same_numbers_as_the_result` | pass |
| 67 | Output | Excel export | `test_xlsx_has_one_sheet_per_table`, `test_springs_animation_quiz_moving_and_teaching` | pass |
| 68 | Output | Plot export | `test_plot_saves_png` | pass |
| 69 | Output | Member list with weight | `test_member_list_and_joint_check` | pass |
| 70 | Output | Hand check | `test_member_list_and_joint_check` | pass |
| 71 | Dynamics | Consistent and lumped mass matrices (truss and frame) | `test_consistent_mass_total_is_rho_A_L`, `test_lumped_mass_halves_at_each_end`, `test_pinned_frame_keeps_the_total_mass` | pass |
| 72 | Dynamics | Self-weight mass and nodal masses (x and y, unit conversion) | `test_nodal_mass_adds_in_x_and_y`, `test_nodal_mass_converts_with_the_units`, `test_mass_key_is_optional_in_project_files` | pass |
| 73 | Dynamics | Natural frequencies and periods (simply supported beam, shear frame) | `test_simply_supported_beam_frequencies_and_participation`, `test_lumped_beam_frequencies_converge`, `test_two_storey_shear_frame_frequencies` | pass |
| 74 | Dynamics | Mode shapes, mass normalisation and participating mass | `test_modes_are_mass_normalised_and_sorted`, `test_participation_ratios_do_not_exceed_one`, `test_simply_supported_beam_frequencies_and_participation` | pass |
| 75 | Dynamics | Dynamics input errors (mechanism, no mass) | `test_mechanism_is_an_error`, `test_no_mass_is_an_input_error` | pass |
| 76 | Dynamics | EN 1998-1 elastic and design spectra (types 1 and 2, ground A–E) | `test_en1998_elastic_spectrum_branches`, `test_en1998_design_spectrum_and_lower_bound`, `test_en1998_importance_and_type2_spectrum`, `test_bad_spectrum_input_is_rejected` | pass |
| 77 | Dynamics | Response spectrum: base shear = m_eff · Sa | `test_base_shear_is_effective_mass_times_spectral_acceleration` | pass |
| 78 | Dynamics | Modal combination (SRSS and CQC) | `test_cqc_equals_srss_for_well_separated_modes`, `test_cqc_adds_correlated_modes` | pass |
| 79 | App | .truss project files | `test_round_trip`, `test_bad_values`, `test_invalid_json`, `test_wrong_schema` | pass |
| 80 | App | Autosave and crash recovery | `test_autosave_recovery_and_recent` | pass |
| 81 | App | Open recent | `test_autosave_recovery_and_recent` | pass |
| 82 | App | Installer | — | checked by hand (below) |
| 83 | App | Dark and light themes | `test_dark_mode_switch` | pass |
| 84 | App | Keyboard shortcuts | `test_keyboard_shortcuts` | pass |
| 85 | App | Start-up screen | `test_start_up_screen_calls_back_once` | pass |
| 86 | App | Welcome name and Change name | `test_welcome`, `test_change_name` | pass |
| 87 | App | Member and support drawings | `test_dimension_lines_and_tube_drawing` | pass |
| 88 | App | Self-test mode | `test_self_test_mode` | pass |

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

