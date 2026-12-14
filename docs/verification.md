# Verification

Run on 14 December 2026 by `scripts/verify_features.py`: 356 tests, 356 passed. 175 of 176 features proven by passing tests.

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
| 76 | Dynamics | Consistent and lumped mass matrices (truss and frame) | `test_consistent_mass_total_is_rho_A_L`, `test_lumped_mass_halves_at_each_end`, `test_pinned_frame_keeps_the_total_mass` | pass |
| 77 | Dynamics | Self-weight mass and nodal masses (x and y, unit conversion) | `test_nodal_mass_adds_in_x_and_y`, `test_nodal_mass_converts_with_the_units`, `test_mass_key_is_optional_in_project_files` | pass |
| 78 | Dynamics | Natural frequencies and periods (simply supported beam, shear frame) | `test_simply_supported_beam_frequencies_and_participation`, `test_lumped_beam_frequencies_converge`, `test_two_storey_shear_frame_frequencies` | pass |
| 79 | Dynamics | Mode shapes, mass normalisation and participating mass | `test_modes_are_mass_normalised_and_sorted`, `test_participation_ratios_do_not_exceed_one`, `test_simply_supported_beam_frequencies_and_participation` | pass |
| 80 | Dynamics | Dynamics input errors (mechanism, no mass) | `test_mechanism_is_an_error`, `test_no_mass_is_an_input_error` | pass |
| 81 | Dynamics | EN 1998-1 elastic and design spectra (types 1 and 2, ground A–E) | `test_en1998_elastic_spectrum_branches`, `test_en1998_design_spectrum_and_lower_bound`, `test_en1998_importance_and_type2_spectrum`, `test_bad_spectrum_input_is_rejected` | pass |
| 82 | Dynamics | Response spectrum: base shear = m_eff · Sa | `test_base_shear_is_effective_mass_times_spectral_acceleration` | pass |
| 83 | Dynamics | Modal combination (SRSS and CQC) | `test_cqc_equals_srss_for_well_separated_modes`, `test_cqc_adds_correlated_modes` | pass |
| 84 | App | .truss project files | `test_round_trip`, `test_bad_values`, `test_invalid_json`, `test_wrong_schema` | pass |
| 85 | App | Autosave and crash recovery | `test_autosave_recovery_and_recent` | pass |
| 86 | App | Open recent | `test_autosave_recovery_and_recent` | pass |
| 87 | App | Installer | — | checked by hand (below) |
| 88 | App | Dark and light themes | `test_dark_mode_switch` | pass |
| 89 | App | Keyboard shortcuts | `test_keyboard_shortcuts` | pass |
| 90 | App | Start-up screen | `test_start_up_screen_calls_back_once` | pass |
| 91 | App | Welcome name and Change name | `test_welcome`, `test_change_name` | pass |
| 92 | App | Member and support drawings | `test_dimension_lines_and_tube_drawing` | pass |
| 93 | App | Self-test mode | `test_self_test_mode` | pass |
| 94 | App | Verification manual (written from the benchmark tests) | `test_every_benchmark_is_marked_for_the_manual` | pass |
| 95 | App | Update check (opt-in; the only network call) | `test_fetch_is_one_plain_get_with_a_generic_user_agent`, `test_offline_or_slow_fails_silently`, `test_newer_version_is_reported_only_when_it_is_newer`, `test_a_bad_version_file_is_ignored`, `test_only_the_update_check_touches_the_network`, `test_a_newer_release_asks_once_and_opens_the_page` | pass |
| 96 | App | Open log folder | `test_log_folder_is_created_and_opened` | pass |
| 97 | App | Support page | `test_support_page_gives_the_log_path_the_version_file_and_the_issues_link` | pass |
| 98 | App | Code signing hook (only when a certificate is set) | `test_signing_does_nothing_without_a_certificate`, `test_signing_stops_with_an_error_when_signtool_is_missing`, `test_signing_a_missing_file_is_an_error` | pass |
| 99 | Stability | Buckling modes (load factors and mode shapes) | `test_euler_column_buckling_for_each_effective_length`, `test_euler_second_mode_of_a_pinned_column_is_four_times_the_first`, `test_portal_frame_sway_buckling_with_a_rigid_beam`, `test_buckling_mode_shape_is_the_half_sine_of_a_pinned_column`, `test_no_buckling_without_compression` | pass |
| 100 | Stability | Buckling mode drawn and swung on the canvas | `test_buckling_window_shows_a_swinging_mode_and_the_member_selector` | pass |
| 101 | Stability | Second-order (P-Δ) with amplification | `test_cantilever_pdelta_against_the_closed_form`, `test_pdelta_reports_the_amplification`, `test_pdelta_above_the_critical_load_says_so` | pass |
| 102 | Stability | Tension-only and compression-only members | `test_braced_panel_with_tension_only_diagonal_against_the_hand_result`, `test_slack_members_are_listed_and_carry_nothing` | pass |
| 103 | Stability | Member switching that does not settle is reported | `test_braced_panel_that_cannot_settle_says_so` | pass |
| 104 | Stability | Mechanism still reported when slack members leave it unstable | `test_mechanism_still_reported_when_slack_members_leave_it_unstable` | pass |
| 105 | Stability | Only and second-order keys in .truss files | `test_only_and_second_order_round_trip_and_old_files_open`, `test_bad_only_value_is_a_file_error` | pass |
| 106 | Stability | Slender truss (span/depth 1000) is not a mechanism | `test_slender_truss_is_not_a_mechanism` | pass |
| 107 | Sections and materials | Catalogue section files (CSV per family, header with source) | `test_parse_reads_header_values_and_props`, `test_bad_files_are_refused_with_the_reason`, `test_bundled_files_parse_and_use_known_families` | pass |
| 108 | Sections and materials | Section picker by family; catalogue sections in lookups | `test_catalogue_sections_join_the_picker_and_the_lookups`, `test_empty_families_are_not_offered_and_calculated_ones_are_unchanged`, `test_family_then_size_and_group_field` | pass |
| 109 | Sections and materials | Buckling curve per catalogue family (EN 1993 table 6.2) | `test_catalogue_sections_join_the_picker_and_the_lookups` | pass |
| 110 | Sections and materials | Design groups: one section per group, lightest that passes | `test_a_group_gets_one_section_that_passes_every_member`, `test_members_outside_a_group_are_still_sized_one_by_one` | pass |
| 111 | Sections and materials | Group summary (section, length, weight) in the text report | `test_group_summary_and_report_block`, `test_unused_names_keep_their_place_in_the_summary` | pass |
| 112 | Sections and materials | Group keys in .truss files (optional, old files open) | `test_group_keys_round_trip_and_old_files_open`, `test_groups_must_be_a_list_of_names`, `test_member_group_must_be_text` | pass |
| 113 | Sections and materials | Material grades by thickness band (S355, S460, A992, A500 C) | `test_banded_grades_take_the_yield_of_the_thickness`, `test_new_grades_have_their_published_yield_strength` | pass |
| 114 | 3D | 3D space truss (3 DOF per node): solve and reactions | `test_space_tripod_closed_form`, `test_equilibrium_of_reactions_and_loads`, `test_mechanism_is_reported_not_solved` | pass |
| 115 | 3D | 3D frame elements with torsion and bending, rolled and released ends | `test_planar_portal_matches_the_2d_solver`, `test_roll_90_swaps_the_bending_inertia`, `test_hinge_mid_span_has_zero_moment`, `test_frame_member_needs_torsion_and_bending_constants` | pass |
| 116 | 3D | 3D cantilever with torsion (closed form) | `test_space_cantilever_with_torsion_and_bending` | pass |
| 117 | 3D | 3D four-leg tower (symmetry closed form) | `test_space_four_leg_tower_closed_form` | pass |
| 118 | 3D | 3D input text, line-numbered errors | `test_text_input_round_trip_and_line_errors`, `test_bad_input_names_the_problem` | pass |
| 119 | 3D | 3D window: solve, results, orbit, pan, zoom | `test_3d_window_solves_the_tripod`, `test_3d_window_shows_input_and_mechanism_errors` | pass |
| 120 | 3D | 3D work plane (XY, XZ, YZ at an offset) and the view-to-plane mapping | `test_plane_point_inverts_the_projection`, `test_plane_point_is_none_when_the_ray_is_parallel`, `test_mapping_matches_matplotlib_drawing`, `test_work_plane_snaps_and_names_its_axes` | pass |
| 121 | 3D | 3D mouse drawing: snapped nodes, members, select, drag, delete, undo | `test_click_snaps_a_node_to_the_work_plane_grid`, `test_clicks_on_the_plane_keep_the_plane_offset`, `test_member_by_two_clicks_then_undo_and_redo`, `test_drag_of_selected_nodes_moves_them_in_grid_steps`, `test_add_node_refuses_a_coincident_node_and_numbers_from_the_last`, `test_first_member_takes_the_example_values_later_ones_copy_the_last`, `test_delete_removes_attached_members_and_move_keeps_connections` | pass |
| 122 | 3D | 3D copy of selected nodes and bays to another level | `test_copy_to_level_copies_nodes_and_the_bays_between_them`, `test_select_then_copy_to_a_level_and_delete` | pass |
| 123 | 3D | 3D empty model solves (window with an empty editor) | `test_an_empty_3d_model_solves_to_nothing` | pass |
| 124 | 3D | 3D nodes and members tables: supports and loads as columns, cell editing | `test_set_field_edits_one_cell_and_rejects_bad_text`, `test_tables_show_the_model_and_a_cell_edit_is_one_undo_step` | pass |
| 125 | 3D | 3D input comments kept when drawing (full-line comments) | `test_full_line_comments_survive_a_drawing_edit` | pass |
| 126 | 3D | 3D member loads: uniform and point, local or global axes (closed forms) | `test_cantilever_under_uniform_load_matches_qL4_over_8EI`, `test_cantilever_tip_load_matches_PL3_over_3EI`, `test_cantilever_point_load_on_the_member_gives_the_same_tip_as_at_the_tip`, `test_midspan_load_on_a_pinned_pinned_beam_matches_PL3_over_48EI`, `test_point_load_on_a_pinned_span_gives_the_statical_reactions_exactly`, `test_global_and_local_axes_of_a_member_load_agree_on_a_horizontal_member` | pass |
| 127 | 3D | 3D self-weight: a frame as its uniform load, a hanging bar's lumped weight | `test_self_weight_of_a_frame_is_the_same_as_its_uniform_load`, `test_hanging_truss_bar_carries_half_its_weight_at_each_end` | pass |
| 128 | 3D | 3D planar frame with member loads matches the 2D solver | `test_planar_frame_with_member_load_matches_the_2d_solver` | pass |
| 129 | 3D | 3D load cases, combinations (factored sums) and equilibrium | `test_combination_is_the_factored_sum_of_its_cases`, `test_equilibrium_of_reactions_with_member_loads_and_self_weight` | pass |
| 130 | 3D | 3D load rules and input text: truss bars, axial loads, line-numbered errors | `test_member_loads_on_a_truss_bar_and_axial_loads_are_errors`, `test_load_text_round_trips_and_bad_lines_name_the_line`, `test_3d_file_keeps_loads_combinations_and_gamma` | pass |
| 131 | 3D | 3D internal forces along frame members: moment and shear (closed forms) | `test_internal_moment_of_a_cantilever_and_a_simple_span_under_uniform_load`, `test_internal_moment_of_a_point_load_is_Pab_over_L_and_dM_dx_is_the_shear` | pass |
| 132 | 3D | 3D member forces table and moment diagram in the view | `test_member_forces_tab_lists_both_ends_of_each_frame` | pass |
| 133 | 3D | 3D axial check and auto-size of truss bars agree with 2D (both codes) | `test_space_auto_size_matches_the_2d_auto_size_on_a_planar_truss`, `test_tension_bar_utilisation_is_N_over_A_times_allowable` | pass |
| 134 | 3D | 3D design rules: frames not checked, bars need Iy and Iz, file and text keys | `test_frame_members_are_not_checked_and_bars_need_second_moments`, `test_text_and_file_keep_the_design_settings_and_sections`, `test_auto_size_needs_an_allowable_stress_and_gives_bars_a_section`, `test_a_truss_bar_keeps_its_second_moments_in_the_text` | pass |
| 135 | 3D | 3D auto-size button: one undo step, sections named in the status | `test_auto_size_button_sets_the_bars_and_undoes_in_one_step` | pass |
| 136 | 3D | 3D buckling of a cantilever column in both planes and higher modes (Euler) | `test_euler_buckling_of_a_cantilever_column_in_3d` | pass |
| 137 | 3D | 3D P-Δ: cantilever sway under axial compression (beam-column closed form) | `test_pdelta_tip_deflection_matches_the_beam_column_closed_form` | pass |
| 138 | 3D | 3D tension-only and compression-only bars match the 2D solver, with slack bars | `test_tension_only_bars_match_the_2d_solver` | pass |
| 139 | 3D | 3D tower template: symmetric load shares equally on four legs | `test_symmetric_tower_shares_a_symmetric_load_equally` | pass |
| 140 | 3D | 3D only= and pdelta keys (text and file), validation, and the P-Δ buckling limit | `test_only_and_pdelta_survive_text_and_file`, `test_a_plain_file_keeps_the_defaults`, `test_only_is_for_a_truss_bar_and_takes_two_values`, `test_pdelta_with_no_load_is_the_linear_answer`, `test_no_buckling_factor_without_compression`, `test_pdelta_past_the_buckling_load_says_so`, `test_the_tower_needs_positive_sizes_and_a_level` | pass |
| 141 | 3D | 3D window: slack and buckling lines, P-Δ switch, tower button, example opens | `test_summary_reports_slack_bars_and_buckling_and_the_tower_button_works`, `test_the_3d_tower_example_opens_and_is_in_equilibrium` | pass |
| 142 | 3D | 3D editor is a tab of the main window; Support mode sets pin, fixed or free on a node | `test_the_3d_editor_is_a_tab_of_the_main_window_and_keeps_its_model`, `test_support_mode_sets_the_chosen_support_on_the_node_clicked` | pass |
| 143 | 3D | 3D workspace: result chips, storeys, checks, member card, plan beside the 3D view | `test_chips_member_card_and_plan_follow_the_model` | pass |
| 144 | 3D | 3D window: tool rail, command prompt, saved views and check clicks follow the model | `test_tool_rail_prompt_views_and_check_clicks_follow_the_model` | pass |
| 145 | 3D | 3D report to Excel and PDF, with the take-off (length and weight per section) | `test_takeoff_totals_length_and_weight_per_section`, `test_report_sheets_have_forces_and_reactions_only_once_solved`, `test_saved_view_comes_back_and_the_report_is_written` | pass |
| 146 | 3D | 3D model checks: unjoined nodes, repeated and zero-length members are marked | `test_trust_checks_find_unjoined_nodes_repeated_and_zero_length_members` | pass |
| 147 | 3D | 3D Measure tool: distance, steps along each axis and the angle in the work plane | `test_measure_gives_distance_steps_and_angle_and_issues_are_marked` | pass |
| 148 | 3D | 3D results: N, Vy, Vz, T, My and Mz diagrams per member; reaction arrows | `test_reactions_are_arrows_and_every_internal_action_draws` | pass |
| 149 | 3D | 3D deflected shape with a scale slider and animation; member results in the properties | `test_deflection_scale_and_animation_change_the_dashed_shape`, `test_the_selected_member_shows_its_results_and_utilisation` | pass |
| 150 | 3D | 3D labels on demand (N, M) and colour by force, utilisation or section | `test_labels_and_colour_by_utilisation_and_section` | pass |
| 151 | 3D | 3D AR command: linear array of the selected nodes and members, with checks | `test_merge_joins_coincident_nodes_and_drops_the_members_that_repeat`, `test_array_and_merge_commands_change_the_model` | pass |
| 152 | 3D | 3D MG command: joins coincident nodes, keeps restraints and loads, drops repeated members | `test_merge_joins_coincident_nodes_and_drops_the_members_that_repeat`, `test_array_and_merge_commands_change_the_model` | pass |
| 153 | 3D | 3D grids and storeys: text lines, JSON keys, and old files still open | `test_grid_and_storey_lines_round_trip_through_the_text`, `test_json_keeps_grids_and_storeys_and_an_old_file_still_opens`, `test_bad_grid_and_storey_lines_are_reported_with_the_line_number` | pass |
| 154 | 3D | 3D grid crossings are named and snap points; nodes on a storey can be shown alone | `test_grid_crossings_are_named_lettered_first_and_at_the_right_place`, `test_nodes_on_a_storey_are_the_ones_at_its_height`, `test_object_snap_takes_a_grid_crossing_and_the_storey_filter_hides_the_rest` | pass |
| 155 | 3D | 3D GRID and STOREY commands add grid lines and storeys, with names checked | `test_grid_and_storey_commands_add_to_the_model`, `test_adding_a_grid_or_storey_checks_the_name_and_the_axis` | pass |
| 156 | 3D | 3D command line: L, N, M, E and CO, and typed x,y,z or @dx,dy,dz points | `test_command_line_draws_a_member_from_typed_points`, `test_typed_points_are_absolute_or_relative_to_the_last_point` | pass |
| 157 | 3D | 3D object snap to nodes and member midpoints; ortho (F8) keeps lines on an axis | `test_object_snap_takes_a_member_midpoint_over_the_grid`, `test_ortho_keeps_a_drawn_line_on_an_axis`, `test_f8_and_the_window_menu_are_wired` | pass |
| 158 | 3D | 3D window and crossing boxes: a window takes what is inside, a crossing what it touches | `test_window_and_crossing_boxes_select_differently` | pass |
| 159 | 3D | 3D rubber band with live length and angle, properties line, right-click menu | `test_properties_line_and_rubber_band_show_length_and_angle`, `test_a_right_click_without_a_drag_opens_the_menu_and_a_right_drag_pans` | pass |
| 160 | 3D | 3D viewport: own orbit camera on a Tk canvas, named views, zoom extents, perspective | `test_the_basis_is_orthonormal_in_every_named_view`, `test_a_world_point_maps_to_pixels_and_back_on_the_plane`, `test_zoom_keeps_the_point_under_the_cursor`, `test_orbit_and_pan_change_the_view_but_not_the_basis_size`, `test_zoom_extents_contains_the_model` | pass |
| 161 | 3D | 3D hover tooltip shows the node number and coordinates | `test_hovering_a_node_shows_its_number_and_coordinates` | pass |
| 162 | 3D | 3D model files (dim key), 2D files unchanged | `test_3d_round_trip_and_dim_key`, `test_2d_open_refuses_a_3d_file_and_3d_open_refuses_a_2d_file`, `test_bad_3d_values_are_file_errors` | pass |
| 163 | Scale | Sparse linear solve for large models (band, RCM ordering) | `test_sparse_matches_dense_on_the_benchmark_examples`, `test_sparse_matches_dense_on_braced_grids`, `test_sparse_matches_dense_on_a_portal_with_member_loads_hinge_and_settlement`, `test_band_factor_matches_numpy_across_block_boundaries`, `test_rcm_is_a_permutation_and_keeps_grid_bandwidth_small`, `test_three_thousand_nodes_solve_with_small_residual` | pass |
| 164 | Scale | Mechanisms and unsupported models in the large solver | `test_a_mechanism_is_reported`, `test_unsupported_models_are_input_errors` | pass |
| 165 | Scale | Node lookup stays right after edits | `test_node_lookup_stays_right_after_edits` | pass |
| 166 | Data exchange | IFC4 export of members and sections (plain-text STEP) | `test_file_is_plain_ifc4_step`, `test_sections_are_written_in_si_units` | pass |
| 167 | Data exchange | IFC4 import of members (round trip) | `test_round_trip_keeps_members_sections_and_frame_flags`, `test_a_file_without_data_is_refused` | pass |
| 168 | Scripting | Python API: build, solve, read, save | `test_build_solve_read_and_save_a_truss`, `test_large_switch_gives_the_same_answer_as_the_dense_solver`, `test_member_loads_and_frames_through_the_api` | pass |
| 169 | Scripting | API examples in docs/api.md run | `test_the_examples_in_the_api_docs_run` | pass |
| 170 | Teaching | Problem sheet tutor: read a PDF sheet into problems, figures and answers | `test_a_sheet_splits_into_problems_with_answers_and_figures`, `test_question_kinds_follow_the_wording`, `test_tutor_walks_through_a_sheet` | pass |
| 171 | Teaching | Sheet questions: det K, loads from given displacements, answer check | `test_det_k_tells_a_stable_truss_from_a_mechanism`, `test_given_displacements_give_back_the_loads`, `test_the_sheet_answer_is_compared_number_by_number` | pass |
| 172 | Teaching | Figure reader: joints, bars, supports and loads from a sheet's figure | `test_reads_joints_bars_supports_and_a_load_and_ignores_a_label_line`, `test_the_values_scale_the_figure_and_the_solve_matches_the_sheet`, `test_a_draft_becomes_a_truss_without_repairs`, `test_solve_and_explain_reads_the_figure`, `test_only_the_update_check_touches_the_network` | pass |
| 173 | Drawing | Support symbols: pin, roller, fixed, inclined (canvas, PDF and DXF) | `test_dxf_draws_the_support_symbols_and_reads_back_only_the_elements`, `test_draw_with_tools_and_undo` | pass |
| 174 | Animation | Bounce, load ramp and moving load with force flow | `test_springs_animation_quiz_moving_and_teaching` | pass |
| 175 | Animation | Joint force polygon, assembly play, mechanism wobble, snap pulse | `test_joint_polygon_assembly_play_mechanism_and_pulse`, `test_joint_forces_close_into_a_polygon` | pass |
| 176 | Animation | 3D: bounce and load ramp with force flow, supports ride along | `test_deflection_scale_and_animation_change_the_dashed_shape` | pass |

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

