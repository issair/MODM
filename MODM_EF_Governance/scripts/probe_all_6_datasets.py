"""
MODM E+F Dual-Domain Raw Dataset Empirical Profiler
Strictly read-only on data/raw/; extracts needed files to data/extracted/ for inspection.
Outputs:
  - output/dataset_profile_summary.json
  - output/dataset_profile_report.md
"""
from __future__ import annotations

import json
import os
import re
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd
import pyreadstat


BASE_DIR = Path(__file__).resolve().parent.parent
RAW_DIR = BASE_DIR / "data" / "raw"
EXT_DIR = BASE_DIR / "data" / "extracted"
OUT_DIR = BASE_DIR / "output"
EXT_DIR.mkdir(parents=True, exist_ok=True)
OUT_DIR.mkdir(parents=True, exist_ok=True)

QUAL_RE = re.compile(r"^\s*(<=|>=|<|>)\s*([0-9]+(?:\.[0-9]+)?)")
PARTIAL_DATE_RE = re.compile(r"^\d{4}(-\d{2})?$")


def read_xpt_safe(path: Path) -> tuple[pd.DataFrame, Any, str]:
    for enc in ("utf-8", "cp1252", "latin1"):
        try:
            df, meta = pyreadstat.read_xport(str(path), encoding=enc)
            return df, meta, enc
        except Exception:
            continue
    df, meta = pyreadstat.read_xport(str(path), encoding="latin1")
    return df, meta, "latin1"


def read_csv_safe(path: Path) -> tuple[pd.DataFrame, str]:
    for enc in ("utf-8-sig", "cp932", "latin1"):
        try:
            return pd.read_csv(path, low_memory=False, encoding=enc), enc
        except UnicodeDecodeError:
            continue
    return pd.read_csv(path, low_memory=False, encoding="latin1", encoding_errors="replace"), "latin1-replace"


def safe_extract(zip_path: Path, target_dir: Path, only_exts: tuple[str, ...] | None = None) -> list[Path]:
    target_dir.mkdir(parents=True, exist_ok=True)
    extracted: list[Path] = []
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            low = info.filename.lower()
            if only_exts and not low.endswith(only_exts):
                continue
            out_path = target_dir / Path(info.filename).name
            if not out_path.exists() or out_path.stat().st_size != info.file_size:
                with zf.open(info, "r") as src, open(out_path, "wb") as dst:
                    dst.write(src.read())
            extracted.append(out_path)
    return extracted


def probe_e1_phuse_pds() -> dict[str, Any]:
    e1_dir = RAW_DIR / "E1_PHUSE_PDS_SEND"
    xpts = sorted(e1_dir.glob("*.xpt"))
    domains: dict[str, Any] = {}
    highlights: dict[str, Any] = {}

    for xp in xpts:
        try:
            df, meta, _xenc = read_xpt_safe(xp)
            dom = xp.stem.upper()
            info: dict[str, Any] = {
                "rows": int(len(df)),
                "cols": int(len(df.columns)),
                "columns": list(df.columns),
            }
            if "STUDYID" in df.columns:
                info["unique_studies"] = [str(x) for x in df["STUDYID"].dropna().unique()[:10]]
            if "USUBJID" in df.columns:
                info["unique_subjects"] = int(df["USUBJID"].dropna().nunique())
            domains[dom] = info

            if dom == "MI":
                orres = df["MIORRES"].astype(str) if "MIORRES" in df.columns else pd.Series([], dtype=str)
                stresc = df["MISTRESC"].astype(str) if "MISTRESC" in df.columns else pd.Series([], dtype=str)
                sev_col = "MISEV" if "MISEV" in df.columns else None
                spec_col = "MISPEC" if "MISPEC" in df.columns else None
                adrenal_hits = df[
                    df.get("MISPEC", pd.Series("", index=df.index)).astype(str).str.contains("ADRENAL", case=False, na=False)
                    & df.get("MIORRES", pd.Series("", index=df.index)).astype(str).str.contains("Vacuolization", case=False, na=False)
                ]
                sample_rows = []
                for idx, row in adrenal_hits.head(3).iterrows():
                    sample_rows.append({
                        "row_index_1based": int(idx) + 1,
                        "USUBJID": str(row.get("USUBJID", "")),
                        "MISEQ": str(row.get("MISEQ", "")),
                        "MISPEC": str(row.get("MISPEC", "")),
                        "MIORRES": str(row.get("MIORRES", "")),
                        "MISTRESC": str(row.get("MISTRESC", "")),
                        "MISEV": str(row.get("MISEV", "")),
                    })
                highlights["MI"] = {
                    "rows": int(len(df)),
                    "unique_subjects": int(df["USUBJID"].nunique()) if "USUBJID" in df.columns else 0,
                    "unique_specimens": int(df[spec_col].nunique()) if spec_col else 0,
                    "orres_diff_from_stresc": int((orres.str.strip() != stresc.str.strip()).sum()),
                    "missing_severity_count": int(df[sev_col].isna().sum() + (df[sev_col].astype(str).str.strip() == "").sum()) if sev_col else None,
                    "severity_distribution": {str(k): int(v) for k, v in df[sev_col].value_counts(dropna=False).head(10).items()} if sev_col else {},
                    "whitepaper_5_7_adrenal_vacuolization_matches": int(len(adrenal_hits)),
                    "whitepaper_5_7_samples": sample_rows,
                }
            elif dom == "LB":
                lborres = df.get("LBORRES", pd.Series("", index=df.index)).fillna("").astype(str)
                q_mask = lborres.str.match(QUAL_RE)
                lbstresn_nonnull_on_q = int(df.loc[q_mask, "LBSTRESN"].notna().sum()) if "LBSTRESN" in df.columns else 0
                highlights["LB"] = {
                    "rows": int(len(df)),
                    "unique_tests": int(df["LBTESTCD"].nunique()) if "LBTESTCD" in df.columns else 0,
                    "qualifier_rows": int(q_mask.sum()),
                    "qualifier_with_nonnull_stresn": lbstresn_nonnull_on_q,
                    "qualifier_examples": df.loc[q_mask, [c for c in ["USUBJID", "LBTESTCD", "LBORRES", "LBORRESU", "LBSTRESC", "LBSTRESN"] if c in df.columns]].head(5).to_dict(orient="records"),
                }
        except Exception as exc:
            domains[xp.stem.upper()] = {"error": str(exc)}

    return {
        "dataset_id": "E1_PHUSE_PDS_SEND",
        "domain": "E_NONCLINICAL",
        "xpt_count": len(xpts),
        "domains": domains,
        "highlights": highlights,
    }


def probe_e2_open_tggates() -> dict[str, Any]:
    e2_raw = RAW_DIR / "E2_Open_TGGATES"
    e2_ext = EXT_DIR / "E2_Open_TGGATES"
    safe_extract(e2_raw / "open_tggates_pathology.zip", e2_ext)
    safe_extract(e2_raw / "open_tggates_pathological_image.zip", e2_ext)

    path_csv = next(e2_ext.glob("*pathology.csv"))
    img_csv = next(e2_ext.glob("*pathological_image.csv"))

    df_p, enc_p = read_csv_safe(path_csv)
    df_i, enc_i = read_csv_safe(img_csv)

    # Check common join columns & control flags
    common_cols = sorted(set(df_p.columns) & set(df_i.columns))
    dose_col = next((c for c in df_p.columns if "DOSE" in c.upper() and "LEVEL" in c.upper()), None)
    control_rows = int(df_p[dose_col].astype(str).str.contains("Control", case=False, na=False).sum()) if dose_col else None
    grade_col = next((c for c in df_p.columns if "GRADE" in c.upper()), None)
    organ_col = next((c for c in df_p.columns if "ORGAN" in c.upper()), None)
    exp_col = next((c for c in df_p.columns if "EXP_ID" in c.upper()), None)
    ind_col = next((c for c in df_p.columns if "INDIVIDUAL" in c.upper()), None)
    grp_col = next((c for c in df_p.columns if "GROUP_ID" in c.upper()), None)

    wsi_join_stats = {}
    join_keys = [c for c in [exp_col, grp_col, ind_col, organ_col] if c and c in df_i.columns]
    if join_keys:
        p_keys = df_p[join_keys].astype(str).agg("|".join, axis=1)
        i_keys = set(df_i[join_keys].astype(str).agg("|".join, axis=1))
        matched = int(p_keys.isin(i_keys).sum())
        wsi_join_stats = {
            "join_keys": join_keys,
            "pathology_rows_with_wsi_match": matched,
            "pathology_rows_missing_wsi": int(len(df_p) - matched),
            "has_slide_no_column_in_pathology": any("SLIDE" in c.upper() or "FILE" in c.upper() for c in df_p.columns),
            "has_slide_or_file_column_in_image": [c for c in df_i.columns if any(k in c.upper() for k in ("SLIDE", "FILE", "IMAGE", "URL", "ID"))],
        }

    return {
        "dataset_id": "E2_Open_TGGATES",
        "domain": "E_NONCLINICAL",
        "pathology_file": path_csv.name,
        "pathology_encoding": enc_p,
        "pathology_rows": int(len(df_p)),
        "pathology_columns": list(df_p.columns),
        "image_file": img_csv.name,
        "image_encoding": enc_i,
        "image_rows": int(len(df_i)),
        "image_columns": list(df_i.columns),
        "common_columns": common_cols,
        "unique_experiments": int(df_p[exp_col].nunique()) if exp_col else None,
        "unique_compounds": int(df_p["COMPOUND_NAME"].nunique()) if "COMPOUND_NAME" in df_p.columns else None,
        "control_rows_in_pathology": control_rows,
        "grade_distribution": {str(k): int(v) for k, v in df_p[grade_col].value_counts(dropna=False).head(10).items()} if grade_col else {},
        "organ_distribution": {str(k): int(v) for k, v in df_p[organ_col].value_counts(dropna=False).head(10).items()} if organ_col else {},
        "wsi_join_stats": wsi_join_stats,
    }


def probe_e3_ntp_cebs() -> dict[str, Any]:
    e3_raw = RAW_DIR / "E3_NTP_CEBS"
    out: dict[str, Any] = {"dataset_id": "E3_NTP_CEBS", "domain": "E_NONCLINICAL", "tables": {}}

    for csv_path in sorted(e3_raw.glob("*.csv")):
        df, _enc = read_csv_safe(csv_path)
        cols_low = {c.lower(): c for c in df.columns}
        orig_val_col = cols_low.get("original_value")
        orig_unit_col = cols_low.get("original_value_unit")
        std_unit_col = cols_low.get("standard_unit")
        rem_col = cols_low.get("standard_removal_reason") or cols_low.get("removal_reason")
        acc_col = cols_low.get("accession_number")
        subj_col = cols_low.get("subject_id")
        comp_col = cols_low.get("standard_test_compound_name")
        species_col = cols_low.get("standard_species")
        assay_ori = cols_low.get("assay_name_ori")
        assay_std = cols_low.get("standard_assay_name")

        qual_count = 0
        non_num_examples = []
        if orig_val_col:
            s = df[orig_val_col].fillna("").astype(str).str.strip()
            q_mask = s.str.match(QUAL_RE)
            qual_count = int(q_mask.sum())
            num_coerced = pd.to_numeric(s, errors="coerce")
            non_num = df.loc[(s != "") & num_coerced.isna(), [c for c in [acc_col, subj_col, assay_std, orig_val_col, orig_unit_col] if c]]
            non_num_examples = non_num.head(5).to_dict(orient="records")

        unit_mismatch = None
        if orig_unit_col and std_unit_col:
            ou = df[orig_unit_col].fillna("").astype(str).str.strip()
            su = df[std_unit_col].fillna("").astype(str).str.strip()
            unit_mismatch = int(((ou != "") & (su != "") & (ou != su)).sum())

        assay_rename = None
        if assay_ori and assay_std:
            ao = df[assay_ori].fillna("").astype(str).str.strip()
            ast = df[assay_std].fillna("").astype(str).str.strip()
            assay_rename = int(((ao != "") & (ast != "") & (ao != ast)).sum())

        out["tables"][csv_path.name] = {
            "rows": int(len(df)),
            "cols": int(len(df.columns)),
            "columns": list(df.columns),
            "unique_accessions": int(df[acc_col].nunique()) if acc_col else None,
            "unique_compounds": [str(x) for x in df[comp_col].dropna().unique()[:8]] if comp_col else [],
            "unique_subjects": int(df[subj_col].nunique()) if subj_col else None,
            "species_distribution": {str(k): int(v) for k, v in df[species_col].value_counts(dropna=False).items()} if species_col else {},
            "removal_reason_distribution": {str(k): int(v) for k, v in df[rem_col].value_counts(dropna=False).head(8).items()} if rem_col else {},
            "unit_conversion_rows": unit_mismatch,
            "assay_name_standardized_rows": assay_rename,
            "qualifier_rows": qual_count,
            "non_numeric_value_examples": non_num_examples,
        }
    return out


def probe_f1_cdiscpilot01() -> dict[str, Any]:
    f1_raw = RAW_DIR / "F1_PHUSE_CDISCPILOT01_SDTM"
    f1_ext = EXT_DIR / "F1_cdiscpilot_update2"
    safe_extract(f1_raw / "cdiscpilot_update2.zip", f1_ext, only_exts=(".xpt", ".xml"))

    domains: dict[str, Any] = {}
    lb_all_frames = []
    partial_dates: dict[str, int] = {}
    ae_stats: dict[str, Any] = {}
    sv_stats: dict[str, Any] = {}
    qs_stats: dict[str, Any] = {}

    for xp in sorted(f1_ext.glob("*.xpt")):
        df, _, _xenc = read_xpt_safe(xp)
        dom = xp.stem.upper()
        domains[dom] = {
            "rows": int(len(df)),
            "cols": int(len(df.columns)),
            "unique_subjects": int(df["USUBJID"].nunique()) if "USUBJID" in df.columns else None,
            "columns": list(df.columns),
        }
        # Scan all *DTC columns for ISO 8601 partial dates (YYYY or YYYY-MM)
        for col in df.columns:
            if col.upper().endswith("DTC"):
                s = df[col].fillna("").astype(str).str.strip()
                cnt = int(s.str.match(PARTIAL_DATE_RE).sum())
                if cnt > 0:
                    partial_dates[f"{dom}.{col}"] = cnt

        if dom in ("LB", "LBCH", "LBHE", "LBUR"):
            df["_SRC_FILE"] = xp.name
            lb_all_frames.append(df)
        elif dom == "AE":
            ae_stats = {
                "rows": int(len(df)),
                "unique_subjects": int(df["USUBJID"].nunique()) if "USUBJID" in df.columns else 0,
                "aeterm_diff_from_aedecod": int((df["AETERM"].astype(str).str.upper().str.strip() != df["AEDECOD"].astype(str).str.upper().str.strip()).sum()) if {"AETERM", "AEDECOD"} <= set(df.columns) else None,
                "aesev_distribution": {str(k): int(v) for k, v in df["AESEV"].value_counts(dropna=False).items()} if "AESEV" in df.columns else {},
                "aeser_distribution": {str(k): int(v) for k, v in df["AESER"].value_counts(dropna=False).items()} if "AESER" in df.columns else {},
                "missing_or_partial_aestdtc": int(df["AESTDTC"].fillna("").astype(str).str.strip().apply(lambda x: len(x) < 10).sum()) if "AESTDTC" in df.columns else None,
            }
        elif dom == "SV":
            vnum = pd.to_numeric(df.get("VISITNUM"), errors="coerce")
            unplanned = int(((vnum % 1 != 0) & vnum.notna()).sum() + df.get("VISIT", pd.Series("", index=df.index)).astype(str).str.contains("UNSCHED", case=False, na=False).sum())
            sv_stats = {
                "rows": int(len(df)),
                "unique_subjects": int(df["USUBJID"].nunique()) if "USUBJID" in df.columns else 0,
                "unscheduled_or_fractional_visitnum_rows": unplanned,
                "sample_visits": [str(x) for x in df["VISIT"].dropna().unique()[:12]] if "VISIT" in df.columns else [],
            }
        elif dom == "QS":
            orres_empty = int((df["QSORRES"].isna() | (df["QSORRES"].astype(str).str.strip() == "")).sum()) if "QSORRES" in df.columns else 0
            stresn_empty = int(df["QSSTRESN"].isna().sum()) if "QSSTRESN" in df.columns else 0
            qs_stats = {
                "rows": int(len(df)),
                "unique_subjects": int(df["USUBJID"].nunique()) if "USUBJID" in df.columns else 0,
                "missing_qsorres": orres_empty,
                "missing_qsstresn": stresn_empty,
                "qsstat_distribution": {str(k): int(v) for k, v in df["QSSTAT"].value_counts(dropna=False).items()} if "QSSTAT" in df.columns else {},
            }

    lb_stats: dict[str, Any] = {}
    if lb_all_frames:
        lb = pd.concat(lb_all_frames, ignore_index=True)
        orres = lb["LBORRES"].fillna("").astype(str).str.strip()
        stresc = lb["LBSTRESC"].fillna("").astype(str).str.strip()
        q_mask = orres.str.match(QUAL_RE) | stresc.str.match(QUAL_RE)
        gluc_lt40 = lb[
            (lb.get("LBTESTCD", pd.Series("", index=lb.index)).astype(str) == "GLUC")
            & (orres.str.contains("<40", na=False))
        ]
        lb_stats = {
            "total_lb_rows_combined": int(len(lb)),
            "unique_subjects": int(lb["USUBJID"].nunique()) if "USUBJID" in lb.columns else 0,
            "unique_tests": int(lb["LBTESTCD"].nunique()) if "LBTESTCD" in lb.columns else 0,
            "qualifier_rows": int(q_mask.sum()),
            "qualifier_rows_with_null_stresn": int(lb.loc[q_mask, "LBSTRESN"].isna().sum()) if "LBSTRESN" in lb.columns else 0,
            "qualifier_rows_with_nonnull_stresn": int(lb.loc[q_mask, "LBSTRESN"].notna().sum()) if "LBSTRESN" in lb.columns else 0,
            "qualifier_samples": lb.loc[q_mask, [c for c in ["_SRC_FILE", "USUBJID", "LBSEQ", "LBTESTCD", "LBORRES", "LBORRESU", "LBSTRESC", "LBSTRESU", "LBSTRESN"] if c in lb.columns]].head(8).to_dict(orient="records"),
            "whitepaper_5_8_gluc_lt40_matches": int(len(gluc_lt40)),
        }

    return {
        "dataset_id": "F1_PHUSE_CDISCPILOT01_SDTM",
        "domain": "F_CLINICAL",
        "xpt_count": len(domains),
        "domains": domains,
        "partial_dates_by_column": partial_dates,
        "lb_stats": lb_stats,
        "ae_stats": ae_stats,
        "sv_stats": sv_stats,
        "qs_stats": qs_stats,
    }


def probe_f2_ist_stroke() -> dict[str, Any]:
    f2_raw = RAW_DIR / "F2_IST_Stroke_RCT"
    f2_ext = EXT_DIR / "F2_IST_Stroke_RCT"
    f2_zip = f2_raw / "F2_IST_Stroke_RCT_csv.zip"
    if not f2_zip.exists():
        f2_zip = f2_raw / "DS_10283_124.zip"
    safe_extract(f2_zip, f2_ext, only_exts=(".csv",))

    orig_csv = next(f2_ext.glob("*supp1*.csv"))
    corr_csv = f2_ext / "IST_corrected.csv"
    var_csv = f2_ext / "IST_variables.csv"

    df_orig, _ = read_csv_safe(orig_csv)
    df_corr, _ = read_csv_safe(corr_csv)

    common_cols = [c for c in df_orig.columns if c in df_corr.columns]
    # Compare v1 vs v2 cell-by-cell on aligned rows
    diff_summary: dict[str, Any] = {}
    if len(df_orig) == len(df_corr):
        changed_cols: dict[str, int] = {}
        changed_row_mask = pd.Series(False, index=df_orig.index)
        for c in common_cols:
            s1 = df_orig[c].fillna("<NA>").astype(str).str.strip()
            s2 = df_corr[c].fillna("<NA>").astype(str).str.strip()
            m = s1 != s2
            cnt = int(m.sum())
            if cnt > 0:
                changed_cols[c] = cnt
                changed_row_mask |= m
        diff_summary = {
            "total_rows_changed_v1_to_v2": int(changed_row_mask.sum()),
            "changed_columns_count": len(changed_cols),
            "top_changed_columns": dict(sorted(changed_cols.items(), key=lambda kv: -kv[1])[:12]),
        }

    # Missing/Unknown/Cannot-assess codes
    c_codes = {c: int((df_corr[c].astype(str).str.strip() == "C").sum()) for c in common_cols if (df_corr[c].astype(str).str.strip() == "C").sum() > 0}
    u_codes = {c: int((df_corr[c].astype(str).str.strip() == "U").sum()) for c in common_cols if (df_corr[c].astype(str).str.strip() == "U").sum() > 0}

    return {
        "dataset_id": "F2_IST_Stroke_RCT",
        "domain": "F_CLINICAL",
        "orig_file": orig_csv.name,
        "orig_shape": [int(df_orig.shape[0]), int(df_orig.shape[1])],
        "corrected_file": corr_csv.name,
        "corrected_shape": [int(df_corr.shape[0]), int(df_corr.shape[1])],
        "has_variables_dict": var_csv.exists(),
        "sample_columns": list(df_corr.columns[:25]),
        "rxasp_distribution": {str(k): int(v) for k, v in df_corr["RXASP"].value_counts(dropna=False).items()} if "RXASP" in df_corr.columns else {},
        "rxhep_distribution": {str(k): int(v) for k, v in df_corr["RXHEP"].value_counts(dropna=False).items()} if "RXHEP" in df_corr.columns else {},
        "outcome_fdead_distribution": {str(k): int(v) for k, v in df_corr["FDEAD"].value_counts(dropna=False).items()} if "FDEAD" in df_corr.columns else {},
        "v1_vs_v2_correction_diff": diff_summary,
        "cannot_assess_C_code_columns_count": len(c_codes),
        "unknown_U_code_columns_count": len(u_codes),
        "top_C_code_columns": dict(sorted(c_codes.items(), key=lambda kv: -kv[1])[:6]),
        "top_U_code_columns": dict(sorted(u_codes.items(), key=lambda kv: -kv[1])[:6]),
    }


def probe_f3_mimic_iv_demo() -> dict[str, Any]:
    f3_raw = RAW_DIR / "F3_MIMIC_IV_Demo"
    f3_ext = EXT_DIR / "F3_MIMIC_IV_Demo"
    safe_extract(f3_raw / "mimic-iv-clinical-database-demo-2.2.zip", f3_ext, only_exts=(".csv.gz", ".csv"))

    tables: dict[str, Any] = {}
    key_files = ["patients.csv.gz", "admissions.csv.gz", "labevents.csv.gz", "d_labitems.csv.gz", "prescriptions.csv.gz", "diagnoses_icd.csv.gz"]
    for kf in key_files:
        p = f3_ext / kf
        if p.exists():
            df = pd.read_csv(p, low_memory=False)
            tables[kf] = {
                "rows": int(len(df)),
                "cols": int(len(df.columns)),
                "columns": list(df.columns),
            }

    lab_stats: dict[str, Any] = {}
    lab_p = f3_ext / "labevents.csv.gz"
    dlab_p = f3_ext / "d_labitems.csv.gz"
    if lab_p.exists():
        lab = pd.read_csv(lab_p, low_memory=False)
        dlab = pd.read_csv(dlab_p, low_memory=False) if dlab_p.exists() else None
        if dlab is not None and "itemid" in lab.columns:
            lab = lab.merge(dlab[["itemid", "label", "fluid", "category"]], on="itemid", how="left")
        val_s = lab["value"].fillna("").astype(str).str.strip()
        q_mask = val_s.str.match(QUAL_RE)
        q_df = lab.loc[q_mask]
        lab_stats = {
            "total_labevents": int(len(lab)),
            "unique_patients": int(lab["subject_id"].nunique()),
            "unique_items": int(lab["itemid"].nunique()),
            "qualifier_rows": int(q_mask.sum()),
            "qualifier_with_null_valuenum": int(q_df["valuenum"].isna().sum()),
            "qualifier_with_nonnull_valuenum_VIOLATING_F_R01": int(q_df["valuenum"].notna().sum()),
            "missing_valueuom_rows": int(lab["valueuom"].isna().sum()),
            "missing_ref_range_rows": int((lab["ref_range_lower"].isna() & lab["ref_range_upper"].isna()).sum()),
            "abnormal_flag_rows": int((lab["flag"].fillna("").astype(str).str.lower() == "abnormal").sum()),
            "qualifier_samples": q_df[[c for c in ["subject_id", "labevent_id", "label", "value", "valuenum", "valueuom", "ref_range_lower", "ref_range_upper", "flag", "comments"] if c in q_df.columns]].head(8).to_dict(orient="records"),
        }

    return {
        "dataset_id": "F3_MIMIC_IV_Demo",
        "domain": "F_CLINICAL",
        "extracted_files_count": len(list(f3_ext.glob("*"))),
        "key_tables": tables,
        "labevents_stats": lab_stats,
    }


def write_markdown_report(summary: dict[str, Any], out_md: Path) -> None:
    lines = [
        "# MODM E+F 双域 6 套真实数据集实证探查报告",
        "",
        "> 自动生成自 `scripts/probe_all_6_datasets.py`（所有数字均为磁盘原文件实测值，零估算）。",
        "",
        "## 一、6 套数据集总览",
        "",
        "| 编号 | 数据集 | 域 | 核心体量与实测亮点 |",
        "| :--- | :--- | :---: | :--- |",
    ]
    e1 = summary["E1_PHUSE_PDS_SEND"]
    e2 = summary["E2_Open_TGGATES"]
    e3 = summary["E3_NTP_CEBS"]
    f1 = summary["F1_PHUSE_CDISCPILOT01_SDTM"]
    f2 = summary["F2_IST_Stroke_RCT"]
    f3 = summary["F3_MIMIC_IV_Demo"]

    mi = e1["highlights"].get("MI", {})
    e1_lb = e1["highlights"].get("LB", {})
    lines.append(
        f"| `E1` | PHUSE `PDS` (SEND) | E 非临床 | {e1['xpt_count']} 张 XPT；`MI` 病理 {mi.get('rows', 0)} 行 / {mi.get('unique_subjects', 0)} 动物；白皮书 5.7 肾上腺空泡匹配 {mi.get('whitepaper_5_7_adrenal_vacuolization_matches', 0)} 条；`LB` 界限符 {e1_lb.get('qualifier_rows', 0)} 条 |"
    )
    wsi = e2.get("wsi_join_stats", {})
    lines.append(
        f"| `E2` | Open TG-GATEs | E 非临床 | 病理 {e2['pathology_rows']} 行 / {e2['unique_experiments']} 研究 / {e2['unique_compounds']} 化合物；WSI 图像 {e2['image_rows']} 行；缺图病理行 {wsi.get('pathology_rows_missing_wsi', 'N/A')}；对照组 {e2['control_rows_in_pathology']} 行 |"
    )
    cc = e3["tables"].get("ntp_cebs_clin_chem_iad_sample.csv", {})
    ow = e3["tables"].get("ntp_cebs_organ_weight_iad_sample.csv", {})
    lines.append(
        f"| `E3` | 美国 NIH NTP/CEBS | E 非临床 | 临床化学 {cc.get('rows', 0)} 行（单位换算 {cc.get('unit_conversion_rows', 0)} 条 / 术语标准化 {cc.get('assay_name_standardized_rows', 0)} 条）+ 器官重 {ow.get('rows', 0)} 行；原生含 `REMOVAL_REASON` 转归 |"
    )
    flb = f1.get("lb_stats", {})
    fae = f1.get("ae_stats", {})
    lines.append(
        f"| `F1` | PHUSE `CDISCPILOT01` (SDTM) | F 临床 | {f1['xpt_count']} 张 XPT；检验合计 {flb.get('total_lb_rows_combined', 0)} 行（界限符 {flb.get('qualifier_rows', 0)} 条，白皮书 5.8 `GLUC <40` 匹配 {flb.get('whitepaper_5_8_gluc_lt40_matches', 0)} 条）；AE {fae.get('rows', 0)} 行；部分日期列 {len(f1.get('partial_dates_by_column', {}))} 个 |"
    )
    diff = f2.get("v1_vs_v2_correction_diff", {})
    lines.append(
        f"| `F2` | IST 国际卒中 III 期 RCT | F 临床 | {f2['corrected_shape'][0]} 例真实患者 × {f2['corrected_shape'][1]} 列；**v1→v2 真实更正涉及 {diff.get('total_rows_changed_v1_to_v2', 0)} 行 / {diff.get('changed_columns_count', 0)} 列**；含大量 `C`(无法评估)/`U`(未知) 缺失编码 |"
    )
    mlab = f3.get("labevents_stats", {})
    lines.append(
        f"| `F3` | MIT MIMIC-IV Demo v2.2 | F 临床 | 100 例真实住院患者；`labevents` {mlab.get('total_labevents', 0)} 行；**界限符 {mlab.get('qualifier_rows', 0)} 条（其中 {mlab.get('qualifier_with_nonnull_valuenum_VIOLATING_F_R01', 0)} 条源库竟填了 `valuenum`，直接触发 `F-R01` 红线拦截！）**；缺参考范围 {mlab.get('missing_ref_range_rows', 0)} 行 |"
    )

    lines += [
        "",
        "## 二、白皮书样例与关键红线实证摘录",
        "",
        "### 1. E1 PHUSE PDS (`MI` 病理白皮书 5.7 节核验)",
        "```json",
        json.dumps(mi, ensure_ascii=False, indent=2),
        "```",
        "",
        "### 2. F1 CDISCPILOT01 (`LB` 检验界限符 & 部分日期核验)",
        "```json",
        json.dumps({"lb_stats": flb, "partial_dates": f1.get("partial_dates_by_column"), "ae_stats": fae, "sv_stats": f1.get("sv_stats"), "qs_stats": f1.get("qs_stats")}, ensure_ascii=False, indent=2),
        "```",
        "",
        "### 3. F2 IST 国际卒中真实 RCT (v1 原始版 → v2 修订版真实差异)",
        "```json",
        json.dumps(f2, ensure_ascii=False, indent=2),
        "```",
        "",
        "### 4. F3 MIMIC-IV Demo (`labevents` 真实界限符与 `F-R01` 违规实测)",
        "```json",
        json.dumps(mlab, ensure_ascii=False, indent=2),
        "```",
    ]
    out_md.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    print("Probing E1 PHUSE PDS SEND...")
    e1 = probe_e1_phuse_pds()
    print("Probing E2 Open TG-GATEs...")
    e2 = probe_e2_open_tggates()
    print("Probing E3 NTP CEBS...")
    e3 = probe_e3_ntp_cebs()
    print("Probing F1 PHUSE CDISCPILOT01 SDTM...")
    f1 = probe_f1_cdiscpilot01()
    print("Probing F2 IST Stroke RCT...")
    f2 = probe_f2_ist_stroke()
    print("Probing F3 MIMIC-IV Demo...")
    f3 = probe_f3_mimic_iv_demo()

    summary = {
        "E1_PHUSE_PDS_SEND": e1,
        "E2_Open_TGGATES": e2,
        "E3_NTP_CEBS": e3,
        "F1_PHUSE_CDISCPILOT01_SDTM": f1,
        "F2_IST_Stroke_RCT": f2,
        "F3_MIMIC_IV_Demo": f3,
    }
    json_out = OUT_DIR / "dataset_profile_summary.json"
    md_out = OUT_DIR / "dataset_profile_report.md"
    json_out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    write_markdown_report(summary, md_out)
    print(f"DONE! Wrote {json_out} and {md_out}")


if __name__ == "__main__":
    if not (RAW_DIR / "E1_PHUSE_PDS_SEND" / "mi.xpt").exists():
        raise SystemExit(
            "[提示] 检测到数据集尚未解压！请先运行: python scripts/unpack_datasets.py"
        )
    main()
