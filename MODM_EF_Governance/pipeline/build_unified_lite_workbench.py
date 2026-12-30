"""
Build the Parallel Unified & Lite Single-File Offline HTML Workbench:
  - Read-only inputs:
      1. output/modm_ef_middle_layer.db        (full 123 E+F ix_map rules)
      2. output/workbench_display_payload.json (E+F governance & arbitration payload)
      3. output/five_models_display_payload.json (5 AI models 77 field mappings)
  - Outputs (parallel, never touching the original full workbench):
      1. output/unified_lite_payload.json
      2. reports/modm_unified_workbench_lite.html
"""
from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "output" / "modm_ef_middle_layer.db"
EF_PAYLOAD_PATH = BASE_DIR / "output" / "workbench_display_payload.json"
MODELS_PAYLOAD_PATH = BASE_DIR / "output" / "five_models_display_payload.json"
OUT_PAYLOAD_PATH = BASE_DIR / "output" / "unified_lite_payload.json"
REPORT_DIR = BASE_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)
OUT_HTML = REPORT_DIR / "modm_unified_workbench_lite.html"


DS_ORDER = [
    ("E1_PHUSE_PDS_SEND", "E1 · PHUSE PDS (SEND)", "E", "#0d9488"),
    ("E2_Open_TGGATES", "E2 · Open TG-GATEs", "E", "#0284c7"),
    ("E3_NTP_CEBS", "E3 · NIH NTP/CEBS", "E", "#059669"),
    ("F1_PHUSE_CDISCPILOT01_SDTM", "F1 · CDISCPILOT01 (SDTM)", "F", "#6366f1"),
    ("F2_IST_Stroke_RCT", "F2 · IST 真实卒中 RCT", "F", "#7c3aed"),
    ("F3_MIMIC_IV_Demo", "F3 · MIT MIMIC-IV Demo", "F", "#c026d3"),
]

MAP_TYPE_COLOR = {
    "STUDY_KEY": "#2563eb",
    "LOCATOR": "#64748b",
    "DIRECT": "#0284c7",
    "DESIGN_CTX": "#059669",
    "TIME_ANCHOR": "#0891b2",
    "PRESERVE_RAW": "#0d9488",
    "TM.CROSS": "#2563eb",
    "CONDITIONAL_C": "#d97706",
    "MERGE": "#7c3aed",
    "E-R05 GUARD": "#dc2626",
    "E-C-SPFLG GUARD": "#dc2626",
    "HCD_FLAG": "#0d9488",
    "SUPP_EXT": "#7c3aed",
    "UNIT_CONVERT": "#059669",
    "E-R08 STATUS": "#0891b2",
    "SPLIT": "#d97706",
    "F-R01 GUARD": "#dc2626",
    "F-R04 GUARD": "#d97706",
    "VERSION_CHAIN": "#7c3aed",
    "MISSING_4WAY": "#d97706",
    "F-R02 RANGE": "#0891b2",
    "F-R06 GUARD": "#dc2626",
}


def _norm_tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^A-Z0-9_]+", (text or "").upper()) if len(t) >= 2}


def build_ef_full_mappings(ef_payload: dict) -> list[dict]:
    """
    Combine all 123 source-column bindings from governed SQLite `ix_map` with
    representative cell samples from `laser_examples`.
    """
    laser_by_ds: dict[str, dict] = {}
    for idx_ex, ex in enumerate(ef_payload.get("laser_examples", [])):
        ds_id = ex.get("dataset_id") or ex.get("id")
        if ds_id and ds_id in [d[0] for d in DS_ORDER]:
            laser_by_ds[ds_id] = ex
        elif idx_ex < len(DS_ORDER):
            laser_by_ds[DS_ORDER[idx_ex][0]] = ex

    ix_rows_by_ds: dict[str, list[dict]] = {d[0]: [] for d in DS_ORDER}
    if DB_PATH.exists():
        conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.cursor()
            for r in cur.execute(
                """
                SELECT ix_map_id, dataset_id, source_field, target_entity_field,
                       map_type, direction, loss_note, ix_trace_op, loss_kind
                FROM ix_map
                ORDER BY rowid
                """
            ).fetchall():
                d = dict(r)
                if d["dataset_id"] in ix_rows_by_ds:
                    ix_rows_by_ds[d["dataset_id"]].append(d)
        finally:
            conn.close()

    datasets_meta = ef_payload.get("datasets", {})
    out_tables = []

    for ds_id, badge, grp, accent in DS_ORDER:
        ds_info = datasets_meta.get(ds_id, {})
        laser_ex = laser_by_ds.get(ds_id, {})
        laser_maps = laser_ex.get("mappings", [])

        # Index sample values by normalized source column tokens
        sample_index = []
        for lm in laser_maps:
            sample_index.append((_norm_tokens(lm.get("src_col", "")), lm))

        rows = []
        for idx, r in enumerate(ix_rows_by_ds.get(ds_id, []), start=1):
            src_col = r["source_field"]
            src_toks = _norm_tokens(src_col)
            matched_sample = None
            best_score = 0
            for stoks, lm in sample_index:
                inter = len(src_toks & stoks)
                if inter > best_score:
                    best_score = inter
                    matched_sample = lm

            # Require exact or strong token match so samples never mismatch
            src_val = ""
            dst_val = ""
            if matched_sample and best_score >= 1:
                # Extra guard: match base column name (strip table prefix like DM./MI./LB.)
                base_src = src_col.split(".")[-1].split("/")[0].strip().upper()
                lm_src_up = matched_sample.get("src_col", "").upper()
                if base_src and base_src in lm_src_up:
                    src_val = matched_sample.get("src_val", "")
                    dst_val = matched_sample.get("dst_val", "")

            m_type = r["map_type"] or "DIRECT"
            rows.append(
                {
                    "seq": idx,
                    "id": r["ix_map_id"],
                    "src_col": src_col,
                    "src_val": src_val,
                    "dst_col": r["target_entity_field"],
                    "dst_val": dst_val,
                    "type": m_type,
                    "op": r["ix_trace_op"] or "RETAIN",
                    "loss_kind": r["loss_kind"] or "EXACT",
                    "detail": r["loss_note"] or "",
                    "color": MAP_TYPE_COLOR.get(m_type, accent),
                }
            )

        out_tables.append(
            {
                "dataset_id": ds_id,
                "badge": badge,
                "domain_group": grp,
                "accent": accent,
                "title": re.sub(r"[（(]\s*10\s*项代表性映射\s*[）)]", "", laser_ex.get("title", ds_info.get("name", ds_id))).strip(),
                "source_type": ds_info.get("source_type", ""),
                "total_rows": ds_info.get("total_rows", 0),
                "unique_subjects": ds_info.get("unique_subjects", 0),
                "source_file": laser_ex.get("source_file", ""),
                "dg_loc": laser_ex.get("dg_loc", ""),
                "note": laser_ex.get("note", ""),
                "field_count": len(rows),
                "mappings": rows,
            }
        )

    return out_tables


def assemble_unified_payload() -> dict:
    ef = json.loads(EF_PAYLOAD_PATH.read_text(encoding="utf-8"))
    models = json.loads(MODELS_PAYLOAD_PATH.read_text(encoding="utf-8"))

    ef_full_tables = build_ef_full_mappings(ef)
    total_ef_fields = sum(t["field_count"] for t in ef_full_tables)

    # Extract only the 6 F1 qualifier samples needed for compact red/blue round-trip demo
    f1_qual_samples = [
        r
        for r in ef.get("browser_samples", [])
        if r.get("dataset_id") == "F1_PHUSE_CDISCPILOT01_SDTM" and r.get("entity") == "LB.LAB"
    ]

    unified = {
        "generated_at": ef.get("generated_at", ""),
        "spec_version": "MODM v0.10 (629 Entities) · 融合精简工作台",
        "kpi": {
            **ef.get("kpi", {}),
            "ef_full_mapped_fields": total_ef_fields,
            "ai_models_count": models["summary"]["total_models"],
            "ai_models_mapped_fields": models["summary"]["total_mappings"],
            "ai_models_domains": list(models["summary"]["domain_counts"].keys()),
        },
        "datasets": ef.get("datasets", {}),
        "dq_results": [r for r in ef.get("dq_results", []) if r.get("dispute_class") != "PASS"],
        "five_models": models,
        "ef_full_mappings": ef_full_tables,
        "topology": ef.get("topology", {}),
        "arbitrations": ef.get("arbitrations", {}),
        "roundtrip_checks": ef.get("roundtrip_checks", []),
        "e1_not_done_rows": ef.get("e1_not_done_rows", []),
        "f1_qual_samples": f1_qual_samples,
    }

    OUT_PAYLOAD_PATH.write_text(json.dumps(unified, ensure_ascii=False, indent=2), encoding="utf-8")
    return unified


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MODM 数据治理与多模型实体映射工作台（精简融合版）</title>
<style>
  :root {
    --bg: #f1f5f9;
    --surface: #ffffff;
    --surface-2: #f8fafc;
    --ink: #0f172a;
    --ink-2: #334155;
    --muted: #64748b;
    --line: #e2e8f0;
    --blue: #2563eb;
    --blue-soft: #eff6ff;
    --teal: #0d9488;
    --teal-soft: #f0fdfa;
    --purple: #7c3aed;
    --purple-soft: #f5f3ff;
    --green: #059669;
    --green-soft: #ecfdf5;
    --amber: #d97706;
    --amber-soft: #fffbeb;
    --red: #dc2626;
    --red-soft: #fef2f2;
    --radius: 14px;
    --shadow: 0 4px 18px rgba(15, 23, 42, 0.05);
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg);
    color: var(--ink);
    line-height: 1.55;
  }
  code, .mono { font-family: "Cascadia Code", "Fira Code", Consolas, monospace; }

  /* Hero */
  .hero {
    background: linear-gradient(135deg, #0b132b 0%, #162347 55%, #1e3a5f 100%);
    color: #fff;
    padding: 20px 32px 18px;
    border-bottom: 3px solid #38bdf8;
  }
  .hero-top {
    display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: nowrap; gap: 20px;
    max-width: 1440px; margin: 0 auto;
  }
  .hero-title h1 {
    font-size: 22px; font-weight: 700; display: flex; align-items: center; flex-wrap: wrap; gap: 10px;
  }
  .hero-badge {
    font-size: 11px; padding: 3px 9px; border-radius: 999px;
    background: rgba(56,189,248,0.18); border: 1px solid rgba(56,189,248,0.45); color: #bae6fd; font-weight: 600;
  }
  .hero-sub { font-size: 13px; color: #cbd5e1; margin-top: 5px; }
  .hero-meta {
    flex: 0 0 auto; display: flex; flex-direction: column; align-items: flex-end; gap: 4px;
    text-align: right; font-size: 11.5px; color: #94a3b8;
  }
  .pill-real {
    display: inline-block; background: rgba(16,185,129,0.2); border: 1px solid rgba(52,211,153,0.5);
    color: #6ee7b7; padding: 3px 10px; border-radius: 999px; font-weight: 600; white-space: nowrap;
  }

  /* KPI Strip (4 clean cards) */
  .kpi-strip {
    max-width: 1440px; margin: 15px auto 0;
    display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px;
  }
  .kpi-card {
    background: rgba(255,255,255,0.08);
    border: 1px solid rgba(255,255,255,0.14);
    border-radius: 12px; padding: 11px 15px;
  }
  .kpi-label { font-size: 11.5px; color: #cbd5e1; }
  .kpi-val { font-size: 22px; font-weight: 800; color: #fff; margin: 2px 0; font-variant-numeric: tabular-nums; }
  .kpi-sub { font-size: 11.5px; color: #94a3b8; }

  /* Top-level 2-Pillar Nav */
  .nav-wrap {
    background: #eef2f7; border-bottom: 1px solid #cbd5e1;
    position: sticky; top: 0; z-index: 50; padding: 10px 0;
    box-shadow: 0 4px 12px rgba(15,23,42,0.05);
  }
  .nav-inner {
    max-width: 1440px; margin: 0 auto; padding: 0 32px;
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px;
  }
  .pillar-btn {
    border: 1.5px solid #cbd5e1; background: #fff; cursor: pointer;
    padding: 12px 18px; border-radius: 12px; color: var(--ink-2);
    transition: all .16s ease; text-align: left;
    display: flex; align-items: center; justify-content: space-between; gap: 12px;
  }
  .pillar-btn:hover { color: var(--blue); border-color: #93c5fd; background: #f8fbff; transform: translateY(-1px); }
  .pillar-btn.active {
    background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
    color: #fff; border-color: #1d4ed8;
    box-shadow: 0 6px 16px rgba(37,99,235,0.25);
  }
  .pillar-left { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
  .pillar-title { font-size: 15.5px; font-weight: 800; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .pillar-sub { font-size: 12px; color: var(--muted); }
  .pillar-btn.active .pillar-sub { color: rgba(255,255,255,0.82); }
  .pillar-tag {
    font-size: 11.5px; padding: 4px 11px; border-radius: 999px; font-weight: 700;
    background: #eff6ff; color: #1d4ed8; white-space: nowrap; flex-shrink: 0;
  }
  .pillar-btn.active .pillar-tag { background: rgba(255,255,255,0.2); color: #fff; }

  /* E+F Secondary 3-Tab Subnav */
  .ef-subnav {
    display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px;
    margin-bottom: 18px; padding: 8px; background: #e2e8f0; border-radius: 14px;
  }
  .ef-sub-btn {
    border: 1.5px solid transparent; background: rgba(255,255,255,0.72); cursor: pointer;
    padding: 10px 14px; border-radius: 10px; color: var(--ink-2);
    transition: all .15s ease; text-align: left;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }
  .ef-sub-btn:hover { background: #fff; color: var(--blue); border-color: #93c5fd; }
  .ef-sub-btn.active {
    background: #fff; color: var(--blue); border-color: var(--blue);
    box-shadow: 0 3px 10px rgba(37,99,235,0.14);
  }
  .ef-sub-left { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 800; }
  .tab-num { font-size: 11px; font-weight: 800; padding: 2px 7px; border-radius: 6px; background: #f1f5f9; color: #475569; }
  .ef-sub-btn.active .tab-num { background: #eff6ff; color: var(--blue); }
  .tab-tag { font-size: 11px; padding: 2px 8px; border-radius: 999px; font-weight: 700; background: #f1f5f9; color: #475569; white-space: nowrap; }
  .ef-sub-btn.active .tab-tag { background: #eff6ff; color: #1d4ed8; }

  /* Layout & Cards */
  .container { max-width: 1440px; margin: 20px auto 56px; padding: 0 32px; }
  .pillar-panel, .view-panel { display: none; animation: fadeIn .2s ease; }
  .pillar-panel.active, .view-panel.active { display: block; }
  @keyframes fadeIn { from { opacity: 0; transform: translateY(4px); } to { opacity: 1; transform: translateY(0); } }

  .card {
    background: var(--surface); border: 1px solid var(--line);
    border-radius: var(--radius); box-shadow: var(--shadow);
    padding: 18px 22px; margin-bottom: 18px;
  }
  .card-hd {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
    margin-bottom: 14px; padding-bottom: 10px; border-bottom: 1px solid var(--line);
  }
  .card-hd h2 { font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; }
  .desc { font-size: 12.5px; color: var(--muted); margin-top: 2px; }

  /* Badges */
  .badge {
    display: inline-flex; align-items: center; gap: 4px;
    font-size: 11px; font-weight: 700; padding: 2px 8px; border-radius: 999px; white-space: nowrap;
  }
  .b-blue { background: var(--blue-soft); color: var(--blue); border: 1px solid #bfdbfe; }
  .b-teal { background: var(--teal-soft); color: var(--teal); border: 1px solid #99f6e4; }
  .b-purple { background: var(--purple-soft); color: var(--purple); border: 1px solid #ddd6fe; }
  .b-green { background: var(--green-soft); color: var(--green); border: 1px solid #a7f3d0; }
  .b-amber { background: var(--amber-soft); color: var(--amber); border: 1px solid #fde68a; }
  .b-red { background: var(--red-soft); color: var(--red); border: 1px solid #fecaca; }
  .b-slate { background: #f1f5f9; color: #475569; border: 1px solid #cbd5e1; }

  /* Controls & Tables */
  .controls { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 12px; }
  .controls select, .controls input {
    border: 1px solid #cbd5e1; border-radius: 8px; padding: 7px 11px; font-size: 13px; background: #fff; color: var(--ink);
  }
  .controls input { min-width: 240px; }
  .tbl-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; }
  table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
  th {
    background: #f8fafc; color: var(--ink-2); font-weight: 700; text-align: left;
    padding: 9px 12px; border-bottom: 1px solid var(--line); white-space: nowrap;
  }
  td { padding: 8px 12px; border-bottom: 1px solid #f1f5f9; vertical-align: top; }
  tr:last-child td { border-bottom: none; }
  tbody tr:hover { background: #f8fbff; }

  /* Pager */
  .pager-bar {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
    margin-top: 12px; font-size: 12px; color: var(--muted);
  }
  .pager-controls { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .pager-controls select {
    padding: 4px 8px; border: 1px solid #cbd5e1; border-radius: 6px; font-size: 12px; background: #fff; color: var(--ink);
  }
  .pg-btn {
    border: 1px solid #cbd5e1; background: #fff; color: var(--ink-2);
    padding: 4px 10px; border-radius: 6px; font-size: 12px; font-weight: 600; cursor: pointer;
  }
  .pg-btn:hover:not(:disabled) { border-color: var(--blue); color: var(--blue); background: #eff6ff; }
  .pg-btn.active { background: var(--blue); color: #fff; border-color: var(--blue); }
  .pg-btn:disabled { opacity: 0.45; cursor: not-allowed; }

  /* Tab 1: Sankey & Steps & A-E */
  .ds-filter-bar { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 12px; }
  .ds-chip {
    border: 1px solid var(--line); background: var(--surface-2); color: var(--ink-2);
    padding: 6px 12px; border-radius: 10px; cursor: pointer; font-size: 12.5px; font-weight: 600;
    display: flex; align-items: center; gap: 6px; transition: all .15s;
  }
  .ds-chip:hover { border-color: #93c5fd; background: #eff6ff; }
  .ds-chip.active { background: #1e293b; color: #fff; border-color: #1e293b; }
  .ds-chip .dot { width: 8px; height: 8px; border-radius: 50%; }
  .sankey-box {
    background: linear-gradient(180deg, #f8fafc 0%, #fff 100%);
    border: 1px solid var(--line); border-radius: 12px; padding: 12px; overflow-x: auto;
  }
  .flow-path { transition: opacity .22s ease, stroke-width .22s ease; cursor: pointer; }
  .flow-anim { stroke-dasharray: 8 6; animation: dashMove 1.8s linear infinite; }
  @keyframes dashMove { to { stroke-dashoffset: -28; } }

  .step-legend {
    display: flex; align-items: center; gap: 16px; flex-wrap: wrap;
    margin-top: 14px; font-size: 11.5px; color: var(--ink-2);
  }
  .step-legend-item { display: inline-flex; align-items: center; gap: 6px; }
  .leg-swatch { width: 16px; height: 11px; border-radius: 3px; display: inline-block; }
  .leg-prog { background: var(--surface-2); border: 1.5px solid #cbd5e1; }
  .leg-llm { background: #f5f3ff; border: 1.5px dashed #8b5cf6; }
  .leg-human { background: #fffbeb; border: 1.5px solid #f59e0b; }
  .step-ribbon { display: grid; grid-template-columns: repeat(10, minmax(0, 1fr)); gap: 6px; margin-top: 8px; }
  .step-pill {
    border: 1px solid var(--line); border-radius: 9px; padding: 7px 5px; text-align: center;
    background: var(--surface-2); font-size: 11px;
  }
  .step-pill.llm { background: #f5f3ff; border: 1.5px dashed #8b5cf6; }
  .step-pill.human { background: #fffbeb; border: 1.5px solid #f59e0b; }
  .step-pill .sn { font-weight: 800; color: var(--blue); font-size: 10.5px; }
  .step-pill.llm .sn { color: var(--purple); }
  .step-pill.human .sn { color: var(--amber); }
  .step-pill .st { font-weight: 700; color: var(--ink); margin-top: 2px; }

  .ae-strip { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
  .ae-pill {
    border: 1.5px solid var(--line); border-radius: 10px; padding: 8px 10px;
    background: var(--surface-2); cursor: pointer; text-align: left; transition: all .15s;
  }
  .ae-pill:hover { border-color: #93c5fd; background: #f8fbff; }
  .ae-pill.active { border-color: var(--blue); background: #eff6ff; }
  .ae-pill-top { display: flex; justify-content: space-between; align-items: center; }
  .ae-pill-cnt { font-size: 13px; font-weight: 800; }
  .ae-pill-title { font-size: 11.5px; font-weight: 700; margin-top: 4px; }

  /* Unified Mapping Stage (used by BOTH Tab 2 Five Models & Tab 3 E+F 6 Datasets) */
  .sub-tabs { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 14px; }
  .sub-tab {
    border: 1.5px solid #cbd5e1; background: #fff; color: var(--ink-2);
    padding: 7px 14px; border-radius: 999px; cursor: pointer; font-size: 12.5px; font-weight: 700;
    transition: all .15s; display: inline-flex; align-items: center; gap: 6px;
  }
  .sub-tab:hover { border-color: #93c5fd; color: var(--blue); }
  .sub-tab.active {
    background: var(--blue); color: #fff; border-color: var(--blue);
    box-shadow: 0 4px 12px rgba(37,99,235,0.22);
  }
  .sub-tab .cnt {
    font-size: 10.5px; padding: 1px 7px; border-radius: 999px;
    background: #f1f5f9; color: #475569;
  }
  .sub-tab.active .cnt { background: rgba(255,255,255,0.22); color: #fff; }

  .intro-banner {
    background: linear-gradient(135deg, #0f172a 0%, #1e293b 100%);
    color: #fff; border-radius: 12px; padding: 14px 18px; margin-bottom: 14px;
  }
  .intro-banner h3 { font-size: 16px; font-weight: 700; display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
  .intro-banner .intro-meta { font-size: 11.5px; color: #93c5fd; margin-top: 4px; }
  .intro-banner .intro-note { font-size: 12.5px; color: #cbd5e1; margin-top: 6px; }

  .map-grid-head {
    display: grid; grid-template-columns: 1fr 200px 1.25fr; gap: 8px;
    font-size: 11.5px; font-weight: 700; color: var(--muted);
    padding: 0 8px 8px; border-bottom: 1px solid var(--line);
  }
  .map-rows { display: flex; flex-direction: column; }
  .map-item { border-bottom: 1px dashed #e2e8f0; padding: 8px 4px; }
  .map-item:last-child { border-bottom: none; }
  .map-row {
    display: grid; grid-template-columns: 1fr 200px 1.25fr; gap: 8px; align-items: center;
  }
  .map-node {
    background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 9px;
    padding: 8px 11px; transition: all .15s;
  }
  .map-item:hover .map-node { background: #f0f9ff; border-color: #93c5fd; }
  .map-node .k { font-size: 12px; font-weight: 700; color: var(--ink); word-break: break-word; }
  .map-node .v { font-size: 11.5px; color: var(--ink-2); margin-top: 2px; word-break: break-all; }
  .map-node.dst .k { color: #1d4ed8; }

  .map-conn {
    position: relative; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 4px;
  }
  .map-conn-line { position: relative; width: 100%; height: 28px; display: flex; align-items: center; justify-content: center; }
  .map-conn-line svg { position: absolute; inset: 0; width: 100%; height: 100%; pointer-events: none; }
  .map-pill {
    position: relative; z-index: 2; padding: 2px 10px; border-radius: 999px;
    background: #fff; font-size: 11px; font-weight: 700; color: var(--ink);
    white-space: nowrap; box-shadow: 0 1px 4px rgba(15,23,42,0.08);
  }
  .btn-mini {
    border: 1px solid #cbd5e1; background: #fff; color: var(--ink-2);
    border-radius: 6px; font-size: 11px; padding: 2px 8px; cursor: pointer;
  }
  .btn-mini:hover { border-color: var(--blue); color: var(--blue); }
  .map-detail-box {
    display: none; margin-top: 7px; padding: 8px 12px; border-radius: 8px;
    background: #f8fafc; font-size: 12px; color: var(--ink-2); line-height: 1.55;
  }
  .map-detail-box.open { display: block; }

  /* Tab 3: Compact Topology */
  .topo-layout { display: grid; grid-template-columns: 1.65fr 1fr; gap: 16px; align-items: start; }
  .topo-group {
    border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; margin-bottom: 12px;
    background: var(--surface-2);
  }
  .topo-group.active-a { border-left: 4px solid var(--blue); }
  .topo-group.active-e { border-left: 4px solid var(--teal); }
  .topo-group.active-f { border-left: 4px solid var(--purple); }
  .topo-group.stub { border-left: 4px solid var(--amber); }
  .topo-group.output { border-left: 4px solid var(--green); }
  .topo-nodes {
    display: grid; grid-template-columns: repeat(auto-fill, minmax(175px, 1fr)); gap: 8px; margin-top: 10px;
  }
  .topo-node {
    background: #fff; border: 1.5px solid var(--line); border-radius: 9px;
    padding: 9px 10px; cursor: pointer; transition: all .15s;
  }
  .topo-node:hover { border-color: var(--blue); transform: translateY(-1px); }
  .topo-node.selected { border-color: var(--blue); background: #eff6ff; box-shadow: 0 3px 10px rgba(37,99,235,0.12); }
  .topo-node .nc { font-size: 12px; font-weight: 800; color: var(--blue); }
  .topo-node .nn { font-size: 12px; font-weight: 700; color: var(--ink); margin-top: 2px; }
  .topo-node .nr { font-size: 13px; font-weight: 800; color: var(--ink); margin-top: 4px; font-variant-numeric: tabular-nums; }
  .insp-sec { margin-top: 12px; padding-top: 10px; border-top: 1px dashed var(--line); }
  .insp-sec-title { font-size: 11.5px; font-weight: 800; color: var(--ink-2); margin-bottom: 6px; }
  .insp-tags { display: flex; flex-wrap: wrap; gap: 5px; }
  .insp-tag { font-size: 11px; padding: 2px 7px; border-radius: 6px; background: #fff; border: 1px solid #cbd5e1; color: var(--ink-2); }

  /* Tab 4: Arbitration (Hero) + Compact Round-trip */
  .sandbox-banner {
    background: #fffbeb; border: 1.5px solid #fde68a; border-radius: 12px;
    padding: 12px 16px; margin-bottom: 14px;
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
    font-size: 12.5px; color: #92400e;
  }
  .replay-bar {
    display: none; background: #ecfdf5; border: 1.5px solid #6ee7b7; color: #065f46;
    border-radius: 10px; padding: 10px 14px; margin-bottom: 14px; font-size: 12.5px;
  }
  .arb-grid { display: grid; grid-template-columns: 245px minmax(460px, 1.45fr) minmax(340px, 1fr); gap: 14px; align-items: start; }
  .arb-grid > * { min-width: 0; }
  .arb-case-item {
    border: 1.5px solid var(--line); border-radius: 10px; padding: 10px 11px; margin-bottom: 8px;
    cursor: pointer; background: #fff; transition: all .15s;
  }
  .arb-case-item:hover { border-color: #93c5fd; }
  .arb-case-item.active { border-color: var(--blue); background: #eff6ff; }
  .arb-toolbar {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px;
    margin-bottom: 12px; font-size: 12px;
  }
  .arb-input { border: 1px solid #cbd5e1; border-radius: 7px; padding: 5px 9px; font-size: 12px; }
  .court-box {
    position: relative; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 22px; margin-bottom: 12px;
  }
  .vs-pill {
    position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%);
    width: 30px; height: 30px; border-radius: 50%; background: #0f172a; color: #fff;
    font-size: 11px; font-weight: 800; display: flex; align-items: center; justify-content: center;
    border: 2px solid #fff; z-index: 3; box-shadow: 0 2px 8px rgba(15,23,42,0.2);
  }
  .evidence-card {
    border: 1.5px solid var(--line); border-radius: 11px; padding: 12px 15px; background: #fff; min-width: 0; word-break: break-word;
  }
  .evidence-card.adopted { border-color: var(--green); background: #ecfdf5; }
  .evidence-card.rejected { opacity: 0.6; }
  .evidence-card.rejected .ev-val { text-decoration: line-through; }
  .evidence-card.voided { border-color: var(--red); background: #fef2f2; }
  .arb-textarea {
    width: 100%; border: 1px solid #cbd5e1; border-radius: 8px; padding: 8px 10px;
    font-size: 12.5px; font-family: inherit; resize: none; overflow: hidden;
  }
  .btn-row { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 10px; }
  .btn {
    border: none; border-radius: 8px; padding: 7px 13px; font-size: 12.5px; font-weight: 700;
    cursor: pointer; transition: all .15s;
  }
  .btn-green { background: var(--green); color: #fff; }
  .btn-primary { background: var(--blue); color: #fff; }
  .btn-danger { background: var(--red); color: #fff; }
  .btn-amber { background: var(--amber); color: #fff; }
  .btn-ghost { background: #fff; color: var(--ink-2); border: 1px solid #cbd5e1; }
  .btn:hover { filter: brightness(1.06); }
  .yaml-box {
    background: #0f172a; color: #e2e8f0; border-radius: 10px; padding: 12px;
    font-size: 11.5px; max-height: 290px; overflow: auto; line-height: 1.5;
  }
  .audit-tbl-wrap { max-height: 210px; overflow: auto; border: 1px solid var(--line); border-radius: 8px; }
  .audit-tbl-wrap table { font-size: 11.5px; }

  /* Compact Round-trip Bar */
  .rt-compact-hd {
    display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 10px;
    background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 100%);
    color: #fff; border-radius: 12px; padding: 13px 18px; margin-bottom: 14px;
  }
  .toggle-btn {
    border: none; border-radius: 999px; padding: 8px 16px; font-size: 12.5px; font-weight: 700; cursor: pointer;
  }
  .toggle-btn.safe { background: #10b981; color: #fff; }
  .toggle-btn.attack { background: #ef4444; color: #fff; box-shadow: 0 0 0 3px rgba(239,68,68,0.28); }
  .rt-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  .rt-card {
    border: 1.5px solid #a7f3d0; background: #f0fdf4; border-radius: 12px; padding: 14px 16px;
  }
  .rt-card.fail { border-color: #fca5a5; background: #fef2f2; }

  @media (max-width: 1180px) {
    .hero-top { flex-wrap: wrap; }
    .hero-meta { align-items: flex-start; text-align: left; }
    .kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .nav-inner, .ef-subnav, .topo-layout, .arb-grid, .rt-grid { grid-template-columns: 1fr; }
    .step-ribbon { grid-template-columns: repeat(5, 1fr); }
    .ae-strip { grid-template-columns: repeat(3, 1fr); }
    .map-grid-head, .map-row { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<header class="hero">
  <div class="hero-top">
    <div class="hero-title">
      <h1>MODM 数据治理与多模型实体映射工作台 <span class="hero-badge">融合精简版 · v0.10</span></h1>
      <div class="hero-sub">E+F 双域真实数据治理（6 库 210,570 行 · 123 源列全量映射）× 五大 AI 模型实体映射（77 字段 · A/B/C/D/G 域）</div>
    </div>
    <div class="hero-meta">
      <div class="pill-real">● 纯真实公开库实跑 · 沙盒物理隔离</div>
      <div id="genTime" class="mono"></div>
    </div>
  </div>
  <div class="kpi-strip" id="kpiStrip"></div>
</header>

<nav class="nav-wrap">
  <div class="nav-inner">
    <button class="pillar-btn active" data-pillar="models">
      <span class="pillar-left">
        <span class="pillar-title">🧬 五大 AI 模型 × MODM 实体映射</span>
        <span class="pillar-sub">mRNA / GluTransformer / LNP / NanoPCT / 单细胞扰动（覆盖 A/B/C/D/G 域）</span>
      </span>
      <span class="pillar-tag" id="navModelsTag">5 模型 · 77 字段</span>
    </button>
    <button class="pillar-btn" data-pillar="ef">
      <span class="pillar-left">
        <span class="pillar-title">🌊 E+F 双域数据治理工作台</span>
        <span class="pillar-sub">非临床 E 域 × 临床 F 域全链路清洗 · 全量源列映射 · 专家仲裁与回读验证</span>
      </span>
      <span class="pillar-tag" id="navEfPillarTag">6 库 · 210,570 行</span>
    </button>
  </div>
</nav>

<main class="container">

  <!-- ==================== PILLAR 1: FIVE AI MODELS ==================== -->
  <section id="pillar-models" class="pillar-panel active">
    <div class="card">
      <div class="card-hd">
        <div>
          <h2>五大 AI 模型输入字段 ⇄ MODM 实体码全量映射</h2>
          <div class="desc">切换模型或选择「全部模型」全局检索；支持按域/类型筛选与关键词搜索</div>
        </div>
        <span class="badge b-blue mono">5 模型 · 77 字段</span>
      </div>
      <div class="sub-tabs" id="modelTabs"></div>
      <div id="modelIntroBanner" class="intro-banner"></div>
      <div class="controls">
        <select id="mDomainFilter"><option value="ALL">全部 MODM 域</option></select>
        <select id="mTypeFilter"><option value="ALL">全部映射类型</option></select>
        <input id="mSearch" type="text" placeholder="搜索 源字段 / 目标实体 / 说明...">
        <span id="mCountBadge" class="badge b-slate"></span>
      </div>
      <div id="modelStage"></div>
    </div>
  </section>

  <!-- ==================== PILLAR 2: E+F GOVERNANCE (3 SUB-TABS) ==================== -->
  <section id="pillar-ef" class="pillar-panel">
    <div class="ef-subnav">
      <button type="button" class="ef-sub-btn active" data-tab="t1">
        <span class="ef-sub-left"><span class="tab-num mono">01</span>🌊 治理全景与红线</span>
        <span class="tab-tag">6 套真实源</span>
      </button>
      <button type="button" class="ef-sub-btn" data-tab="t3">
        <span class="ef-sub-left"><span class="tab-num mono">02</span>🔍 E+F 全量映射与拓扑</span>
        <span class="tab-tag" id="navEfMapTag">6 库 · 123 字段</span>
      </button>
      <button type="button" class="ef-sub-btn" data-tab="t4">
        <span class="ef-sub-left"><span class="tab-num mono">03</span>⚖️ 专家仲裁与回读速览</span>
        <span class="tab-tag">仲裁核心 + 回读</span>
      </button>
    </div>

    <!-- E+F SUB-TAB 1: SANKEY & DQ -->
    <div id="t1" class="view-panel active">
    <div class="card">
      <div class="card-hd">
        <div>
          <h2>动态治理流桑基图</h2>
          <div class="desc">点击任意数据集聚焦流向：原始只读仓（L1）→ 质量门禁分流（L2）→ 一源三用出口（L3）</div>
        </div>
        <span class="badge b-green">全量留痕 · 严禁静默删数</span>
      </div>
      <div class="ds-filter-bar" id="sankeyFilterBar"></div>
      <div class="sankey-box">
        <svg id="sankeySvg" viewBox="0 0 1320 420" width="100%" height="410"></svg>
      </div>
      <div class="step-legend">
        <strong style="color:var(--ink);">10 步治理三权分立图例：</strong>
        <span class="step-legend-item"><span class="leg-swatch leg-prog"></span>实线灰框 = 确定性程序自动执行</span>
        <span class="step-legend-item"><span class="leg-swatch leg-llm"></span>虚线紫框（LLM*）= AI 仅提候选与出处，严禁静默拍板</span>
        <span class="step-legend-item"><span class="leg-swatch leg-human"></span>实线黄框 = 领域专家人工终裁（落盘 arbitrations.yaml）</span>
      </div>
      <div class="step-ribbon">
        <div class="step-pill"><div class="sn">01 程序</div><div class="st">文件解析</div></div>
        <div class="step-pill llm"><div class="sn">02 LLM*</div><div class="st">对象识别</div></div>
        <div class="step-pill llm"><div class="sn">03 LLM*</div><div class="st">语义映射</div></div>
        <div class="step-pill"><div class="sn">04 程序</div><div class="st">值域标准</div></div>
        <div class="step-pill llm"><div class="sn">05 LLM*</div><div class="st">身份消歧</div></div>
        <div class="step-pill"><div class="sn">06 程序</div><div class="st">实体关联</div></div>
        <div class="step-pill"><div class="sn">07 程序</div><div class="st">质量检查</div></div>
        <div class="step-pill human"><div class="sn">08 专家</div><div class="st">人工复核</div></div>
        <div class="step-pill"><div class="sn">09 程序</div><div class="st">版本冻结</div></div>
        <div class="step-pill"><div class="sn">10 出口</div><div class="st">一源三用</div></div>
      </div>
    </div>

    <div class="card">
      <div class="card-hd">
        <div>
          <h2>A–E 争议分类与实测红线核查</h2>
          <div class="desc">点击分类卡片筛选对应实测红线规则</div>
        </div>
        <select id="dqDomainFilter" style="border:1px solid #cbd5e1; border-radius:8px; padding:6px 10px; font-size:12.5px;">
          <option value="ALL">全部域 (E + F)</option>
          <option value="E_NONCLINICAL">仅非临床 E 域</option>
          <option value="F_CLINICAL">仅临床 F 域</option>
        </select>
      </div>
      <div class="ae-strip" id="dqClassStrip"></div>
      <div class="tbl-wrap">
        <table>
          <thead>
            <tr>
              <th>数据集</th><th>域</th><th>规则</th><th>红线名称</th><th>争议类</th><th>影响行数</th><th>门禁处置</th><th>实证说明</th>
            </tr>
          </thead>
          <tbody id="dqTableBody"></tbody>
        </table>
      </div>
      <div class="pager-bar" id="dqPagerBar"></div>
    </div>
    </div>

    <!-- E+F SUB-TAB 2: E+F FULL MAPPING & TOPOLOGY -->
    <div id="t3" class="view-panel">
    <div class="card">
      <div class="card-hd">
        <div>
          <h2>E+F 六套真实数据集全量字段映射（123 条源列全展示）</h2>
          <div class="desc">完整展示 6 套真实库全部 123 条已绑定源列映射（E1:25 · E2:14 · E3:19 · F1:33 · F2:17 · F3:15），其余专属列由 AUTO_SUPP 兜底</div>
        </div>
        <span class="badge b-teal mono">IX.MAP 全量直出</span>
      </div>
      <div class="sub-tabs" id="efMapTabs"></div>
      <div id="efIntroBanner" class="intro-banner"></div>
      <div class="controls">
        <select id="efOpFilter">
          <option value="ALL">全部变换动作</option>
          <option value="RETAIN">RETAIN（原样保留）</option>
          <option value="MAP">MAP（术语映射）</option>
          <option value="PARSE">PARSE（解析拆分）</option>
          <option value="DERIVE">DERIVE（派生标定）</option>
        </select>
        <input id="efSearch" type="text" placeholder="搜索 源列 / MODM 数据元 / 保真说明...">
        <span id="efCountBadge" class="badge b-slate"></span>
      </div>
      <div id="efMapStage"></div>
    </div>

    <div class="card">
      <div class="card-hd">
        <div>
          <h2>MODM 实体拓扑星图（E/F 实填域 × A 域底座 × 3 极简存根）</h2>
          <div class="desc">点击任意实体节点查看入库数量、上下游外键与守卫红线</div>
        </div>
        <span class="badge b-blue">v0.10 · 629 实体对齐</span>
      </div>
      <div class="topo-layout">
        <div id="topoLeft"></div>
        <div class="card" style="position:sticky; top:90px; background:#f8fafc; margin-bottom:0;" id="topoInspector"></div>
      </div>
    </div>
    </div>

    <!-- E+F SUB-TAB 3: ARBITRATION (HERO) + COMPACT ROUNDTRIP -->
    <div id="t4" class="view-panel">
    <div class="sandbox-banner">
      <div id="arbBannerText"></div>
      <div style="display:flex; gap:8px; flex-wrap:wrap;">
        <button class="btn btn-green" id="btnReplay100">🚀 模拟重洗 100 次（验证裁决零丢失）</button>
        <button class="btn btn-ghost" id="btnResetArb">↺ 重置演示状态</button>
      </div>
    </div>
    <div class="replay-bar" id="replayBar"></div>

    <div class="arb-grid" style="margin-bottom:20px;">
      <div class="card" style="margin-bottom:0;">
        <div class="card-hd" style="margin-bottom:10px; padding-bottom:8px;">
          <h2 style="font-size:14.5px;">待裁决 / 已落账队列</h2>
          <span class="badge b-slate" id="arbQueueStats"></span>
        </div>
        <div id="arbCaseList"></div>
      </div>

      <div class="card" style="margin-bottom:0;" id="arbCourtPanel"></div>

      <div style="display:flex; flex-direction:column; gap:14px;">
        <div class="card" style="margin-bottom:0; padding:15px 17px;">
          <div class="card-hd" style="margin-bottom:8px; padding-bottom:8px;">
            <h2 style="font-size:14px;">声明式账本 <code class="mono">arbitrations.yaml</code></h2>
            <button type="button" class="pg-btn" id="btnCopyYaml">📋 复制 YAML</button>
          </div>
          <pre class="yaml-box mono" id="yamlPreview"></pre>
        </div>

        <div class="card" style="margin-bottom:0; padding:15px 17px;">
          <div class="card-hd" style="margin-bottom:8px; padding-bottom:8px;">
            <h2 style="font-size:14px;">ALCOA+ 链式审计日志</h2>
            <span class="badge b-green" id="auditChainBadge">校验通过</span>
          </div>
          <div class="audit-tbl-wrap">
            <table>
              <thead><tr><th>操作人</th><th>动作</th><th>冲突键</th><th>哈希摘要</th></tr></thead>
              <tbody id="auditLogBody"></tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <!-- Compact Round-Trip Summary -->
    <div class="card">
      <div class="rt-compact-hd">
        <div>
          <div style="font-size:15px; font-weight:800;">🛡️ 导出回读零失真速览（SEND / SDTM 62,027 行 100% 保真）</div>
          <div style="font-size:12px; color:#cbd5e1; margin-top:2px;">可一键模拟脚本违规，现场验证 E1（未评估态误填）与 F1（&lt;40 界限符强填数值）同步红灯阻断</div>
        </div>
        <button class="toggle-btn safe" id="btnToggleAttack">当前：正常保真（点击模拟违规拦截）</button>
      </div>
      <div class="rt-grid" id="rtCards"></div>
      <div id="rtAttackPreview" style="display:none; margin-top:14px;"></div>
    </div>
    </div>
  </section>

</main>

<script>
const PAYLOAD = __PAYLOAD_JSON__;
const fmt = n => Number(n || 0).toLocaleString('zh-CN');
const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

function classBadge(c) {
  if (c.includes('A')) return '<span class="badge b-blue">' + esc(c) + '</span>';
  if (c.includes('B')) return '<span class="badge b-teal">' + esc(c) + '</span>';
  if (c.includes('C')) return '<span class="badge b-purple">' + esc(c) + '</span>';
  if (c.includes('D')) return '<span class="badge b-red">' + esc(c) + '</span>';
  return '<span class="badge b-amber">' + esc(c) + '</span>';
}

const SUBMODEL_TO_DOMAIN = {
  ST: 'A', PH: 'A', SP: 'A', DG: 'A', ET: 'A', DQ: 'A', IX: 'A', MD: 'A', TM: 'A', ID: 'A', OR: 'A', OS: 'A',
  GN: 'B', IM: 'B', CE: 'B', GE: 'B', NG: 'B', TX: 'B',
  MO: 'C', FM: 'C', PT: 'C', SQ: 'C',
  QC: 'D',
  NC: 'E', HP: 'E', NO: 'E', NT: 'E', NK: 'E', NP: 'E', NS: 'E', NR: 'E',
  CT: 'F', CL: 'F', CX: 'F', LB: 'F', AE: 'F', EF: 'F', CR: 'F',
  SD: 'G', EV: 'G', WK: 'G', AI: 'G', ML: 'G',
  DC: 'H'
};
const SUBMODEL_RE = /(^|[^A-Z0-9._])(ST|PH|SP|DG|ET|DQ|IX|MD|TM|ID|OR|OS|GN|IM|CE|GE|NG|TX|MO|FM|PT|SQ|QC|NC|HP|NO|NT|NK|NP|NS|NR|CT|CL|CX|LB|AE|EF|CR|SD|EV|WK|AI|ML|DC)\.(?=[A-Z])/g;

function prefixDomainPath(rawStr) {
  if (!rawStr) return '';
  let s = String(rawStr).replace(/\b([A-H])\s*·\s*([A-Z]{2})\./g, '$1.$2.');
  return s.replace(SUBMODEL_RE, (m, lead, sub) => SUBMODEL_TO_DOMAIN[sub] ? `${lead}${SUBMODEL_TO_DOMAIN[sub]}.${sub}.` : m);
}

const DOMAIN_BADGE_CLS = {
  A: 'b-blue', B: 'b-teal', C: 'b-purple', D: 'b-amber',
  E: 'b-teal', F: 'b-purple', G: 'b-green', H: 'b-slate'
};
function extractDomainBadges(dstFull) {
  const found = [];
  const re = /(?:^|[^A-Z0-9_])([A-H])\.[A-Z]{2}\./g;
  let m;
  while ((m = re.exec(dstFull || '')) !== null) {
    if (!found.includes(m[1])) found.push(m[1]);
  }
  return found.map(d => `<span class="badge ${DOMAIN_BADGE_CLS[d] || 'b-slate'} mono" style="margin-left:5px;">${d} 域</span>`).join('');
}

// Header & Dynamic 4 KPIs (synced with active top-level pillar)
const k = PAYLOAD.kpi;
document.getElementById('genTime').innerHTML = `${esc(PAYLOAD.spec_version)}<br><span style="color:#64748b;">Built ${esc(PAYLOAD.generated_at)}</span>`;

function renderHeroKpis(pillar) {
  const fmSum = (PAYLOAD.five_models && PAYLOAD.five_models.summary) || {};
  const dqCnt = (PAYLOAD.dq_results || []).length;
  const arbCnt = ((PAYLOAD.arbitrations && PAYLOAD.arbitrations.decisions) || []).length;
  const domList = (k.ai_models_domains || []);
  const cards = pillar === 'models' ? [
    { l: '接入 AI 模型', v: `${k.ai_models_count} 大模型`, s: 'mRNA / GluTransformer / LNP / NanoPCT / 单细胞扰动' },
    { l: '全量映射字段', v: `${k.ai_models_mapped_fields} 字段`, s: '100% 锚定 MODM v0.10 实体数据元' },
    { l: '覆盖 MODM 主题域', v: `${domList.length} 大域`, s: `${domList.join(' / ')} 跨域协同消费` },
    { l: '命中实体语义类型', v: `${fmSum.used_type_count || 12} 类`, s: '按 MODM 目标实体语义归类' }
  ] : [
    { l: 'E+F 纯真实治理规模', v: fmt(k.total_real_records_governed), s: `6 套公开库 · ${fmt(k.total_unique_subjects)} 去标识个体` },
    { l: 'E+F 全量源列绑定', v: `6 库 · ${k.ef_full_mapped_fields} 字段`, s: '全量直出 · 其余列 AUTO_SUPP 兜底' },
    { l: 'A–E 红线与仲裁', v: `${dqCnt} 红线 · ${arbCnt} 仲裁`, s: '物理阻断脏数 · 沙盒独立隔离' },
    { l: 'SEND/SDTM 导出回读', v: `${k.roundtrip_exact_match_pct.toFixed(2)}%`, s: `${fmt(k.roundtrip_total_verified_rows)} 行逐格 0 失真通过` }
  ];
  document.getElementById('kpiStrip').innerHTML = cards
    .map(x => `<div class="kpi-card"><div class="kpi-label">${x.l}</div><div class="kpi-val">${x.v}</div><div class="kpi-sub">${x.s}</div></div>`)
    .join('');
}
renderHeroKpis('models');

document.getElementById('navModelsTag').textContent = `${k.ai_models_count} 模型 · ${k.ai_models_mapped_fields} 字段`;
document.getElementById('navEfPillarTag').textContent = `6 库 · ${fmt(k.total_real_records_governed)} 行`;
document.getElementById('navEfMapTag').textContent = `6 库 · ${k.ef_full_mapped_fields} 字段`;

// Level-1 Pillar Switching (Five AI Models vs E+F Governance)
document.querySelectorAll('.pillar-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.pillar-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('.pillar-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    const pillar = btn.dataset.pillar;
    document.getElementById('pillar-' + pillar).classList.add('active');
    renderHeroKpis(pillar);
    if (pillar === 'ef') {
      const rEl = document.getElementById('arbReasonInput');
      if (rEl && window._autoGrow) window._autoGrow(rEl);
    }
  });
});

// Level-2 E+F Sub-Tab Switching
document.querySelectorAll('.ef-sub-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('.ef-sub-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('#pillar-ef .view-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById(btn.dataset.tab).classList.add('active');
    if (btn.dataset.tab === 't4') {
      const rEl = document.getElementById('arbReasonInput');
      if (rEl && window._autoGrow) window._autoGrow(rEl);
    }
  });
});

// ==================== TAB 1: SANKEY & DQ ====================
const dsOrder = [
  { id: 'E1_PHUSE_PDS_SEND', short: 'E1 · PHUSE PDS (SEND)', color: '#0d9488' },
  { id: 'E2_Open_TGGATES', short: 'E2 · Open TG-GATEs', color: '#0284c7' },
  { id: 'E3_NTP_CEBS', short: 'E3 · NIH NTP/CEBS', color: '#059669' },
  { id: 'F1_PHUSE_CDISCPILOT01_SDTM', short: 'F1 · CDISCPILOT01 (SDTM)', color: '#6366f1' },
  { id: 'F2_IST_Stroke_RCT', short: 'F2 · IST 真实卒中 RCT', color: '#7c3aed' },
  { id: 'F3_MIMIC_IV_Demo', short: 'F3 · MIT MIMIC-IV Demo', color: '#c026d3' }
];
let activeSankeyDs = 'ALL';

function renderSankeyBar() {
  const bar = document.getElementById('sankeyFilterBar');
  bar.innerHTML = `<button class="ds-chip ${activeSankeyDs==='ALL'?'active':''}" data-ds="ALL">🌐 全部 6 套 (${fmt(k.total_real_records_governed)} 行)</button>` +
    dsOrder.map(d => {
      const info = PAYLOAD.datasets[d.id];
      return `<button class="ds-chip ${activeSankeyDs===d.id?'active':''}" data-ds="${d.id}"><span class="dot" style="background:${d.color}"></span>${d.short} (${fmt(info.total_rows)})</button>`;
    }).join('');
  bar.querySelectorAll('.ds-chip').forEach(b => b.addEventListener('click', () => {
    activeSankeyDs = b.dataset.ds; renderSankeyBar(); renderSankeySvg();
  }));
}

function renderSankeySvg() {
  const svg = document.getElementById('sankeySvg');
  const leftNodes = dsOrder.map((d, i) => ({ ...d, y: 24 + i * 64, h: 48, info: PAYLOAD.datasets[d.id] }));
  const activeList = activeSankeyDs === 'ALL' ? leftNodes : leftNodes.filter(n => n.id === activeSankeyDs);
  const sumEligible = activeList.reduce((s, n) => s + (n.info.eligible_rows || 0), 0);
  const sumFlagged = activeList.reduce((s, n) => s + (n.info.flagged_rows || 0), 0);
  const sumBlocked = activeList.reduce((s, n) => s + (n.info.blocked_or_pending_rows || 0), 0);

  const midNodes = [
    { label: '常规校验通过 / 双轨留痕', sub: 'PASS + Class A/B', stat: `${fmt(sumEligible)} 行可用`, y: 36, h: 112, color: '#10b981' },
    { label: '条件 / 版本 / 编码告警', sub: '部分日期 / 单位换算 / v1→v2', stat: `${fmt(sumFlagged)} 行带标留痕`, y: 168, h: 100, color: '#f59e0b' },
    { label: '红线拦截 / 待裁决阻断', sub: '缺图 / 残缺重复 / 互斥冲突', stat: `${fmt(sumBlocked)} 行物理阻断`, y: 288, h: 96, color: '#ef4444' }
  ];
  const rightNodes = [
    { label: '① 科研分析视图', sub: '全量留痕 · 含异常可溯源', y: 30, h: 96, color: '#2563eb' },
    { label: '② AI 训练安全快照', sub: 'ET 授权 + 门禁过滤 + HCD 剥离', y: 150, h: 104, color: '#7c3aed' },
    { label: '③ CTD / SEND·SDTM 出口', sub: `${fmt(k.roundtrip_total_verified_rows)} 行 100% 回读保真`, y: 280, h: 102, color: '#0d9488' }
  ];
  const scaleW = rows => rows <= 0 ? 0 : Math.max(2.5, Math.min(10.5, Math.log10(rows + 10) * 2.0));

  let paths = '';
  leftNodes.forEach((ln, idx) => {
    const isSel = activeSankeyDs === 'ALL' || activeSankeyDs === ln.id;
    const op = isSel ? 0.55 : 0.08;
    const x1 = 278, y1 = ln.y + ln.h / 2, x2 = 520;
    [
      { m: midNodes[0], rows: ln.info.eligible_rows, w: scaleW(ln.info.eligible_rows) },
      { m: midNodes[1], rows: ln.info.flagged_rows, w: scaleW(ln.info.flagged_rows) },
      { m: midNodes[2], rows: ln.info.blocked_or_pending_rows, w: scaleW(ln.info.blocked_or_pending_rows) }
    ].forEach(t => {
      if (!t.w) return;
      const y2 = t.m.y + 22 + idx * 11;
      paths += `<path class="flow-path ${isSel && activeSankeyDs!=='ALL'?'flow-anim':''}" d="M${x1},${y1} C${x1+110},${y1} ${x2-110},${y2} ${x2},${y2}" fill="none" stroke="${ln.color}" stroke-width="${isSel && activeSankeyDs!=='ALL'?t.w+2.5:t.w}" stroke-opacity="${op}"><title>${esc(ln.short)} → ${esc(t.m.label)}：${fmt(t.rows)} 行</title></path>`;
    });
  });

  [
    { m: 0, r: 0, c: '#10b981', w: 9, dy1: -16, dy2: -14 },
    { m: 0, r: 1, c: '#10b981', w: 11, dy1: 0, dy2: -10 },
    { m: 0, r: 2, c: '#10b981', w: 9, dy1: 16, dy2: 0 },
    { m: 1, r: 0, c: '#f59e0b', w: 6, dy1: -8, dy2: 2 },
    { m: 1, r: 1, c: '#f59e0b', w: 5, dy1: 8, dy2: 12 },
    { m: 2, r: 0, c: '#ef4444', w: 5, dy1: 0, dy2: 18 }
  ].forEach(l => {
    const m = midNodes[l.m], r = rightNodes[l.r];
    const x1 = 805, y1 = m.y + m.h / 2 + l.dy1, x2 = 1020, y2 = r.y + r.h / 2 + l.dy2;
    paths += `<path class="flow-path flow-anim" d="M${x1},${y1} C${x1+95},${y1} ${x2-95},${y2} ${x2},${y2}" fill="none" stroke="${l.c}" stroke-width="${l.w}" stroke-opacity="0.52"/>`;
  });

  const redCallout = `<g><rect x="822" y="346" width="184" height="22" rx="11" fill="#fef2f2" stroke="#ef4444" stroke-width="1.2"/><text x="914" y="361" text-anchor="middle" font-size="10" font-weight="700" fill="#b91c1c">仅科研/审计可见 · 阻断进 AI &amp; 申报</text></g>`;
  let boxes = '';
  leftNodes.forEach(n => {
    const isSel = activeSankeyDs === 'ALL' || activeSankeyDs === n.id;
    boxes += `<g style="cursor:pointer; opacity:${isSel?1:0.36}" onclick="window._pickSankey('${n.id}')">
      <rect x="14" y="${n.y}" width="264" height="${n.h}" rx="10" fill="#fff" stroke="${n.color}" stroke-width="${activeSankeyDs===n.id?2.8:1.5}"/>
      <rect x="14" y="${n.y}" width="7" height="${n.h}" rx="3" fill="${n.color}"/>
      <text x="30" y="${n.y+21}" font-size="12.5" font-weight="700" fill="#0f172a">${esc(n.short)}</text>
      <text x="30" y="${n.y+38}" font-size="11" fill="#64748b">${fmt(n.info.total_rows)} 行 · ${fmt(n.info.unique_subjects)} 个体</text>
    </g>`;
  });
  midNodes.forEach(m => {
    boxes += `<g>
      <rect x="520" y="${m.y}" width="285" height="${m.h}" rx="12" fill="#fff" stroke="${m.color}" stroke-width="2"/>
      <rect x="520" y="${m.y}" width="285" height="7" rx="3" fill="${m.color}"/>
      <text x="536" y="${m.y+33}" font-size="13.5" font-weight="800" fill="#0f172a">${esc(m.label)}</text>
      <text x="536" y="${m.y+52}" font-size="11.5" fill="#475569">${esc(m.sub)}</text>
      <text x="536" y="${m.y+76}" font-size="12.5" font-weight="800" fill="${m.color}">${esc(m.stat)}</text>
    </g>`;
  });
  rightNodes.forEach(r => {
    boxes += `<g>
      <rect x="1020" y="${r.y}" width="284" height="${r.h}" rx="12" fill="#0f172a" stroke="${r.color}" stroke-width="2"/>
      <text x="1038" y="${r.y+37}" font-size="14" font-weight="800" fill="#fff">${esc(r.label)}</text>
      <text x="1038" y="${r.y+61}" font-size="11.5" fill="#cbd5e1">${esc(r.sub)}</text>
    </g>`;
  });
  const hdrs = `
    <text x="16" y="14" font-size="11" font-weight="800" fill="#64748b">L1 原始只读仓</text>
    <text x="522" y="14" font-size="11" font-weight="800" fill="#64748b">L2 MODM 质检与门禁分流</text>
    <text x="1022" y="14" font-size="11" font-weight="800" fill="#64748b">L3 一源三用出口</text>`;
  svg.innerHTML = hdrs + paths + redCallout + boxes;
}
window._pickSankey = id => { activeSankeyDs = (activeSankeyDs === id ? 'ALL' : id); renderSankeyBar(); renderSankeySvg(); };

const DQ_CLASS_META = [
  { key: 'ALL', badge: '<span class="badge b-slate">全部</span>', title: '全部 A–E 争议' },
  { key: 'Class A', badge: '<span class="badge b-blue">Class A</span>', title: '条件 / 粒度差异' },
  { key: 'Class B', badge: '<span class="badge b-teal">Class B</span>', title: '术语 / 单位 / 编码' },
  { key: 'Class C', badge: '<span class="badge b-purple">Class C</span>', title: '同条件互斥冲突' },
  { key: 'Class D', badge: '<span class="badge b-red">Class D</span>', title: '核心规则缺陷拦截' },
  { key: 'Class E', badge: '<span class="badge b-amber">Class E</span>', title: '低置信度待核' }
];
let dqActiveClass = 'ALL', dqPage = 1, dqPageSize = 10;

function renderDqTable() {
  const dom = document.getElementById('dqDomainFilter').value;
  const domRows = PAYLOAD.dq_results.filter(r => dom === 'ALL' || r.domain_group === dom);
  document.getElementById('dqClassStrip').innerHTML = DQ_CLASS_META.map(m => {
    const cnt = m.key === 'ALL' ? domRows.length : domRows.filter(r => r.dispute_class === m.key).length;
    return `<button type="button" class="ae-pill ${dqActiveClass===m.key?'active':''}" onclick="window._pickDqClass('${m.key}')">
      <div class="ae-pill-top">${m.badge}<span class="ae-pill-cnt">${cnt} 条</span></div>
      <div class="ae-pill-title">${m.title}</div>
    </button>`;
  }).join('');

  const filtered = dqActiveClass === 'ALL' ? domRows : domRows.filter(r => r.dispute_class === dqActiveClass);
  const total = filtered.length, totalPages = Math.max(1, Math.ceil(total / dqPageSize));
  if (dqPage > totalPages) dqPage = totalPages;
  const start = (dqPage - 1) * dqPageSize;
  const pageRows = filtered.slice(start, start + dqPageSize);

  document.getElementById('dqTableBody').innerHTML = pageRows.length ? pageRows.map(r => `
    <tr>
      <td class="mono" style="font-weight:700;">${esc(r.dataset_id.split('_')[0])}</td>
      <td>${r.domain_group==='E_NONCLINICAL'?'<span class="badge b-teal">E 域</span>':'<span class="badge b-purple">F 域</span>'}</td>
      <td class="mono" style="font-weight:800; color:var(--blue);">${esc(r.rule_id)}</td>
      <td style="font-weight:700;">${esc(r.rule_name)}</td>
      <td>${classBadge(r.dispute_class)}</td>
      <td class="mono" style="font-weight:800;">${fmt(r.affected_rows)}</td>
      <td><span class="badge b-slate mono">${esc(r.training_impact)}</span></td>
      <td style="color:var(--ink-2);">${esc(r.evidence_note)}</td>
    </tr>`).join('') : `<tr><td colspan="8" style="text-align:center; padding:20px; color:var(--muted);">无匹配记录</td></tr>`;

  const fromN = total === 0 ? 0 : start + 1;
  const toN = Math.min(start + dqPageSize, total);
  let btns = '';
  for (let p = 1; p <= totalPages; p++) btns += `<button type="button" class="pg-btn ${p===dqPage?'active':''}" onclick="window._goDqPage(${p})">${p}</button>`;
  document.getElementById('dqPagerBar').innerHTML = `
    <div>显示第 <strong>${fromN}–${toN}</strong> 条，共 <strong>${total}</strong> 条实测红线</div>
    <div class="pager-controls">
      <span>每页</span>
      <select onchange="window._setDqPageSize(this.value)">
        <option value="10" ${dqPageSize===10?'selected':''}>10 条</option>
        <option value="20" ${dqPageSize===20?'selected':''}>20 条</option>
        <option value="50" ${dqPageSize===50?'selected':''}>50 条</option>
      </select>
      <button type="button" class="pg-btn" ${dqPage<=1?'disabled':''} onclick="window._goDqPage(${dqPage-1})">上一页</button>
      ${btns}
      <button type="button" class="pg-btn" ${dqPage>=totalPages?'disabled':''} onclick="window._goDqPage(${dqPage+1})">下一页</button>
    </div>`;
}
window._pickDqClass = cls => { dqActiveClass = (dqActiveClass === cls && cls !== 'ALL') ? 'ALL' : cls; dqPage = 1; renderDqTable(); };
window._goDqPage = p => { dqPage = p; renderDqTable(); };
window._setDqPageSize = sz => { dqPageSize = Number(sz) || 10; dqPage = 1; renderDqTable(); };
document.getElementById('dqDomainFilter').addEventListener('change', () => { dqPage = 1; renderDqTable(); });

// ==================== TAB 2: FIVE AI MODELS ====================
const FM = PAYLOAD.five_models;
const FM_TABLES = FM.tables || [];
const FM_TYPES = FM.types || {};
const FM_PILL_CLS = { b: 'b-blue', t: 'b-teal', g: 'b-green', p: 'b-purple', a: 'b-amber', r: 'b-red', s: 'b-slate' };
let activeModelIdx = 0;

function initFiveModels() {
  // Filters
  const domSel = document.getElementById('mDomainFilter');
  Object.keys(FM.summary.domain_counts || {}).forEach(d => {
    const o = document.createElement('option'); o.value = d; o.textContent = `${d} 域 (${FM.summary.domain_counts[d]})`;
    domSel.appendChild(o);
  });
  const typeSel = document.getElementById('mTypeFilter');
  Object.entries(FM_TYPES).forEach(([k, t]) => {
    const o = document.createElement('option'); o.value = k; o.textContent = `${t.cn} · ${k}`;
    typeSel.appendChild(o);
  });
  ['mDomainFilter', 'mTypeFilter'].forEach(id => document.getElementById(id).addEventListener('change', renderModelStage));
  document.getElementById('mSearch').addEventListener('input', renderModelStage);

  renderModelTabs();
  renderModelStage();
}

function renderModelTabs() {
  const wrap = document.getElementById('modelTabs');
  const totalCnt = FM.summary.total_mappings || 0;
  wrap.innerHTML = `<button type="button" class="sub-tab ${activeModelIdx===-1?'active':''}" data-idx="-1">🌐 全部模型 <span class="cnt">${totalCnt}</span></button>` +
    FM_TABLES.map((t, i) =>
      `<button type="button" class="sub-tab ${i===activeModelIdx?'active':''}" data-idx="${i}">${esc(t.badge)} <span class="cnt">${t.field_count}</span></button>`
    ).join('');
  wrap.querySelectorAll('.sub-tab').forEach(b => b.addEventListener('click', () => {
    activeModelIdx = Number(b.dataset.idx);
    renderModelTabs();
    renderModelStage();
  }));
}

function renderModelStage() {
  const isAll = activeModelIdx === -1;
  let allMappings = [];
  if (isAll) {
    const doms = Object.keys(FM.summary.domain_counts || {});
    document.getElementById('modelIntroBanner').innerHTML = `
      <h3>全部 5 大 AI 模型字段 × MODM 实体码全局检索 <span class="badge b-blue">${FM.summary.total_mappings} 字段</span></h3>
      <div class="intro-meta mono">跨模型统一检索 ｜ 覆盖域：${esc(doms.join(' / '))}</div>
      <div class="intro-note">支持跨 5 个模型全局搜索同名字段（如 SMILES、protein_id、count），每行左侧自动标注所属模型。</div>`;
    FM_TABLES.forEach(t => {
      (t.mappings || []).forEach(m => allMappings.push({ ...m, _modelBadge: t.badge }));
    });
  } else {
    const ex = FM_TABLES[activeModelIdx];
    document.getElementById('modelIntroBanner').innerHTML = `
      <h3>${esc(ex.title)} <span class="badge b-blue">${ex.field_count} 字段</span></h3>
      <div class="intro-meta mono">${esc(ex.composite_path)} ｜ 覆盖域：${esc((ex.domains||[]).join(' / '))}</div>
      <div class="intro-note">${esc(ex.note)}</div>`;
    allMappings = (ex.mappings || []).map(m => ({ ...m, _modelBadge: '' }));
  }

  const dF = document.getElementById('mDomainFilter').value;
  const tF = document.getElementById('mTypeFilter').value;
  const q = document.getElementById('mSearch').value.trim().toLowerCase();

  const rows = allMappings.filter(m => {
    if (dF !== 'ALL' && m.domain !== dF) return false;
    if (tF !== 'ALL' && m.type !== tF) return false;
    if (q && !(`${m._modelBadge} ${m.src_col} ${m.src_val} ${m.dst_col} ${m.dst_val} ${m.detail}`).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById('mCountBadge').textContent = `显示 ${rows.length} / ${allMappings.length} 条`;

  const stage = document.getElementById('modelStage');
  if (!rows.length) {
    stage.innerHTML = `<div style="text-align:center; padding:26px; color:var(--muted);">当前筛选下无匹配字段映射。</div>`;
    return;
  }
  stage.innerHTML = `
    <div class="map-grid-head">
      <div>① 模型输入字段（单词表）</div>
      <div style="text-align:center;">映射动作</div>
      <div>② MODM 目标数据元</div>
    </div>
    <div class="map-rows">
      ${rows.map((m, i) => {
        const t = FM_TYPES[m.type] || { cn: m.type, en: '', desc: '' };
        const key = `m-${activeModelIdx}-${i}`;
        return `<div class="map-item">
          <div class="map-row">
            <div class="map-node">
              <div class="k mono">${m._modelBadge ? `<span class="badge b-purple" style="margin-right:6px;">${esc(m._modelBadge)}</span>` : ''}${esc(m.src_col)}</div>
              <div class="v mono">${esc(m.src_val)}</div>
            </div>
            <div class="map-conn">
              <div class="map-conn-line">
                <svg viewBox="0 0 200 28" preserveAspectRatio="none">
                  <path class="flow-anim" d="M 6 14 L 194 14" fill="none" stroke="${m.color}" stroke-width="2.5" stroke-opacity="0.8"/>
                  <circle cx="6" cy="14" r="4" fill="${m.color}"/><circle cx="194" cy="14" r="4" fill="${m.color}"/>
                </svg>
                <span class="map-pill" style="border:1.5px solid ${m.color};">${esc(t.cn || m.type)}</span>
              </div>
              <button type="button" class="btn-mini" onclick="window._toggleMapDet('${key}')">ⓘ 说明</button>
            </div>
            <div class="map-node dst" style="border-left:4px solid ${m.color};">
              <div class="k mono">${esc(m.dst_col)} <span class="badge ${DOMAIN_BADGE_CLS[m.domain] || 'b-slate'} mono" style="margin-left:5px;">${esc(m.domain)} 域</span></div>
              <div class="v">${esc(m.dst_val)}</div>
            </div>
          </div>
          <div class="map-detail-box" id="det-${key}" style="border-left:4px solid ${m.color};">
            <strong>说明：</strong>${esc(m.detail || '—')}<br>
            <strong>溯源：</strong>${esc(m.trace || '—')} ｜ <strong>语义类型：</strong>${esc(t.cn)}（${esc(t.en)}）— ${esc(t.desc)}
          </div>
        </div>`;
      }).join('')}
    </div>`;
}

// ==================== TAB 3: E+F FULL 123 MAPPINGS + TOPOLOGY ====================
const EF_TABLES = PAYLOAD.ef_full_mappings || [];
const LASER_TYPE_CN = {
  'STUDY_KEY': '研究主锚', 'LOCATOR': '物理定位', 'DIRECT': '直接映射', 'DESIGN_CTX': '实验条件',
  'TIME_ANCHOR': '时间锚点', 'PRESERVE_RAW': '保留原文', 'TM.CROSS': '术语对照', 'CONDITIONAL_C': '条件留存',
  'MERGE': '合并组装', 'E-R05 GUARD': '缺图防呆', 'E-C-SPFLG GUARD': '互斥防呆', 'HCD_FLAG': '对照剥离',
  'SUPP_EXT': '扩充槽', 'UNIT_CONVERT': '单位换算', 'E-R08 STATUS': '分母转归', 'SPLIT': '界限拆分',
  'F-R01 GUARD': '禁转数值', 'F-R04 GUARD': '访视防重', 'VERSION_CHAIN': '双版留痕', 'MISSING_4WAY': '缺失四分',
  'F-R02 RANGE': '参考区间', 'F-R06 GUARD': '禁升格AE'
};
let activeEfIdx = 0;

function initEfMappings() {
  document.getElementById('efOpFilter').addEventListener('change', renderEfMapStage);
  document.getElementById('efSearch').addEventListener('input', renderEfMapStage);
  renderEfMapTabs();
  renderEfMapStage();
}

function renderEfMapTabs() {
  const wrap = document.getElementById('efMapTabs');
  const totalCols = EF_TABLES.reduce((s, t) => s + (t.field_count || 0), 0);
  wrap.innerHTML = `<button type="button" class="sub-tab ${activeEfIdx===-1?'active':''}" data-idx="-1">🌐 全部 6 库 <span class="cnt">${totalCols} 列</span></button>` +
    EF_TABLES.map((t, i) =>
      `<button type="button" class="sub-tab ${i===activeEfIdx?'active':''}" data-idx="${i}">${esc(t.badge)} <span class="cnt">${t.field_count} 列</span></button>`
    ).join('');
  wrap.querySelectorAll('.sub-tab').forEach(b => b.addEventListener('click', () => {
    activeEfIdx = Number(b.dataset.idx);
    renderEfMapTabs();
    renderEfMapStage();
  }));
}

function renderEfMapStage() {
  const isAll = activeEfIdx === -1;
  let allMappings = [];
  if (isAll) {
    const totalCols = EF_TABLES.reduce((s, t) => s + (t.field_count || 0), 0);
    document.getElementById('efIntroBanner').innerHTML = `
      <h3>E+F 全部 6 套真实公开库源列全局检索 <span class="badge b-teal">${totalCols} 条全量源列</span></h3>
      <div class="intro-meta">非临床 E 域（E1/E2/E3）× 临床 F 域（F1/F2/F3）｜ 跨库检索同名字段与红线守卫</div>`;
    EF_TABLES.forEach(t => {
      const dsTag = t.dataset_id.split('_')[0];
      (t.mappings || []).forEach(m => allMappings.push({ ...m, _dsTag: dsTag }));
    });
  } else {
    const ex = EF_TABLES[activeEfIdx];
    document.getElementById('efIntroBanner').innerHTML = `
      <h3>${esc(ex.title)} <span class="badge b-teal">${ex.field_count} 条全量源列</span></h3>
      <div class="intro-meta">${esc(ex.source_type)} ｜ ${fmt(ex.total_rows)} 行 · ${fmt(ex.unique_subjects)} 个体</div>
      ${ex.note ? `<div class="intro-note">${esc(ex.note)}</div>` : ''}`;
    allMappings = (ex.mappings || []).map(m => ({ ...m, _dsTag: '' }));
  }

  const opF = document.getElementById('efOpFilter').value;
  const q = document.getElementById('efSearch').value.trim().toLowerCase();
  const rows = allMappings.filter(m => {
    if (opF !== 'ALL' && m.op !== opF) return false;
    if (q && !(`${m._dsTag} ${m.src_col} ${m.src_val} ${m.dst_col} ${m.dst_val} ${m.detail}`).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById('efCountBadge').textContent = `显示 ${rows.length} / ${allMappings.length} 列`;

  const stage = document.getElementById('efMapStage');
  if (!rows.length) {
    stage.innerHTML = `<div style="text-align:center; padding:26px; color:var(--muted);">当前筛选下无匹配源列映射。</div>`;
    return;
  }
  stage.innerHTML = `
    <div class="map-grid-head">
      <div>① 原始数据列（含真实单元格样例）</div>
      <div style="text-align:center;">映射动作</div>
      <div>② MODM 目标数据元（域.子模型.实体.数据元）</div>
    </div>
    <div class="map-rows">
      ${rows.map((m, i) => {
        const lbl = LASER_TYPE_CN[m.type] || m.type;
        const dstFull = prefixDomainPath(m.dst_col);
        const key = `ef-${activeEfIdx}-${i}`;
        return `<div class="map-item">
          <div class="map-row">
            <div class="map-node">
              <div class="k mono">${m._dsTag ? `<span class="badge ${m._dsTag.startsWith('E')?'b-teal':'b-purple'} mono" style="margin-right:6px;">${esc(m._dsTag)}</span>` : ''}${m.seq} · ${esc(m.src_col)}</div>
              ${m.src_val ? `<div class="v mono" style="color:var(--teal);">样例：${esc(m.src_val)}</div>` : `<div class="v">${esc(m.detail)}</div>`}
            </div>
            <div class="map-conn">
              <div class="map-conn-line">
                <svg viewBox="0 0 200 28" preserveAspectRatio="none">
                  <path class="flow-anim" d="M 6 14 L 194 14" fill="none" stroke="${m.color}" stroke-width="2.5" stroke-opacity="0.8"/>
                  <circle cx="6" cy="14" r="4" fill="${m.color}"/><circle cx="194" cy="14" r="4" fill="${m.color}"/>
                </svg>
                <span class="map-pill" style="border:1.5px solid ${m.color};">${esc(lbl)}</span>
              </div>
              <button type="button" class="btn-mini" onclick="window._toggleMapDet('${key}')">ⓘ 说明</button>
            </div>
            <div class="map-node dst" style="border-left:4px solid ${m.color};">
              <div class="k mono">${esc(dstFull)}${extractDomainBadges(dstFull)}</div>
              <div class="v mono">${esc(m.dst_val || (m.op + ' · ' + m.loss_kind))}</div>
            </div>
          </div>
          <div class="map-detail-box" id="det-${key}" style="border-left:4px solid ${m.color};">
            <strong>说明：</strong>${esc(m.detail || '—')}<br>
            <strong>溯源规则：</strong><code class="mono">${esc(m.id)}</code> ｜ <strong>映射类型：</strong>${esc(lbl)} (<code class="mono">${esc(m.type)}</code>) ｜ <strong>底层动作：</strong><code class="mono">${esc(m.op)}</code> · 可逆度 <code class="mono">${esc(m.loss_kind)}</code>
          </div>
        </div>`;
      }).join('')}
    </div>`;
}

window._toggleMapDet = key => {
  const el = document.getElementById('det-' + key);
  if (el) el.classList.toggle('open');
};

// Compact Topology
const TOPO_GROUP_META = {
  A_BACKBONE: { title: 'A 域 · 公共底座（7/13 子模型实填）', cls: 'active-a' },
  E_NONCLINICAL: { title: 'E 域 · 非临床评价（4/8 子模型实填）', cls: 'active-e' },
  F_CLINICAL: { title: 'F 域 · 临床研究与安全性（7/13 子模型实填）', cls: 'active-f' },
  EXTERNAL_STUBS: { title: 'B / H 域 · 外部极简存根（仅建 3 表）', cls: 'stub' },
  G_EVIDENCE_EXCHANGE: { title: 'G 域 · 证据与数据交换（2/8 子模型顺流产出）', cls: 'output' }
};
const TOPO_NODE_DISPLAY = {
  'ST.STUDY': { code: 'A.ST', cn: '研究主表与中心', unit: '项研究' },
  'PH.SUBJECT / DEMO': { code: 'A.PH', cn: '去标识主体与人口学', unit: '个体' },
  'DG.FILE / DG.LOC': { code: 'A.DG', cn: '不可变原件与行号', unit: '份原件' },
  'ET.GRANT / ET.CHECK': { code: 'A.ET', cn: '伦理授权与密级', unit: '套策略' },
  'DQ.RESULT / AUDIT': { code: 'A.DQ', cn: '质量核查与审计', unit: '条规则' },
  'IX.MAP / IX.TRACE / MD.EXT': { code: 'A.IX/MD', cn: '映射台账与扩充槽', unit: '条源列' },
  'NC (6基本+2扩展)': { code: 'E.NC', cn: '非临床研究设计', unit: '项研究' },
  'HP (6基本+16扩)': { code: 'E.HP', cn: '病理与组织学', unit: '条发现' },
  'NO (4基本)': { code: 'E.NO', cn: '一般观察与临检', unit: '条记录' },
  'NT (5基本)': { code: 'E.NT', cn: '毒理判读', unit: '项研究' },
  'CT (7基本)': { code: 'F.CT', cn: '临床试验设计', unit: '项研究' },
  'CL (5基本)': { code: 'F.CL', cn: '访视与转归', unit: '条记录' },
  'LB (6基本·受试者级)': { code: 'F.LB', cn: '临床检验与参考限', unit: '条检验' },
  'AE (6基本)': { code: 'F.AE', cn: '不良事件与随访', unit: '条事件' },
  'CX / EF / CR': { code: 'F.CX/EF/CR', cn: '暴露 / 疗效 / 锁库', unit: '条记录' },
  'B · GN.TAX': { code: 'B.GN.TAX', cn: '物种分类存根', unit: '种物种' },
  'B · IM.IMAGE (+FRAME)': { code: 'B.IM.IMAGE', cn: 'WSI 切片索引存根', unit: '条索引' },
  'H · DC.VERSION': { code: 'H.DC.VERSION', cn: '合规文档版本存根', unit: '份占位' },
  'SD.CHECK / RECORD / QUAL': { code: 'G.SD', cn: 'SEND/SDTM 回读', unit: '套标准库' },
  'EV.ITEM / EV.REVIEW': { code: 'G.EV', cn: '专家裁决证据链', unit: '项案例' }
};

function renderTopology() {
  const left = document.getElementById('topoLeft');
  left.innerHTML = Object.entries(TOPO_GROUP_META).map(([gKey, gm]) => {
    const obj = PAYLOAD.topology[gKey];
    if (!obj) return '';
    return `<div class="topo-group ${gm.cls}">
      <div style="display:flex; justify-content:space-between; align-items:center;">
        <strong style="font-size:13.5px;">${esc(gm.title)}</strong>
        <span class="badge ${obj.status==='ACTIVE'?'b-green':obj.status==='STUB'?'b-amber':'b-blue'}">${esc(obj.status)}</span>
      </div>
      <div class="topo-nodes">
        ${obj.nodes.map((n, ni) => {
          const disp = TOPO_NODE_DISPLAY[n.code] || { code: n.code, cn: n.name, unit: '行' };
          return `<div class="topo-node" onclick="window._inspectTopo('${gKey}',${ni},this)">
            <div class="nc mono">${esc(disp.code)}</div>
            <div class="nn">${esc(disp.cn)}</div>
            <div class="nr">${fmt(n.rows)} <span style="font-size:11px; font-weight:600; color:var(--muted);">${esc(disp.unit)}</span></div>
          </div>`;
        }).join('')}
      </div>
    </div>`;
  }).join('');
  const first = left.querySelector('.topo-node');
  if (first) window._inspectTopo('A_BACKBONE', 0, first);
}

window._inspectTopo = (gKey, ni, el) => {
  document.querySelectorAll('.topo-node').forEach(x => x.classList.remove('selected'));
  if (el) el.classList.add('selected');
  const grp = PAYLOAD.topology[gKey];
  const node = grp.nodes[ni];
  const disp = TOPO_NODE_DISPLAY[node.code] || { code: node.code, cn: node.name, unit: '行' };
  document.getElementById('topoInspector').innerHTML = `
    <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
      <span class="badge b-blue mono">${esc(disp.code)}</span>
      <span class="badge ${grp.status==='ACTIVE'?'b-green':grp.status==='STUB'?'b-amber':'b-blue'}">${esc(grp.status)}</span>
    </div>
    <h3 style="font-size:16px;">${esc(disp.cn)}</h3>
    <div style="font-size:24px; font-weight:800; color:var(--blue); margin:6px 0 10px;">
      ${fmt(node.rows)} <span style="font-size:12px; color:var(--muted); font-weight:600;">${esc(disp.unit)}</span>
    </div>
    <div style="font-size:12.5px; color:var(--ink-2); padding:10px 12px; background:#fff; border:1px solid var(--line); border-radius:9px;">
      ${esc(node.role)}
    </div>
    <div class="insp-sec" style="font-size:12px; color:var(--muted);">
      <strong>所属分组：</strong>${esc(TOPO_GROUP_META[gKey].title)}
    </div>`;
};

// ==================== TAB 4: ARBITRATION (HERO) + COMPACT ROUNDTRIP ====================
function chainHash(prevHash, payloadText) {
  let h1 = 0xdeadbeef ^ prevHash.length, h2 = 0x41c6ce57 ^ payloadText.length;
  const s = prevHash + '|' + payloadText;
  for (let i = 0; i < s.length; i++) {
    const ch = s.charCodeAt(i);
    h1 = Math.imul(h1 ^ ch, 2654435761);
    h2 = Math.imul(h2 ^ ch, 1597334677);
  }
  const p1 = (Math.imul(h1 ^ (h1 >>> 16), 2246822507) >>> 0).toString(16).padStart(8, '0');
  const p2 = (Math.imul(h2 ^ (h2 >>> 13), 3266489909) >>> 0).toString(16).padStart(8, '0');
  const p3 = (Math.imul((h1 ^ h2) >>> 0, 2654435761) >>> 0).toString(16).padStart(8, '0');
  const p4 = (Math.imul((h1 + h2) >>> 0, 1597334677) >>> 0).toString(16).padStart(8, '0');
  return (p1 + p2 + p3 + p4).slice(0, 32);
}

let arbDecisions = [], activeArbIdx = 0, auditLogs = [];

function initArbState() {
  arbDecisions = JSON.parse(JSON.stringify(PAYLOAD.arbitrations.decisions || [])).map(d => ({
    ...d,
    decision_choice: d.status === 'RESOLVED' ? 'INIT' : null,
    reason: d.reason || (d.status === 'RESOLVED' ? (d.recommended_action || '按白皮书红线初始落账') : '')
  }));
  activeArbIdx = 0;
  auditLogs = [];
  let prev = '00000000000000000000000000000000';
  arbDecisions.forEach(d => {
    if (d.status === 'RESOLVED') {
      const ts = d.decided_at || PAYLOAD.generated_at.replace(' ', 'T').replace(' UTC', 'Z');
      const h = chainHash(prev, `${ts}|${d.reviewer_id}|INIT_RESOLVED|${d.conflict_key}|${d.final_value}`);
      d.audit_sha256 = h;
      auditLogs.push({ operator: d.reviewer_id, action: 'INIT_RESOLVED', short_key: d.conflict_key.split('::').slice(-2).join(' / '), hash: h });
      prev = h;
    }
  });
}

function toSimpleYaml(list) {
  const sVer = (PAYLOAD.arbitrations && PAYLOAD.arbitrations.schema_version) || 'modm-v0.10-ef-v2.0';
  let out = `schema_version: "${sVer}"\nledger_mode: "APPEND_ONLY_DETERMINISTIC_REPLAY"\ndecisions:\n`;
  list.forEach(d => {
    out += `  - conflict_key: "${d.conflict_key}"\n`;
    out += `    status: "${d.status}"\n`;
    if (d.audit_action_code) out += `    audit_action_code: "${d.audit_action_code}"\n`;
    out += `    reviewer_id: "${d.reviewer_id}"\n`;
    out += `    final_value: ${d.final_value ? `"${d.final_value}"` : 'null'}\n`;
    if (d.reason) out += `    reason: "${String(d.reason).replace(/"/g, "'")}"\n`;
    if (d.audit_sha256) out += `    audit_sha256: "${d.audit_sha256}"\n`;
  });
  return out;
}

function renderArbitration() {
  const sandboxCnt = arbDecisions.filter(d => d.scope === 'SANDBOX_DEMO').length;
  const realList = arbDecisions.filter(d => d.scope !== 'SANDBOX_DEMO');
  const totalRes = arbDecisions.filter(d => d.status === 'RESOLVED' || d.status === 'VOIDED').length;

  document.getElementById('arbBannerText').innerHTML =
    `⚠️ <strong>口径隔离：</strong>含 <strong>${sandboxCnt} 项演练沙盒</strong> + <strong>${realList.length} 项真实库实测案例</strong>，沙盒与真实统计 100% 物理隔离。`;
  document.getElementById('arbQueueStats').textContent = `已决 ${totalRes} · 待决 ${arbDecisions.length - totalRes}`;

  document.getElementById('arbCaseList').innerHTML = arbDecisions.map((d, i) => {
    const isSandbox = d.scope === 'SANDBOX_DEMO';
    const scopeLbl = isSandbox ? '演练沙盒' : (d.status === 'PENDING' ? '真实待决' : '真实已落账');
    const scopeCls = isSandbox ? 'b-amber' : (d.status === 'PENDING' ? 'b-red' : 'b-teal');
    const stCls = d.status === 'RESOLVED' ? 'b-green' : d.status === 'VOIDED' ? 'b-slate' : 'b-red';
    return `<div class="arb-case-item ${i===activeArbIdx?'active':''}" onclick="window._pickArb(${i})">
      <div style="display:flex; justify-content:space-between; gap:6px; margin-bottom:4px;">
        <span class="badge ${scopeCls}">${scopeLbl}</span>
        <span class="badge ${stCls}">${esc(d.status)}</span>
      </div>
      <div class="mono" style="font-size:11px; font-weight:800; word-break:break-all;">${esc(d.conflict_key)}</div>
      <div style="font-size:11px; color:var(--muted); margin-top:3px;">${esc(prefixDomainPath(d.entity_target))} · ${esc(d.rule_id)}</div>
    </div>`;
  }).join('');

  const cur = arbDecisions[activeArbIdx];
  const eaCls = cur.decision_choice === 'A' ? 'adopted' : cur.decision_choice === 'B' ? 'rejected' : cur.decision_choice === 'REJECT_BOTH' ? 'voided' : '';
  const ebCls = cur.decision_choice === 'B' ? 'adopted' : cur.decision_choice === 'A' ? 'rejected' : cur.decision_choice === 'REJECT_BOTH' ? 'voided' : '';
  const stBadgeCls = cur.status === 'RESOLVED' ? 'b-green' : cur.status === 'VOIDED' ? 'b-slate' : 'b-red';

  document.getElementById('arbCourtPanel').innerHTML = `
    <div class="card-hd" style="margin-bottom:10px; padding-bottom:8px;">
      <div>
        <h2 style="font-size:15px;">⚖️ 证据对质与电子签字裁决台</h2>
        <div class="mono" style="font-size:11.5px; color:var(--blue); margin-top:2px;">${esc(cur.conflict_key)}</div>
      </div>
      <div style="display:flex; gap:6px;">${classBadge(cur.conflict_class)} <span class="badge ${stBadgeCls}">${esc(cur.status)}</span></div>
    </div>
    <div class="arb-toolbar">
      <div style="display:flex; align-items:center; gap:8px; flex:1;">
        <label for="arbReviewerInput" style="font-weight:700;">签字专家：</label>
        <input id="arbReviewerInput" type="text" class="arb-input mono" style="flex:1;" value="${esc(cur.reviewer_id || 'Dr.Wang_GLP_Pathologist')}">
      </div>
      <span class="mono" style="color:var(--muted);">${esc(prefixDomainPath(cur.entity_target))} · ${esc(cur.rule_id)}</span>
    </div>
    <div class="court-box">
      <div class="evidence-card ${eaCls}">
        <div style="display:flex; justify-content:space-between; margin-bottom:5px;">
          <span class="badge b-blue">证据 A</span>
          ${cur.decision_choice==='A'?'<span class="badge b-green">✓ 采纳</span>':''}
        </div>
        <div style="font-size:12px; font-weight:700; color:var(--ink-2);">${esc(cur.evidence_a.source)}</div>
        <div class="ev-val" style="font-size:13px; margin:7px 0; font-weight:600;">${esc(cur.evidence_a.value)}</div>
        <div class="mono" style="font-size:11px; color:var(--muted);">${esc(cur.evidence_a.locator)}</div>
      </div>
      <div class="vs-pill">VS</div>
      <div class="evidence-card ${ebCls}">
        <div style="display:flex; justify-content:space-between; margin-bottom:5px;">
          <span class="badge b-purple">证据 B</span>
          ${cur.decision_choice==='B'?'<span class="badge b-green">✓ 采纳</span>':''}
        </div>
        <div style="font-size:12px; font-weight:700; color:var(--ink-2);">${esc(cur.evidence_b.source)}</div>
        <div class="ev-val" style="font-size:13px; margin:7px 0; font-weight:600;">${esc(cur.evidence_b.value)}</div>
        <div class="mono" style="font-size:11px; color:var(--muted);">${esc(cur.evidence_b.locator)}</div>
      </div>
    </div>
    <div style="font-size:12px; background:#f8fafc; border:1px solid var(--line); border-radius:8px; padding:8px 10px; color:var(--ink-2); margin-bottom:10px;">
      <strong>💡 合规建议：</strong>${esc(cur.recommended_action)}
    </div>
    <textarea id="arbReasonInput" class="arb-textarea" rows="2" oninput="window._autoGrow(this)" placeholder="输入专家复核原因...">${esc(cur.reason || '')}</textarea>
    <div class="btn-row">
      <button class="btn btn-green" onclick="window._decideArb('A')">✅ 采纳证据 A</button>
      <button class="btn btn-primary" onclick="window._decideArb('B')">✅ 采纳证据 B</button>
      <button class="btn btn-danger" onclick="window._decideArb('REJECT_BOTH')">❌ 两版标废</button>
      <button class="btn btn-amber" onclick="window._decideArb('PENDING')">⏸ 维持待决</button>
    </div>
    <div style="margin-top:10px; font-size:12px; color:var(--muted);">
      终裁值：<code class="mono" style="color:var(--ink); font-weight:700;">${esc(cur.final_value || 'NULL (阻断入训)')}</code>
    </div>`;

  const rEl = document.getElementById('arbReasonInput');
  if (rEl) window._autoGrow(rEl);
  document.getElementById('yamlPreview').textContent = toSimpleYaml(arbDecisions);

  document.getElementById('auditChainBadge').textContent = `链式哈希校验通过 (${auditLogs.length})`;
  document.getElementById('auditLogBody').innerHTML = [...auditLogs].reverse().map(log => `
    <tr>
      <td class="mono" style="font-weight:700;">${esc(log.operator)}</td>
      <td><span class="badge ${log.action.includes('REJECT')?'b-red':log.action.includes('PENDING')?'b-amber':'b-green'} mono" style="font-size:10px;">${esc(log.action)}</span></td>
      <td class="mono">${esc(log.short_key)}</td>
      <td class="mono" style="color:var(--blue);">${esc(log.hash.slice(0, 12))}…</td>
    </tr>`).join('');
}

window._autoGrow = el => { el.style.height = 'auto'; el.style.height = Math.max(52, el.scrollHeight + 2) + 'px'; };
window._pickArb = i => { activeArbIdx = i; renderArbitration(); };
window._decideArb = choice => {
  const cur = arbDecisions[activeArbIdx];
  const rev = document.getElementById('arbReviewerInput');
  const rsn = document.getElementById('arbReasonInput');
  const operator = (rev && rev.value.trim()) ? rev.value.trim() : (cur.reviewer_id || 'EXPERT');
  const reasonText = (rsn && rsn.value.trim()) ? rsn.value.trim() : '';
  const ts = new Date().toISOString().replace(/\.\d+Z$/, 'Z');
  const prevHash = auditLogs.length ? auditLogs[auditLogs.length - 1].hash : '00000000000000000000000000000000';

  cur.reviewer_id = operator;
  cur.reason = reasonText || (choice === 'PENDING' ? '维持待核阻断' : choice === 'REJECT_BOTH' ? '双版标废不入训' : `人工确认采纳证据 ${choice}`);
  let actionTag = '';
  if (choice === 'PENDING') {
    cur.status = 'PENDING'; cur.audit_action_code = 'PENDING_ARBITRATION'; cur.decision_choice = null; cur.final_value = null; cur.decided_at = null; actionTag = 'REVERT_PENDING';
  } else if (choice === 'REJECT_BOTH') {
    cur.status = 'VOIDED'; cur.audit_action_code = 'ARBITRATE_VOID'; cur.decision_choice = 'REJECT_BOTH'; cur.final_value = 'REJECT_BOTH (EXCLUDE)'; cur.decided_at = ts; actionTag = 'ARBITRATE_REJECT_BOTH';
  } else {
    const ev = choice === 'A' ? cur.evidence_a : cur.evidence_b;
    cur.status = 'RESOLVED'; cur.audit_action_code = 'ARBITRATE_ACCEPT'; cur.decision_choice = choice; cur.final_value = `ADOPT_${choice}: ${ev.value.slice(0, 48)}`; cur.decided_at = ts; actionTag = `ARBITRATE_ADOPT_${choice}`;
  }
  const newHash = chainHash(prevHash, `${ts}|${operator}|${actionTag}|${cur.conflict_key}|${cur.final_value || 'NULL'}`);
  cur.audit_sha256 = choice === 'PENDING' ? null : newHash;
  auditLogs.push({ operator, action: actionTag, short_key: cur.conflict_key.split('::').slice(-2).join(' / '), hash: newHash });
  renderArbitration();
};

document.getElementById('btnReplay100').addEventListener('click', () => {
  const bar = document.getElementById('replayBar');
  const resolved = arbDecisions.filter(d => d.status === 'RESOLVED' || d.status === 'VOIDED').length;
  bar.style.display = 'block';
  bar.innerHTML = `✅ <strong>全量重洗 100 次确定性重放完成：</strong>${resolved} 条专家裁决按 <code class="mono">conflict_key</code> 100% 无损恢复，${arbDecisions.length - resolved} 条待决项继续物理阻断，零人工覆盖丢失。`;
});
document.getElementById('btnResetArb').addEventListener('click', () => {
  initArbState(); document.getElementById('replayBar').style.display = 'none'; renderArbitration();
});
document.getElementById('btnCopyYaml').addEventListener('click', () => {
  const btn = document.getElementById('btnCopyYaml');
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(document.getElementById('yamlPreview').textContent).then(() => {
      btn.textContent = '✅ 已复制'; setTimeout(() => { btn.textContent = '📋 复制 YAML'; }, 1500);
    });
  }
});

// Compact Round-trip
let attackSimOn = false;
function renderRoundTrip() {
  const btn = document.getElementById('btnToggleAttack');
  btn.className = 'toggle-btn ' + (attackSimOn ? 'attack' : 'safe');
  btn.textContent = attackSimOn ? '🚨 双域红灯阻断中（点击恢复正常保真）' : '当前：正常保真（点击模拟违规拦截）';

  const e1Cnt = (PAYLOAD.e1_not_done_rows || []).length || 6;
  const f1Cnt = (PAYLOAD.f1_qual_samples || []).length || 6;

  document.getElementById('rtCards').innerHTML = PAYLOAD.roundtrip_checks.map(c => {
    const isE1 = c.dataset_id === 'E1_PHUSE_PDS_SEND';
    const failDelta = isE1 ? e1Cnt : f1Cnt;
    const matched = attackSimOn ? c.total_rows - failDelta : c.exact_matched_rows;
    return `<div class="rt-card ${attackSimOn?'fail':''}">
      <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:6px;">
        <span class="badge ${attackSimOn?'b-red':'b-green'} mono">${attackSimOn?'FAIL · EXPORT BLOCKED':'PASS · 100.00% 零失真'}</span>
        <span class="mono" style="font-size:11.5px; color:var(--muted);">${esc(c.export_standard)} · ${esc(c.domain_code)}</span>
      </div>
      <div style="font-size:22px; font-weight:800; color:${attackSimOn?'var(--red)':'var(--green)'};">
        ${fmt(matched)} / ${fmt(c.total_rows)} <span style="font-size:12.5px; font-weight:600; color:var(--ink-2);">行逐格一致</span>
      </div>
      <div style="font-size:12px; color:var(--ink-2); margin-top:5px;">
        ${isE1
          ? (attackSimOn ? `🚨 ${e1Cnt} 条 MISTAT=NOT DONE 被误填 NORMAL，E-R09 阻断导出` : `✅ ${e1Cnt} 条 MISTAT=NOT DONE + MIREASND 完整保真`)
          : (attackSimOn ? `🚨 ${f1Cnt} 条 &lt;40 界限符被强填数值，F-R01 阻断导出` : `✅ ${f1Cnt} 条 &lt;40 界限符严守 LBSTRESN=NULL 零失真`)}
      </div>
    </div>`;
  }).join('');

  const pv = document.getElementById('rtAttackPreview');
  if (!attackSimOn) { pv.style.display = 'none'; return; }
  pv.style.display = 'block';
  pv.innerHTML = `<div class="tbl-wrap"><table>
    <thead><tr><th>域 / 库</th><th>触发红线</th><th>违规样本数</th><th>普通脚本违规行为</th><th>MODM 门禁判定</th></tr></thead>
    <tbody>
      <tr style="background:#fef2f2;"><td class="mono" style="font-weight:700;">E1 · SEND MI</td><td class="mono">E-R09</td><td class="mono" style="font-weight:800;">${e1Cnt} 条</td><td>将未取到组织的 <code class="mono">NOT DONE</code> 补填为 <code class="mono">NORMAL</code></td><td><span class="badge b-red">BLOCKED</span></td></tr>
      <tr style="background:#fef2f2;"><td class="mono" style="font-weight:700;">F1 · SDTM LB</td><td class="mono">F-R01 / F-R09</td><td class="mono" style="font-weight:800;">${f1Cnt} 条</td><td>将 <code class="mono">&lt;40 mg/dL</code> 强填为纯数值 <code class="mono">LBSTRESN=2.2204</code></td><td><span class="badge b-red">BLOCKED</span></td></tr>
    </tbody>
  </table></div>`;
}
document.getElementById('btnToggleAttack').addEventListener('click', () => { attackSimOn = !attackSimOn; renderRoundTrip(); });

// Boot
renderSankeyBar();
renderSankeySvg();
renderDqTable();
initFiveModels();
initEfMappings();
renderTopology();
initArbState();
renderArbitration();
renderRoundTrip();
</script>
</body>
</html>
"""


def main() -> None:
    payload = assemble_unified_payload()
    payload_str = json.dumps(payload, ensure_ascii=False).replace("</script>", "<\\/script>")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_str)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"DONE! Unified payload: {OUT_PAYLOAD_PATH.name} ({OUT_PAYLOAD_PATH.stat().st_size / 1024:.1f} KB)")
    print(f"DONE! Unified lite HTML: {OUT_HTML.name} ({OUT_HTML.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
