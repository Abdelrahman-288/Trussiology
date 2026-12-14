"""Every feature of the app and the tests that check it (scripts/verify_features.py reads
this and writes docs/verification.md). A test id is "file::function"."""

C, D, E, X, B, F, V = (
    "core/test_solver.py",
    "core/test_design.py",
    "core/test_engineering.py",
    "core/test_extensions.py",
    "core/test_benchmarks.py",
    "core/test_feature_gaps.py",
    "core/test_validation.py",
)
Q = "core/test_review_fixes.py"
LC = "core/test_load_codes.py"
FR, GF = "core/test_frames.py", "gui/test_frames.py"
ST, SG = "core/test_stability.py", "gui/test_stability_gui.py"
DY = "core/test_dynamics.py"
CAT, GR, SGUI = "core/test_catalogue.py", "core/test_groups.py", "gui/test_sections_gui.py"
S3, B3 = "core/test_space.py", "core/test_benchmarks.py"
W3, PS = "gui/test_space_window.py", "persistence/test_space_file.py"
G, H, P, R, I = (
    "gui/test_smoke.py",
    "gui/test_feature_gaps.py",
    "test_plotting.py",
    "persistence/test_project_file.py",
    "core/test_independent.py",
)
SP, IF, AP = "core/test_sparse.py", "persistence/test_ifc.py", "test_api.py"
T, UC = "test_trust.py", "test_update_check.py"
SH, SHG = "core/test_sheet.py", "gui/test_sheet_tutor.py"
AN, SD = "gui/test_animations.py", "gui/test_space_draw_window.py"

FEATURES: list[tuple[str, str, list[str]]] = [
    # ---- analysis
    (
        "Analysis",
        "Direct stiffness solver",
        [
            f"{C}::test_example1",
            f"{C}::test_example2",
            f"{B}::test_two_bar_symmetric_truss",
            f"{I}::test_matches_an_independent_solver",
        ],
    ),
    (
        "Analysis",
        "Step-by-step method (matrices and steps)",
        [
            f"{C}::test_result_keeps_the_method_matrices",
            f"{F}::test_text_report_has_every_section_and_the_method_steps",
        ],
    ),
    (
        "Analysis",
        "Mechanism detection with motion",
        [
            f"{C}::test_mechanism_single_pin",
            f"{V}::test_mechanism_is_an_error",
            f"{G}::test_mechanism_state",
        ],
    ),
    (
        "Analysis",
        "Input validation with Go to links",
        [
            f"{V}::test_no_support",
            f"{V}::test_member_i_equals_j",
            f"{V}::test_duplicate_node_id",
            f"{V}::test_load_in_restrained_direction",
        ],
    ),
    ("Analysis", "Determinacy degree", [f"{F}::test_determinacy_degree"]),
    (
        "Supports and loads",
        "Inclined rollers",
        [
            f"{X}::test_inclined_roller_equals_a_rotated_truss",
            f"{X}::test_inclined_at_0_and_90_match_the_plain_rollers",
        ],
    ),
    ("Supports and loads", "Support settlement", [f"{X}::test_settlement"]),
    (
        "Supports and loads",
        "Temperature loads",
        [f"{X}::test_heated_bar_between_pins", f"{B}::test_restrained_bar_heated"],
    ),
    (
        "Supports and loads",
        "Spring supports",
        [
            f"{E}::test_spring_in_series_with_bar",
            f"{E}::test_spring_only_node_round_trips",
            f"{I}::test_spring_support_independent",
        ],
    ),
    ("Supports and loads", "Self-weight", [f"{D}::test_self_weight_is_carried_by_the_supports"]),
    ("Supports and loads", "Load cases", [f"{D}::test_cases_switch_and_combine"]),
    (
        "Supports and loads",
        "Combinations",
        [f"{D}::test_parse_combo", f"{D}::test_bad_combination_is_an_input_error"],
    ),
    (
        "Load codes",
        "EN 1990 combinations (STR set B at ULS; SLS: characteristic, frequent, quasi-permanent)",
        [
            f"{LC}::test_en_uls_set_b_matches_eqs_6_10a_and_6_10b",
            f"{LC}::test_en_sls_characteristic_frequent_quasi_permanent",
            f"{LC}::test_en_category_comes_from_load_kinds",
        ],
    ),
    (
        "Load codes",
        "ASCE 7 combinations (LRFD and ASD)",
        [
            f"{LC}::test_asce_lrfd_all_seven_combinations",
            f"{LC}::test_asd_and_missing_cases_are_left_out",
            f"{LC}::test_generated_text_is_read_by_the_existing_parser_and_envelope",
        ],
    ),
    (
        "Load codes",
        "National annex table (editable factors, saved only when changed)",
        [
            f"{LC}::test_annex_override_changes_the_factors",
            f"{LC}::test_annex_rejects_unknown_keys",
            f"{LC}::test_load_kinds_and_annex_are_optional_keys",
        ],
    ),
    (
        "Load codes",
        "Fill from code (Loads step)",
        [f"{H}::test_fill_from_code_writes_the_combination"],
    ),
    (
        "Load codes",
        "Snow load on a duo- or mono-pitch roof (EN 1991-1-3, uniform)",
        [
            f"{LC}::test_mu1_table_values",
            f"{LC}::test_snow_total_equals_mu1_sk_span",
            f"{LC}::test_snow_reactions_balance_the_solved_truss",
            f"{LC}::test_steep_roof_has_no_snow",
        ],
    ),
    (
        "Supports and loads",
        "Envelope of combinations",
        [
            f"{D}::test_envelope_takes_the_worst_of_each_combination",
            f"{Q}::test_envelope_takes_the_worst_deflection_slenderness_and_buckling",
        ],
    ),
    ("Supports and loads", "Loads along elements", [f"{G}::test_template_spread_load_and_cases"]),
    ("Checks", "Euler buckling", [f"{B}::test_euler_buckling_load", f"{X}::test_buckling"]),
    (
        "Checks",
        "Allowable-stress utilisation",
        [f"{D}::test_utilisation_is_stress_over_allowable_or_buckling"],
    ),
    (
        "Checks",
        "EN 1993-1-1 member check",
        [
            f"{E}::test_ec3_buckling_reduction",
            f"{E}::test_ec3_compression_ratio_uses_chi",
            f"{I}::test_ec3_against_a_worked_example",
            f"{H}::test_check_to_en1993_from_the_units_step",
            f"{Q}::test_en1993_with_timber_warns",
            f"{Q}::test_unknown_design_code_is_dropped",
        ],
    ),
    (
        "Checks",
        "K factor and slenderness",
        [
            f"{D}::test_slenderness_and_deflection_checks",
            f"{D}::test_k_and_design_fields_round_trip",
        ],
    ),
    (
        "Checks",
        "Deflection check",
        [
            f"{D}::test_slenderness_and_deflection_checks",
            f"{Q}::test_deflection_ignores_settlement_and_zero_span",
        ],
    ),
    (
        "Design tools",
        "Auto-size members",
        [
            f"{D}::test_auto_size_picks_the_lightest_passing_section",
            f"{G}::test_material_autosize_envelope_and_summary",
            f"{Q}::test_auto_size_failures_match_the_returned_sections",
        ],
    ),
    ("Design tools", "Section library", [f"{D}::test_sections_match_hand_values_and_units"]),
    ("Design tools", "Material library", [f"{D}::test_materials_in_units"]),
    (
        "Design tools",
        "Six unit systems",
        [
            f"{F}::test_six_unit_systems",
            f"{D}::test_new_unit_systems_convert_consistently",
            f"{C}::test_unit_conversion_matches",
        ],
    ),
    (
        "Bridges",
        "Moving loads",
        [f"{E}::test_moving_load_two_axles", f"{I}::test_moving_load_against_direct_placement"],
    ),
    (
        "Bridges",
        "Influence lines",
        [
            f"{E}::test_influence_line_of_bottom_chord_matches_sections",
            f"{I}::test_influence_line_against_direct_solves",
            f"{Q}::test_influence_at_an_inclined_roller_uses_the_part_along_the_surface",
        ],
    ),
    (
        "Bridges",
        "Pre-camber",
        [
            f"{E}::test_camber_is_minus_dead_load_sag",
            f"{G}::test_pre_camber_lifts_nodes",
            f"{Q}::test_camber_ignores_heat_and_settlement",
        ],
    ),
    (
        "Bridges",
        "Connection forces",
        [f"{E}::test_connection_forces_list_every_element_at_a_joint"],
    ),
    # ---- frames (beam-columns)
    (
        "Frames",
        "Frame elements (axial + bending, 6 × 6)",
        [
            f"{B}::test_fixed_fixed_beam_uniform_load",
            f"{B}::test_cantilever_tip_load",
            f"{B}::test_portal_frame_fixed_bases_sway",
            f"{FR}::test_dof_layout_adds_rotation_only_at_rigid_frame_ends",
            f"{FR}::test_mixed_model_matrices_end_forces_and_equilibrium",
        ],
    ),
    (
        "Frames",
        "Pinned frame ends (moment releases)",
        [
            f"{B}::test_propped_cantilever_uniform_load",
            f"{B}::test_frame_pinned_at_both_ends_is_a_truss_bar",
        ],
    ),
    (
        "Frames",
        "Fixed supports and moment reactions",
        [
            f"{B}::test_portal_frame_fixed_bases_sway",
            f"{FR}::test_frame_mechanism_names_the_rotation",
        ],
    ),
    (
        "Frames",
        "Uniform and trapezoidal loads along elements",
        [
            f"{B}::test_fixed_fixed_beam_trapezoidal_load",
            f"{B}::test_portal_frame_pinned_bases_gravity",
            f"{FR}::test_combination_factors_member_loads_and_frame_self_weight",
            f"{FR}::test_member_load_on_a_truss_bar_is_an_input_error",
            f"{FR}::test_unit_conversion_scales_member_loads",
        ],
    ),
    (
        "Frames",
        "N, V and M diagrams (canvas, plot, PDF)",
        [
            f"{B}::test_simple_beam_shear_and_moment_diagrams",
            f"{FR}::test_mixed_model_matrices_end_forces_and_equilibrium",
            f"{GF}::test_frame_in_the_window",
        ],
    ),
    (
        "Frames",
        "Secondary moments in a truss with continuous chords",
        [f"{B}::test_pratt_with_continuous_chords_secondary_moments"],
    ),
    (
        "Frames",
        "Hand check at a rigid joint",
        [f"{FR}::test_hand_check_balances_a_rigid_joint_with_shear"],
    ),
    ("Frames", "Frame matrices, step-by-step K and quiz", [f"{GF}::test_frame_in_the_window"]),
    (
        "Frames",
        "Frame projects in .truss files",
        [f"{FR}::test_frame_project_round_trips_and_old_files_still_open"],
    ),
    # ---- modelling
    (
        "Modelling",
        "Canvas drawing",
        [
            f"{G}::test_draw_with_tools_and_undo",
            f"{G}::test_drag_element_and_tree_click_does_not_loop",
        ],
    ),
    ("Modelling", "Step panels with editable rows", [f"{G}::test_build_with_step_lists"]),
    ("Modelling", "Model tree", [f"{G}::test_drag_element_and_tree_click_does_not_loop"]),
    ("Modelling", "Undo and redo", [f"{G}::test_draw_with_tools_and_undo"]),
    ("Modelling", "Box-select and move", [f"{G}::test_box_select_move_copy_paste_delete"]),
    ("Modelling", "Copy and paste", [f"{G}::test_box_select_move_copy_paste_delete"]),
    (
        "Modelling",
        "Delete tool and right-click menu",
        [f"{G}::test_right_click_menu", f"{G}::test_delete_supports"],
    ),
    ("Modelling", "30°/45° angle snap", [f"{H}::test_grid_and_angle_snap"]),
    ("Modelling", "Grid snap", [f"{H}::test_grid_and_angle_snap"]),
    ("Modelling", "Dimension lines and rulers", [f"{H}::test_dimension_lines_and_tube_drawing"]),
    (
        "Modelling",
        "Templates",
        [f"{D}::test_templates_are_stable_and_determinate", f"{D}::test_pratt_and_howe_diagonals"],
    ),
    ("Modelling", "Mirror", [f"{D}::test_mirror_and_repeat", f"{G}::test_mirror_repeat_and_dxf"]),
    ("Modelling", "Repeat", [f"{D}::test_mirror_and_repeat"]),
    (
        "Modelling",
        "DXF import",
        [f"{D}::test_dxf_round_trip_and_polylines", f"{Q}::test_dxf_ignores_block_definitions"],
    ),
    (
        "Modelling",
        "DXF export",
        [f"{D}::test_dxf_round_trip_and_polylines", f"{G}::test_mirror_repeat_and_dxf"],
    ),
    (
        "Modelling",
        "Examples menu",
        [f"{G}::test_feature_examples_open_and_solve", f"{G}::test_open_example_and_solve"],
    ),
    # ---- results and teaching
    ("Results", "Deformed shape with auto scale", [f"{H}::test_auto_scale_labels_and_drawer"]),
    ("Results", "Element force labels", [f"{H}::test_auto_scale_labels_and_drawer"]),
    (
        "Results",
        "Colour by force",
        [f"{G}::test_inclined_settlement_temperature_and_force_colours"],
    ),
    ("Results", "Utilisation colours", [f"{G}::test_material_autosize_envelope_and_summary"]),
    (
        "Results",
        "Results summary with key results",
        [f"{G}::test_material_autosize_envelope_and_summary"],
    ),
    ("Results", "Results tables (drawer)", [f"{H}::test_auto_scale_labels_and_drawer"]),
    ("Teaching", "Load animation", [f"{G}::test_springs_animation_quiz_moving_and_teaching"]),
    ("Teaching", "Stiffness matrix cards", [f"{G}::test_stiffness_matrix_tab"]),
    ("Teaching", "Step-by-step K", [f"{G}::test_springs_animation_quiz_moving_and_teaching"]),
    ("Teaching", "Quiz mode", [f"{G}::test_springs_animation_quiz_moving_and_teaching"]),
    # ---- output
    (
        "Output",
        "PDF report",
        [
            f"{P}::test_pdf_report",
            f"{G}::test_section_picker_and_pdf_title_block",
            f"{H}::test_export_names_have_the_date_and_the_last_folder_is_remembered",
        ],
    ),
    (
        "Output",
        "Report options and logo",
        [f"{P}::test_pdf_with_some_parts_and_a_logo", f"{H}::test_report_options_reach_the_pdf"],
    ),
    ("Output", "Text report", [f"{F}::test_text_report_has_every_section_and_the_method_steps"]),
    ("Output", "CSV export", [f"{F}::test_csv_holds_the_same_numbers_as_the_result"]),
    (
        "Output",
        "Excel export",
        [
            f"{E}::test_xlsx_has_one_sheet_per_table",
            f"{G}::test_springs_animation_quiz_moving_and_teaching",
        ],
    ),
    ("Output", "Plot export", [f"{P}::test_plot_saves_png"]),
    ("Output", "Member list with weight", [f"{D}::test_member_list_and_joint_check"]),
    ("Output", "Hand check", [f"{D}::test_member_list_and_joint_check"]),
    # ---- dynamics (Phase 3)
    (
        "Dynamics",
        "Consistent and lumped mass matrices (truss and frame)",
        [
            f"{DY}::test_consistent_mass_total_is_rho_A_L",
            f"{DY}::test_lumped_mass_halves_at_each_end",
            f"{DY}::test_pinned_frame_keeps_the_total_mass",
        ],
    ),
    (
        "Dynamics",
        "Self-weight mass and nodal masses (x and y, unit conversion)",
        [
            f"{DY}::test_nodal_mass_adds_in_x_and_y",
            f"{DY}::test_nodal_mass_converts_with_the_units",
            f"{DY}::test_mass_key_is_optional_in_project_files",
        ],
    ),
    (
        "Dynamics",
        "Natural frequencies and periods (simply supported beam, shear frame)",
        [
            f"{B}::test_simply_supported_beam_frequencies_and_participation",
            f"{B}::test_lumped_beam_frequencies_converge",
            f"{B}::test_two_storey_shear_frame_frequencies",
        ],
    ),
    (
        "Dynamics",
        "Mode shapes, mass normalisation and participating mass",
        [
            f"{DY}::test_modes_are_mass_normalised_and_sorted",
            f"{DY}::test_participation_ratios_do_not_exceed_one",
            f"{B}::test_simply_supported_beam_frequencies_and_participation",
        ],
    ),
    (
        "Dynamics",
        "Dynamics input errors (mechanism, no mass)",
        [f"{DY}::test_mechanism_is_an_error", f"{DY}::test_no_mass_is_an_input_error"],
    ),
    (
        "Dynamics",
        "EN 1998-1 elastic and design spectra (types 1 and 2, ground A–E)",
        [
            f"{B}::test_en1998_elastic_spectrum_branches",
            f"{B}::test_en1998_design_spectrum_and_lower_bound",
            f"{B}::test_en1998_importance_and_type2_spectrum",
            f"{DY}::test_bad_spectrum_input_is_rejected",
        ],
    ),
    (
        "Dynamics",
        "Response spectrum: base shear = m_eff · Sa",
        [f"{B}::test_base_shear_is_effective_mass_times_spectral_acceleration"],
    ),
    (
        "Dynamics",
        "Modal combination (SRSS and CQC)",
        [
            f"{DY}::test_cqc_equals_srss_for_well_separated_modes",
            f"{DY}::test_cqc_adds_correlated_modes",
        ],
    ),
    # ---- app
    (
        "App",
        ".truss project files",
        [
            f"{R}::test_round_trip",
            f"{R}::test_bad_values",
            f"{R}::test_invalid_json",
            f"{R}::test_wrong_schema",
        ],
    ),
    ("App", "Autosave and crash recovery", [f"{G}::test_autosave_recovery_and_recent"]),
    ("App", "Open recent", [f"{G}::test_autosave_recovery_and_recent"]),
    ("App", "Installer", []),  # checked by hand: see "Install and uninstall" in the report
    ("App", "Dark and light themes", [f"{G}::test_dark_mode_switch"]),
    ("App", "Keyboard shortcuts", [f"{H}::test_keyboard_shortcuts"]),
    ("App", "Start-up screen", [f"{H}::test_start_up_screen_calls_back_once"]),
    ("App", "Welcome name and Change name", [f"{G}::test_welcome", f"{G}::test_change_name"]),
    ("App", "Member and support drawings", [f"{H}::test_dimension_lines_and_tube_drawing"]),
    ("App", "Self-test mode", [f"{H}::test_self_test_mode"]),
    ("App", "Verification manual (written from the benchmark tests)",
     [f"{T}::test_every_benchmark_is_marked_for_the_manual"]),
    ("App", "Update check (opt-in; the only network call)",
     [f"{UC}::test_fetch_is_one_plain_get_with_a_generic_user_agent",
      f"{UC}::test_offline_or_slow_fails_silently",
      f"{UC}::test_newer_version_is_reported_only_when_it_is_newer",
      f"{UC}::test_a_bad_version_file_is_ignored",
      f"{UC}::test_only_the_update_check_touches_the_network",
      "gui/test_update_gui.py::test_a_newer_release_asks_once_and_opens_the_page"]),
    ("App", "Open log folder", [f"{UC}::test_log_folder_is_created_and_opened"]),
    ("App", "Support page",
     [f"{T}::test_support_page_gives_the_log_path_the_version_file_and_the_issues_link"]),
    ("App", "Code signing hook (only when a certificate is set)",
     [f"{T}::test_signing_does_nothing_without_a_certificate",
      f"{T}::test_signing_stops_with_an_error_when_signtool_is_missing",
      f"{T}::test_signing_a_missing_file_is_an_error"]),
    # ---- stability (Phase 2)
    (
        "Stability",
        "Buckling modes (load factors and mode shapes)",
        [
            f"{B}::test_euler_column_buckling_for_each_effective_length",
            f"{B}::test_euler_second_mode_of_a_pinned_column_is_four_times_the_first",
            f"{B}::test_portal_frame_sway_buckling_with_a_rigid_beam",
            f"{ST}::test_buckling_mode_shape_is_the_half_sine_of_a_pinned_column",
            f"{ST}::test_no_buckling_without_compression",
        ],
    ),
    (
        "Stability",
        "Buckling mode drawn and swung on the canvas",
        [f"{SG}::test_buckling_window_shows_a_swinging_mode_and_the_member_selector"],
    ),
    (
        "Stability",
        "Second-order (P-Δ) with amplification",
        [
            f"{B}::test_cantilever_pdelta_against_the_closed_form",
            f"{ST}::test_pdelta_reports_the_amplification",
            f"{ST}::test_pdelta_above_the_critical_load_says_so",
        ],
    ),
    (
        "Stability",
        "Tension-only and compression-only members",
        [
            f"{B}::test_braced_panel_with_tension_only_diagonal_against_the_hand_result",
            f"{ST}::test_slack_members_are_listed_and_carry_nothing",
        ],
    ),
    (
        "Stability",
        "Member switching that does not settle is reported",
        [f"{ST}::test_braced_panel_that_cannot_settle_says_so"],
    ),
    (
        "Stability",
        "Mechanism still reported when slack members leave it unstable",
        [f"{ST}::test_mechanism_still_reported_when_slack_members_leave_it_unstable"],
    ),
    (
        "Stability",
        "Only and second-order keys in .truss files",
        [
            f"{ST}::test_only_and_second_order_round_trip_and_old_files_open",
            f"{ST}::test_bad_only_value_is_a_file_error",
        ],
    ),
    (
        "Stability",
        "Slender truss (span/depth 1000) is not a mechanism",
        [f"{ST}::test_slender_truss_is_not_a_mechanism"],
    ),
    # ---- sections, groups and materials
    (
        "Sections and materials",
        "Catalogue section files (CSV per family, header with source)",
        [
            f"{CAT}::test_parse_reads_header_values_and_props",
            f"{CAT}::test_bad_files_are_refused_with_the_reason",
            f"{CAT}::test_bundled_files_parse_and_use_known_families",
        ],
    ),
    (
        "Sections and materials",
        "Section picker by family; catalogue sections in lookups",
        [
            f"{CAT}::test_catalogue_sections_join_the_picker_and_the_lookups",
            f"{CAT}::test_empty_families_are_not_offered_and_calculated_ones_are_unchanged",
            f"{SGUI}::test_family_then_size_and_group_field",
        ],
    ),
    (
        "Sections and materials",
        "Buckling curve per catalogue family (EN 1993 table 6.2)",
        [f"{CAT}::test_catalogue_sections_join_the_picker_and_the_lookups"],
    ),
    (
        "Sections and materials",
        "Design groups: one section per group, lightest that passes",
        [
            f"{GR}::test_a_group_gets_one_section_that_passes_every_member",
            f"{GR}::test_members_outside_a_group_are_still_sized_one_by_one",
        ],
    ),
    (
        "Sections and materials",
        "Group summary (section, length, weight) in the text report",
        [
            f"{GR}::test_group_summary_and_report_block",
            f"{GR}::test_unused_names_keep_their_place_in_the_summary",
        ],
    ),
    (
        "Sections and materials",
        "Group keys in .truss files (optional, old files open)",
        [
            f"{GR}::test_group_keys_round_trip_and_old_files_open",
            f"{GR}::test_groups_must_be_a_list_of_names",
            f"{GR}::test_member_group_must_be_text",
        ],
    ),
    (
        "Sections and materials",
        "Material grades by thickness band (S355, S460, A992, A500 C)",
        [
            f"{CAT}::test_banded_grades_take_the_yield_of_the_thickness",
            f"{CAT}::test_new_grades_have_their_published_yield_strength",
        ],
    ),
    # ---- 3D (Phase 6)
    (
        "3D",
        "3D space truss (3 DOF per node): solve and reactions",
        [
            f"{B3}::test_space_tripod_closed_form",
            f"{S3}::test_equilibrium_of_reactions_and_loads",
            f"{S3}::test_mechanism_is_reported_not_solved",
        ],
    ),
    (
        "3D",
        "3D frame elements with torsion and bending, rolled and released ends",
        [
            f"{S3}::test_planar_portal_matches_the_2d_solver",
            f"{S3}::test_roll_90_swaps_the_bending_inertia",
            f"{S3}::test_hinge_mid_span_has_zero_moment",
            f"{S3}::test_frame_member_needs_torsion_and_bending_constants",
        ],
    ),
    (
        "3D",
        "3D cantilever with torsion (closed form)",
        [f"{B3}::test_space_cantilever_with_torsion_and_bending"],
    ),
    (
        "3D",
        "3D four-leg tower (symmetry closed form)",
        [f"{B3}::test_space_four_leg_tower_closed_form"],
    ),
    (
        "3D",
        "3D input text, line-numbered errors",
        [
            f"{S3}::test_text_input_round_trip_and_line_errors",
            f"{S3}::test_bad_input_names_the_problem",
        ],
    ),
    (
        "3D",
        "3D window: solve, results, orbit, pan, zoom",
        [
            f"{W3}::test_3d_window_solves_the_tripod",
            f"{W3}::test_3d_window_shows_input_and_mechanism_errors",
        ],
    ),
    # ---- 3D drawing (Phase 9, item 1)
    (
        "3D",
        "3D work plane (XY, XZ, YZ at an offset) and the view-to-plane mapping",
        [
            "core/test_space_draw.py::test_plane_point_inverts_the_projection",
            "core/test_space_draw.py::test_plane_point_is_none_when_the_ray_is_parallel",
            "core/test_space_draw.py::test_mapping_matches_matplotlib_drawing",
            "core/test_space_draw.py::test_work_plane_snaps_and_names_its_axes",
        ],
    ),
    (
        "3D",
        "3D mouse drawing: snapped nodes, members, select, drag, delete, undo",
        [
            "gui/test_space_draw_window.py::test_click_snaps_a_node_to_the_work_plane_grid",
            "gui/test_space_draw_window.py::test_clicks_on_the_plane_keep_the_plane_offset",
            "gui/test_space_draw_window.py::test_member_by_two_clicks_then_undo_and_redo",
            "gui/test_space_draw_window.py::test_drag_of_selected_nodes_moves_them_in_grid_steps",
            "core/test_space_draw.py::test_add_node_refuses_a_coincident_node_and_numbers_from_the_last",
            "core/test_space_draw.py::test_first_member_takes_the_example_values_later_ones_copy_the_last",
            "core/test_space_draw.py::test_delete_removes_attached_members_and_move_keeps_connections",
        ],
    ),
    (
        "3D",
        "3D copy of selected nodes and bays to another level",
        [
            "core/test_space_draw.py::test_copy_to_level_copies_nodes_and_the_bays_between_them",
            "gui/test_space_draw_window.py::test_select_then_copy_to_a_level_and_delete",
        ],
    ),
    (
        "3D",
        "3D empty model solves (window with an empty editor)",
        ["core/test_space_draw.py::test_an_empty_3d_model_solves_to_nothing"],
    ),
    # ---- 3D tables (Phase 9, item 2)
    (
        "3D",
        "3D nodes and members tables: supports and loads as columns, cell editing",
        [
            "core/test_space_draw.py::test_set_field_edits_one_cell_and_rejects_bad_text",
            "gui/test_space_draw_window.py::test_tables_show_the_model_and_a_cell_edit_is_one_undo_step",
        ],
    ),
    (
        "3D",
        "3D input comments kept when drawing (full-line comments)",
        ["core/test_space_draw.py::test_full_line_comments_survive_a_drawing_edit"],
    ),
    # ---- 3D loads (Phase 9, item 3)
    (
        "3D",
        "3D member loads: uniform and point, local or global axes (closed forms)",
        [
            f"{B}::test_cantilever_under_uniform_load_matches_qL4_over_8EI",
            f"{B}::test_cantilever_tip_load_matches_PL3_over_3EI",
            f"{B}::test_cantilever_point_load_on_the_member_gives_the_same_tip_as_at_the_tip",
            f"{B}::test_midspan_load_on_a_pinned_pinned_beam_matches_PL3_over_48EI",
            f"{B}::test_point_load_on_a_pinned_span_gives_the_statical_reactions_exactly",
            "core/test_space_loads.py::test_global_and_local_axes_of_a_member_load_agree_on_a_horizontal_member",
        ],
    ),
    (
        "3D",
        "3D self-weight: a frame as its uniform load, a hanging bar's lumped weight",
        [
            f"{B}::test_self_weight_of_a_frame_is_the_same_as_its_uniform_load",
            f"{B}::test_hanging_truss_bar_carries_half_its_weight_at_each_end",
        ],
    ),
    (
        "3D",
        "3D planar frame with member loads matches the 2D solver",
        [f"{B}::test_planar_frame_with_member_load_matches_the_2d_solver"],
    ),
    (
        "3D",
        "3D load cases, combinations (factored sums) and equilibrium",
        [
            "core/test_space_loads.py::test_combination_is_the_factored_sum_of_its_cases",
            "core/test_space_loads.py::test_equilibrium_of_reactions_with_member_loads_and_self_weight",
        ],
    ),
    (
        "3D",
        "3D load rules and input text: truss bars, axial loads, line-numbered errors",
        [
            "core/test_space_loads.py::test_member_loads_on_a_truss_bar_and_axial_loads_are_errors",
            "core/test_space_loads.py::test_load_text_round_trips_and_bad_lines_name_the_line",
            "core/test_space_loads.py::test_3d_file_keeps_loads_combinations_and_gamma",
        ],
    ),
    # ---- 3D results (Phase 9, item 4)
    (
        "3D",
        "3D internal forces along frame members: moment and shear (closed forms)",
        [
            "core/test_benchmarks.py::test_internal_moment_of_a_cantilever_and_a_simple_span_under_uniform_load",
            "core/test_benchmarks.py::test_internal_moment_of_a_point_load_is_Pab_over_L_and_dM_dx_is_the_shear",
        ],
    ),
    (
        "3D",
        "3D member forces table and moment diagram in the view",
        ["gui/test_space_draw_window.py::test_member_forces_tab_lists_both_ends_of_each_frame"],
    ),
    # ---- 3D design (Phase 9, item 5)
    (
        "3D",
        "3D axial check and auto-size of truss bars agree with 2D (both codes)",
        [
            "core/test_benchmarks.py::test_space_auto_size_matches_the_2d_auto_size_on_a_planar_truss",
            "core/test_benchmarks.py::test_tension_bar_utilisation_is_N_over_A_times_allowable",
        ],
    ),
    (
        "3D",
        "3D design rules: frames not checked, bars need Iy and Iz, file and text keys",
        [
            "core/test_space_design.py::test_frame_members_are_not_checked_and_bars_need_second_moments",
            "core/test_space_design.py::test_text_and_file_keep_the_design_settings_and_sections",
            "core/test_space_design.py::test_auto_size_needs_an_allowable_stress_and_gives_bars_a_section",
            "core/test_space_design.py::test_a_truss_bar_keeps_its_second_moments_in_the_text",
        ],
    ),
    (
        "3D",
        "3D auto-size button: one undo step, sections named in the status",
        [
            "gui/test_space_draw_window.py::test_auto_size_button_sets_the_bars_and_undoes_in_one_step"
        ],
    ),
    # ---- 3D stability, templates, examples (Phase 9, item 6)
    (
        "3D",
        "3D buckling of a cantilever column in both planes and higher modes (Euler)",
        ["core/test_benchmarks.py::test_euler_buckling_of_a_cantilever_column_in_3d"],
    ),
    (
        "3D",
        "3D P-Δ: cantilever sway under axial compression (beam-column closed form)",
        ["core/test_benchmarks.py::test_pdelta_tip_deflection_matches_the_beam_column_closed_form"],
    ),
    (
        "3D",
        "3D tension-only and compression-only bars match the 2D solver, with slack bars",
        ["core/test_benchmarks.py::test_tension_only_bars_match_the_2d_solver"],
    ),
    (
        "3D",
        "3D tower template: symmetric load shares equally on four legs",
        ["core/test_benchmarks.py::test_symmetric_tower_shares_a_symmetric_load_equally"],
    ),
    (
        "3D",
        "3D only= and pdelta keys (text and file), validation, and the P-Δ buckling limit",
        [
            "core/test_space_stability.py::test_only_and_pdelta_survive_text_and_file",
            "core/test_space_stability.py::test_a_plain_file_keeps_the_defaults",
            "core/test_space_stability.py::test_only_is_for_a_truss_bar_and_takes_two_values",
            "core/test_space_stability.py::test_pdelta_with_no_load_is_the_linear_answer",
            "core/test_space_stability.py::test_no_buckling_factor_without_compression",
            "core/test_space_stability.py::test_pdelta_past_the_buckling_load_says_so",
            "core/test_space_stability.py::test_the_tower_needs_positive_sizes_and_a_level",
        ],
    ),
    (
        "3D",
        "3D window: slack and buckling lines, P-Δ switch, tower button, example opens",
        [
            "gui/test_space_draw_window.py::test_summary_reports_slack_bars_and_buckling_and_the_tower_button_works",
            "core/test_space_stability.py::test_the_3d_tower_example_opens_and_is_in_equilibrium",
        ],
    ),
    # ---- 3D in the main window (Phase 9, item 7)
    (
        "3D",
        "3D editor is a tab of the main window; Support mode sets pin, fixed or free on a node",
        [
            "gui/test_space_draw_window.py::test_the_3d_editor_is_a_tab_of_the_main_window_and_keeps_its_model",
            "gui/test_space_draw_window.py::test_support_mode_sets_the_chosen_support_on_the_node_clicked",
        ],
    ),
    # ---- 3D window layout: professional workspace (Phase 9, CAD rebuild)
    (
        "3D",
        "3D workspace: result chips, storeys, checks, member card, plan beside the 3D view",
        ["gui/test_space_draw_window.py::test_chips_member_card_and_plan_follow_the_model"],
    ),
    # ---- 3D window: one toolbar row, tool rail, browser, plan and status bar
    (
        "3D",
        "3D window: tool rail, command prompt, saved views and check clicks follow the model",
        [
            "gui/test_space_draw_window.py::test_tool_rail_prompt_views_and_check_clicks_follow_the_model"
        ],
    ),
    # ---- 3D CAD workspace, step 8: report, take-off and saved views (Phase 9, CAD rebuild)
    (
        "3D",
        "3D report to Excel and PDF, with the take-off (length and weight per section)",
        [
            "core/test_space_report.py::test_takeoff_totals_length_and_weight_per_section",
            "core/test_space_report.py::test_report_sheets_have_forces_and_reactions_only_once_solved",
            "gui/test_space_draw_window.py::test_saved_view_comes_back_and_the_report_is_written",
        ],
    ),
    # ---- 3D CAD workspace, step 7: trust (Phase 9, CAD rebuild)
    (
        "3D",
        "3D model checks: unjoined nodes, repeated and zero-length members are marked",
        [
            "core/test_space_grids.py::test_trust_checks_find_unjoined_nodes_repeated_and_zero_length_members"
        ],
    ),
    (
        "3D",
        "3D Measure tool: distance, steps along each axis and the angle in the work plane",
        [
            "gui/test_space_draw_window.py::test_measure_gives_distance_steps_and_angle_and_issues_are_marked"
        ],
    ),
    # ---- 3D CAD workspace, step 6: results (Phase 9, CAD rebuild)
    (
        "3D",
        "3D results: N, Vy, Vz, T, My and Mz diagrams per member; reaction arrows",
        [
            "gui/test_space_draw_window.py::test_reactions_are_arrows_and_every_internal_action_draws"
        ],
    ),
    (
        "3D",
        "3D deflected shape with a scale slider and animation; member results in the properties",
        [
            "gui/test_space_draw_window.py::test_deflection_scale_and_animation_change_the_dashed_shape",
            "gui/test_space_draw_window.py::test_the_selected_member_shows_its_results_and_utilisation",
        ],
    ),
    # ---- 3D CAD workspace, step 5: display (Phase 9, CAD rebuild)
    (
        "3D",
        "3D labels on demand (N, M) and colour by force, utilisation or section",
        ["gui/test_space_draw_window.py::test_labels_and_colour_by_utilisation_and_section"],
    ),
    # ---- 3D CAD workspace, step 4: modelling speed (Phase 9, CAD rebuild)
    (
        "3D",
        "3D AR command: linear array of the selected nodes and members, with checks",
        [
            "core/test_space_draw.py::test_merge_joins_coincident_nodes_and_drops_the_members_that_repeat",
            "gui/test_space_draw_window.py::test_array_and_merge_commands_change_the_model",
        ],
    ),
    (
        "3D",
        "3D MG command: joins coincident nodes, keeps restraints and loads, drops repeated members",
        [
            "core/test_space_draw.py::test_merge_joins_coincident_nodes_and_drops_the_members_that_repeat",
            "gui/test_space_draw_window.py::test_array_and_merge_commands_change_the_model",
        ],
    ),
    # ---- 3D CAD workspace, step 3: grids and storeys (Phase 9, CAD rebuild)
    (
        "3D",
        "3D grids and storeys: text lines, JSON keys, and old files still open",
        [
            "core/test_space_grids.py::test_grid_and_storey_lines_round_trip_through_the_text",
            "core/test_space_grids.py::test_json_keeps_grids_and_storeys_and_an_old_file_still_opens",
            "core/test_space_grids.py::test_bad_grid_and_storey_lines_are_reported_with_the_line_number",
        ],
    ),
    (
        "3D",
        "3D grid crossings are named and snap points; nodes on a storey can be shown alone",
        [
            "core/test_space_grids.py::test_grid_crossings_are_named_lettered_first_and_at_the_right_place",
            "core/test_space_grids.py::test_nodes_on_a_storey_are_the_ones_at_its_height",
            "gui/test_space_draw_window.py::test_object_snap_takes_a_grid_crossing_and_the_storey_filter_hides_the_rest",
        ],
    ),
    (
        "3D",
        "3D GRID and STOREY commands add grid lines and storeys, with names checked",
        [
            "gui/test_space_draw_window.py::test_grid_and_storey_commands_add_to_the_model",
            "core/test_space_grids.py::test_adding_a_grid_or_storey_checks_the_name_and_the_axis",
        ],
    ),
    # ---- 3D CAD workspace, step 2: drawing (Phase 9, CAD rebuild)
    (
        "3D",
        "3D command line: L, N, M, E and CO, and typed x,y,z or @dx,dy,dz points",
        [
            "gui/test_space_draw_window.py::test_command_line_draws_a_member_from_typed_points",
            "core/test_space_draw.py::test_typed_points_are_absolute_or_relative_to_the_last_point",
        ],
    ),
    (
        "3D",
        "3D object snap to nodes and member midpoints; ortho (F8) keeps lines on an axis",
        [
            "gui/test_space_draw_window.py::test_object_snap_takes_a_member_midpoint_over_the_grid",
            "gui/test_space_draw_window.py::test_ortho_keeps_a_drawn_line_on_an_axis",
            "gui/test_space_draw_window.py::test_f8_and_the_window_menu_are_wired",
        ],
    ),
    (
        "3D",
        "3D window and crossing boxes: a window takes what is inside, a crossing what it touches",
        ["gui/test_space_draw_window.py::test_window_and_crossing_boxes_select_differently"],
    ),
    (
        "3D",
        "3D rubber band with live length and angle, properties line, right-click menu",
        [
            "gui/test_space_draw_window.py::test_properties_line_and_rubber_band_show_length_and_angle",
            "gui/test_viewport3d.py::test_a_right_click_without_a_drag_opens_the_menu_and_a_right_drag_pans",
        ],
    ),
    # ---- 3D CAD workspace, step 1: own viewport (Phase 9, CAD rebuild)
    (
        "3D",
        "3D viewport: own orbit camera on a Tk canvas, named views, zoom extents, perspective",
        [
            "gui/test_viewport3d.py::test_the_basis_is_orthonormal_in_every_named_view",
            "gui/test_viewport3d.py::test_a_world_point_maps_to_pixels_and_back_on_the_plane",
            "gui/test_viewport3d.py::test_zoom_keeps_the_point_under_the_cursor",
            "gui/test_viewport3d.py::test_orbit_and_pan_change_the_view_but_not_the_basis_size",
            "gui/test_viewport3d.py::test_zoom_extents_contains_the_model",
        ],
    ),
    (
        "3D",
        "3D hover tooltip shows the node number and coordinates",
        ["gui/test_space_draw_window.py::test_hovering_a_node_shows_its_number_and_coordinates"],
    ),
    (
        "3D",
        "3D model files (dim key), 2D files unchanged",
        [
            f"{PS}::test_3d_round_trip_and_dim_key",
            f"{PS}::test_2d_open_refuses_a_3d_file_and_3d_open_refuses_a_2d_file",
            f"{PS}::test_bad_3d_values_are_file_errors",
        ],
    ),
    ("Scale", "Sparse linear solve for large models (band, RCM ordering)",
     [f"{SP}::test_sparse_matches_dense_on_the_benchmark_examples",
      f"{SP}::test_sparse_matches_dense_on_braced_grids",
      f"{SP}::test_sparse_matches_dense_on_a_portal_with_member_loads_hinge_and_settlement",
      f"{SP}::test_band_factor_matches_numpy_across_block_boundaries",
      f"{SP}::test_rcm_is_a_permutation_and_keeps_grid_bandwidth_small",
      f"{SP}::test_three_thousand_nodes_solve_with_small_residual"]),
    ("Scale", "Mechanisms and unsupported models in the large solver",
     [f"{SP}::test_a_mechanism_is_reported", f"{SP}::test_unsupported_models_are_input_errors"]),
    ("Scale", "Node lookup stays right after edits",
     [f"{SP}::test_node_lookup_stays_right_after_edits"]),
    ("Data exchange", "IFC4 export of members and sections (plain-text STEP)",
     [f"{IF}::test_file_is_plain_ifc4_step",
      f"{IF}::test_sections_are_written_in_si_units"]),
    ("Data exchange", "IFC4 import of members (round trip)",
     [f"{IF}::test_round_trip_keeps_members_sections_and_frame_flags",
      f"{IF}::test_a_file_without_data_is_refused"]),
    ("Scripting", "Python API: build, solve, read, save",
     [f"{AP}::test_build_solve_read_and_save_a_truss",
      f"{AP}::test_large_switch_gives_the_same_answer_as_the_dense_solver",
      f"{AP}::test_member_loads_and_frames_through_the_api"]),
    ("Scripting", "API examples in docs/api.md run",
     [f"{AP}::test_the_examples_in_the_api_docs_run"]),
    ("Teaching", "Problem sheet tutor: read a PDF sheet into problems, figures and answers",
     [f"{SH}::test_a_sheet_splits_into_problems_with_answers_and_figures",
      f"{SH}::test_question_kinds_follow_the_wording",
      f"{SHG}::test_tutor_walks_through_a_sheet"]),
    ("Teaching", "Sheet questions: det K, loads from given displacements, answer check",
     [f"{SH}::test_det_k_tells_a_stable_truss_from_a_mechanism",
      f"{SH}::test_given_displacements_give_back_the_loads",
      f"{SH}::test_the_sheet_answer_is_compared_number_by_number"]),
    ("Teaching", "Figure reader: joints, bars, supports and loads from a sheet's figure",
     ["core/test_figure_reader.py::test_reads_joints_bars_supports_and_a_load_and_ignores_a_label_line",
      "core/test_figure_reader.py::test_the_values_scale_the_figure_and_the_solve_matches_the_sheet",
      f"{SH}::test_a_draft_becomes_a_truss_without_repairs",
      f"{SHG}::test_solve_and_explain_reads_the_figure",
      f"{UC}::test_only_the_update_check_touches_the_network"]),
    ("Drawing", "Support symbols: pin, roller, fixed, inclined (canvas, PDF and DXF)",
     [f"{Q}::test_dxf_draws_the_support_symbols_and_reads_back_only_the_elements",
      "gui/test_smoke.py::test_draw_with_tools_and_undo"]),
    ("Animation", "Bounce, load ramp and moving load with force flow",
     ["gui/test_smoke.py::test_springs_animation_quiz_moving_and_teaching"]),
    ("Animation", "Joint force polygon, assembly play, mechanism wobble, snap pulse",
     [f"{AN}::test_joint_polygon_assembly_play_mechanism_and_pulse",
      f"{SH}::test_joint_forces_close_into_a_polygon"]),
    ("Animation", "3D: bounce and load ramp with force flow, supports ride along",
     [f"{SD}::test_deflection_scale_and_animation_change_the_dashed_shape"]),
]
