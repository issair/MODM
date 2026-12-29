-- MODM E+F Middle Layer Schema (Aligned with MODM Whitepaper v0.10)

CREATE TABLE st_study (
            st_study_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            domain_group TEXT NOT NULL,
            study_title TEXT,
            sponsor_id TEXT NOT NULL,
            confidentiality_level TEXT NOT NULL,
            purpose_policy TEXT NOT NULL,
            source_encoding TEXT,
            studyid TEXT
        );

CREATE TABLE or_site (
            or_site_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            site_code TEXT NOT NULL,
            site_role TEXT NOT NULL
        );

CREATE TABLE ph_subject (
            ph_subject_id TEXT PRIMARY KEY,
            st_study_id TEXT NOT NULL,
            local_subject_key TEXT NOT NULL,
            species_or_cohort TEXT,
            sex TEXT,
            is_control INTEGER DEFAULT 0,
            strain TEXT,
            age TEXT,
            age_unit TEXT,
            arm_code TEXT
        );

CREATE TABLE dg_file (
            dg_file_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            file_name TEXT NOT NULL,
            file_size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            detected_encoding TEXT
        );

CREATE TABLE et_grant (
            et_grant_id TEXT PRIMARY KEY,
            st_study_id TEXT NOT NULL,
            purpose TEXT NOT NULL,
            decision TEXT NOT NULL,
            sponsor_id TEXT NOT NULL,
            confidentiality_level TEXT NOT NULL,
            hcd_strippable INTEGER DEFAULT 0
        );

CREATE TABLE ix_map (
            ix_map_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            source_field TEXT NOT NULL,
            target_entity_field TEXT NOT NULL,
            map_type TEXT NOT NULL,
            direction TEXT NOT NULL,
            loss_note TEXT,
            ix_trace_op TEXT,
            loss_kind TEXT,
            principle_ref TEXT
        );

CREATE TABLE dq_result (
            dq_result_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            domain_group TEXT NOT NULL,
            rule_id TEXT NOT NULL,
            rule_name TEXT NOT NULL,
            dispute_class TEXT NOT NULL,
            severity TEXT NOT NULL,
            affected_rows INTEGER NOT NULL,
            training_impact TEXT NOT NULL,
            evidence_note TEXT,
            decision TEXT,
            checked_at TEXT
        );

CREATE TABLE md_ext_supp (
            supp_id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_id TEXT NOT NULL,
            record_path TEXT NOT NULL,
            source_namespace TEXT NOT NULL,
            field_name TEXT NOT NULL,
            raw_value TEXT
        );

CREATE TABLE gn_tax_stub (
            gn_tax_id TEXT PRIMARY KEY,
            species_name TEXT NOT NULL,
            ncbi_taxon_id TEXT
        );

CREATE TABLE im_image_stub (
            im_image_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            exp_id TEXT,
            group_id TEXT,
            individual_id TEXT,
            organ TEXT,
            image_file_ref TEXT
        );

CREATE TABLE dc_version_stub (
            dc_version_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            doc_title TEXT NOT NULL,
            doc_version TEXT NOT NULL
        );

CREATE TABLE nc_study (
            nc_study_id TEXT PRIMARY KEY,
            st_study_id TEXT NOT NULL,
            study_class TEXT NOT NULL,
            glp_status TEXT NOT NULL,
            gn_tax_id TEXT
        );

CREATE TABLE hp_finding (
            hp_finding_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            nc_study_id TEXT NOT NULL,
            ph_subject_id TEXT NOT NULL,
            composite_path TEXT NOT NULL,
            dg_loc TEXT NOT NULL,
            specimen_term TEXT NOT NULL,
            raw_result TEXT,
            std_result TEXT,
            severity TEXT,
            slide_no TEXT,
            wsi_matched INTEGER,
            is_control INTEGER DEFAULT 0,
            dispute_class TEXT NOT NULL,
            training_eligible TEXT NOT NULL,
            mi_seq TEXT,
            body_system TEXT,
            anatomical_region TEXT,
            direction TEXT,
            result_category TEXT,
            severity_version TEXT,
            evaluator TEXT,
            obs_date_text TEXT,
            status TEXT,
            reason TEXT,
            projection_state TEXT
        );

CREATE TABLE no_obs_test (
            no_obs_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            nc_study_id TEXT NOT NULL,
            ph_subject_id TEXT NOT NULL,
            composite_path TEXT NOT NULL,
            dg_loc TEXT NOT NULL,
            obs_domain TEXT NOT NULL,
            test_name_raw TEXT,
            test_name_std TEXT,
            raw_value TEXT,
            raw_unit TEXT,
            std_value TEXT,
            std_unit TEXT,
            removal_reason_raw TEXT,
            removal_reason_std TEXT,
            dispute_class TEXT NOT NULL,
            training_eligible TEXT NOT NULL
        );

CREATE TABLE ct_trial (
            ct_trial_id TEXT PRIMARY KEY,
            st_study_id TEXT NOT NULL,
            trial_phase TEXT NOT NULL,
            enrolled_subjects INTEGER NOT NULL
        );

CREATE TABLE cl_visit (
            cl_visit_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            ph_subject_id TEXT NOT NULL,
            visit_num TEXT,
            visit_name TEXT,
            visit_kind TEXT NOT NULL,
            occurred_on TEXT,
            date_precision TEXT NOT NULL,
            dg_loc TEXT NOT NULL
        );

CREATE TABLE lb_lab (
            lb_lab_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            ph_subject_id TEXT NOT NULL,
            composite_path TEXT NOT NULL,
            dg_loc TEXT NOT NULL,
            test_code TEXT NOT NULL,
            qualifier TEXT,
            raw_result TEXT,
            raw_unit TEXT,
            bound_value REAL,
            std_char TEXT,
            std_unit TEXT,
            std_num REAL,
            ref_range_present INTEGER DEFAULT 1,
            normal_flag TEXT,
            dispute_class TEXT NOT NULL,
            training_eligible TEXT NOT NULL,
            lb_seq TEXT,
            cl_visit_id TEXT,
            collection_text TEXT,
            std_qualifier TEXT,
            std_bound REAL,
            status TEXT,
            reason TEXT,
            projection_state TEXT,
            lower_text TEXT,
            upper_text TEXT,
            std_low REAL,
            std_high REAL
        );

CREATE TABLE ae_event (
            ae_event_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            ph_subject_id TEXT NOT NULL,
            composite_path TEXT NOT NULL,
            dg_loc TEXT NOT NULL,
            aeterm_raw TEXT NOT NULL,
            std_term TEXT,
            severity TEXT,
            is_serious TEXT,
            start_date_raw TEXT,
            date_precision TEXT NOT NULL,
            dispute_class TEXT NOT NULL,
            training_eligible TEXT NOT NULL
        );

CREATE TABLE ist_version_audit (
            audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
            ph_subject_id TEXT NOT NULL,
            column_name TEXT NOT NULL,
            v1_value TEXT,
            v2_value TEXT,
            dg_loc_v1 TEXT,
            dg_loc_v2 TEXT
        );

CREATE TABLE sd_check (
            sd_check_id TEXT PRIMARY KEY,
            dataset_id TEXT NOT NULL,
            export_standard TEXT NOT NULL,
            domain_code TEXT NOT NULL,
            total_rows INTEGER NOT NULL,
            exact_matched_rows INTEGER NOT NULL,
            qualifier_rows_checked INTEGER NOT NULL,
            null_std_num_preserved INTEGER NOT NULL,
            pass_status TEXT NOT NULL,
            export_file TEXT NOT NULL
        );
