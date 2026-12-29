"""One-click dataset unpacker for modm-ef-governance.

Unpacks the 6 public biomedical dataset archives from `data/archives/` into
the local gitignored `data/raw/` and `data/extracted/` folders, then verifies
that all required input files exist.
"""

from __future__ import annotations

import shutil
import sys
import zipfile
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ARCHIVES_DIR = BASE_DIR / "data" / "archives"
RAW_DIR = BASE_DIR / "data" / "raw"
EXT_DIR = BASE_DIR / "data" / "extracted"


def safe_extract(zip_path: Path, dest_dir: Path, flatten: bool = False) -> int:
    dest_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(zip_path, "r") as zf:
        for info in zf.infolist():
            if info.is_dir():
                continue
            member_name = info.filename
            if flatten:
                out_path = dest_dir / Path(member_name).name
            else:
                # Guard against zip slip
                rel = Path(member_name)
                if rel.is_absolute() or ".." in rel.parts:
                    continue
                out_path = dest_dir / rel
            out_path.parent.mkdir(parents=True, exist_ok=True)
            with zf.open(info, "r") as src, open(out_path, "wb") as dst:
                shutil.copyfileobj(src, dst)
            count += 1
    return count


def main() -> int:
    if not ARCHIVES_DIR.exists():
        print(f"[ERROR] Archive directory not found: {ARCHIVES_DIR}")
        return 1

    print("=" * 68)
    print("MODM E+F Governance — Dataset Unpacker")
    print("=" * 68)

    # 1. E1: PHUSE PDS SEND (28 files -> data/raw/E1_PHUSE_PDS_SEND/)
    e1_zip = ARCHIVES_DIR / "E1_PHUSE_PDS_SEND.zip"
    n = safe_extract(e1_zip, RAW_DIR / "E1_PHUSE_PDS_SEND", flatten=True)
    print(f"[1/6] E1_PHUSE_PDS_SEND        -> extracted {n} files to data/raw/E1_PHUSE_PDS_SEND/")

    # 2. E2: Open TG-GATEs (keep raw zips + extract CSVs to data/extracted/E2_Open_TGGATES/)
    e2_raw = RAW_DIR / "E2_Open_TGGATES"
    e2_ext = EXT_DIR / "E2_Open_TGGATES"
    e2_raw.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ARCHIVES_DIR / "E2_open_tggates_pathology.zip", e2_raw / "open_tggates_pathology.zip")
    shutil.copy2(ARCHIVES_DIR / "E2_open_tggates_pathological_image.zip", e2_raw / "open_tggates_pathological_image.zip")
    n1 = safe_extract(e2_raw / "open_tggates_pathology.zip", e2_ext, flatten=True)
    n2 = safe_extract(e2_raw / "open_tggates_pathological_image.zip", e2_ext, flatten=True)
    print(f"[2/6] E2_Open_TGGATES          -> extracted {n1 + n2} CSVs to data/extracted/E2_Open_TGGATES/")

    # 3. E3: NIH NTP/CEBS (2 CSVs -> data/raw/E3_NTP_CEBS/)
    e3_zip = ARCHIVES_DIR / "E3_NTP_CEBS.zip"
    n = safe_extract(e3_zip, RAW_DIR / "E3_NTP_CEBS", flatten=True)
    print(f"[3/6] E3_NTP_CEBS              -> extracted {n} CSVs to data/raw/E3_NTP_CEBS/")

    # 4. F1: PHUSE CDISCPILOT01 SDTM (keep raw zip + extract XPTs to data/extracted/F1_cdiscpilot_update2/)
    f1_raw = RAW_DIR / "F1_PHUSE_CDISCPILOT01_SDTM"
    f1_ext = EXT_DIR / "F1_cdiscpilot_update2"
    f1_raw.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ARCHIVES_DIR / "F1_cdiscpilot_update2.zip", f1_raw / "cdiscpilot_update2.zip")
    n = safe_extract(f1_raw / "cdiscpilot_update2.zip", f1_ext, flatten=True)
    print(f"[4/6] F1_PHUSE_CDISCPILOT01    -> extracted {n} files to data/extracted/F1_cdiscpilot_update2/")

    # 5. F2: IST Stroke RCT (keep raw zip + extract CSVs to data/extracted/F2_IST_Stroke_RCT/)
    f2_raw = RAW_DIR / "F2_IST_Stroke_RCT"
    f2_ext = EXT_DIR / "F2_IST_Stroke_RCT"
    f2_raw.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ARCHIVES_DIR / "F2_IST_Stroke_RCT_csv.zip", f2_raw / "F2_IST_Stroke_RCT_csv.zip")
    n = safe_extract(f2_raw / "F2_IST_Stroke_RCT_csv.zip", f2_ext, flatten=True)
    print(f"[5/6] F2_IST_Stroke_RCT        -> extracted {n} files to data/extracted/F2_IST_Stroke_RCT/")

    # 6. F3: MIT MIMIC-IV Demo v2.2 (keep raw zip + extract csv.gz to data/extracted/F3_MIMIC_IV_Demo/)
    f3_raw = RAW_DIR / "F3_MIMIC_IV_Demo"
    f3_ext = EXT_DIR / "F3_MIMIC_IV_Demo"
    f3_raw.mkdir(parents=True, exist_ok=True)
    shutil.copy2(
        ARCHIVES_DIR / "F3_mimic-iv-clinical-database-demo-2.2.zip",
        f3_raw / "mimic-iv-clinical-database-demo-2.2.zip",
    )
    n = safe_extract(f3_raw / "mimic-iv-clinical-database-demo-2.2.zip", f3_ext, flatten=True)
    print(f"[6/6] F3_MIMIC_IV_Demo         -> extracted {n} files to data/extracted/F3_MIMIC_IV_Demo/")

    # Quick completeness verification
    required = [
        RAW_DIR / "E1_PHUSE_PDS_SEND" / "mi.xpt",
        EXT_DIR / "E2_Open_TGGATES" / "open_tggates_pathology.csv",
        EXT_DIR / "E2_Open_TGGATES" / "open_tggates_pathological_image.csv",
        RAW_DIR / "E3_NTP_CEBS" / "ntp_cebs_clin_chem_iad_sample.csv",
        RAW_DIR / "E3_NTP_CEBS" / "ntp_cebs_organ_weight_iad_sample.csv",
        EXT_DIR / "F1_cdiscpilot_update2" / "lbch.xpt",
        EXT_DIR / "F2_IST_Stroke_RCT" / "IST_corrected.csv",
        EXT_DIR / "F3_MIMIC_IV_Demo" / "labevents.csv.gz",
    ]
    missing = [str(p.relative_to(BASE_DIR)) for p in required if not p.exists()]
    print("-" * 68)
    if missing:
        print("[FAIL] Missing expected files after unpack:", missing)
        return 1
    print("[OK] All 6 datasets unpacked and verified! Ready to run:")
    print("     1. python scripts/probe_all_6_datasets.py")
    print("     2. python pipeline/run_modm_ef_pipeline.py")
    print("     3. python pipeline/build_workbench_html.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
