"""
MODM Unified Workbench v3 — Single-File Offline HTML Compiler

Read-only inputs:
  - ../output/modm_ef_middle_layer.db        (full 123 ix_map rows)
  - ../output/workbench_display_payload.json (6 real datasets stats & cell samples)
  - ../output/five_models_v3_payload.json    (5 AI models 77 contract-aligned mappings)

Outputs (isolated in unified_workbench_v3/):
  - ../output/unified_v3_payload.json        (ignored local display cache)
  - ./modm_unified_workbench_v3.html         (tracked v3 single-file offline HTML)
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path


V3_DIR = Path(__file__).resolve().parent
REPO_DIR = V3_DIR.parent
DB_PATH = REPO_DIR / "output" / "modm_ef_middle_layer.db"
EF_PAYLOAD_PATH = REPO_DIR / "output" / "workbench_display_payload.json"
MODELS_PAYLOAD_PATH = REPO_DIR / "output" / "five_models_v3_payload.json"
OUT_PAYLOAD_PATH = REPO_DIR / "output" / "unified_v3_payload.json"
OUT_HTML = V3_DIR / "modm_unified_workbench_v3.html"


DS_META = [
    ("E1_PHUSE_PDS_SEND", "E1 · PHUSE PDS (SEND)", "非临床 E 域", "PHUSE 官方 SEND 基准包（白皮书 5.7 节同款）", "#0d9488"),
    ("E2_Open_TGGATES", "E2 · Open TG-GATEs", "非临床 E 域", "日本 NBDC / NIBIOHN 真实毒理公开库（CC-BY）", "#0284c7"),
    ("E3_NTP_CEBS", "E3 · NIH NTP / CEBS", "非临床 E 域", "美国 NIH / NIEHS 毒理数据库（Public Domain）", "#059669"),
    ("F1_PHUSE_CDISCPILOT01_SDTM", "F1 · CDISCPILOT01 (SDTM)", "临床 F 域", "CDISC / PHUSE 官方试点包（白皮书 5.8 节同款）", "#6366f1"),
    ("F2_IST_Stroke_RCT", "F2 · IST 国际卒中 RCT", "临床 F 域", "爱丁堡大学 DataShare III 期真实 RCT（CC-BY）", "#7c3aed"),
    ("F3_MIMIC_IV_Demo", "F3 · MIT MIMIC-IV Demo", "临床 F 域", "MIT PhysioNet 真实住院 ICU 病历库（ODbL 1.0）", "#c026d3"),
]

SUB_TO_DOM = {
    "ST": "A", "PH": "A", "SP": "A", "DG": "A", "ET": "A", "DQ": "A", "IX": "A", "MD": "A", "TM": "A", "ID": "A", "OR": "A", "OS": "A",
    "GN": "B", "IM": "B", "CE": "B", "GE": "B", "NG": "B", "TX": "B",
    "MO": "C", "FM": "C", "PT": "C", "SQ": "C",
    "QC": "D",
    "NC": "E", "HP": "E", "NO": "E", "NT": "E",
    "CT": "F", "CL": "F", "CX": "F", "LB": "F", "AE": "F", "EF": "F", "CR": "F",
    "SD": "G", "EV": "G", "WK": "G", "AI": "G", "ML": "G",
    "DC": "H",
}
SUB_RE = re.compile(r"(^|[^A-Z0-9._])(" + "|".join(SUB_TO_DOM.keys()) + r")\.(?=[A-Z])")


def normalize_dst_path(raw: str) -> str:
    s = re.sub(r"\b([A-H])\s*·\s*([A-Z]{2})\.", r"\1.\2.", str(raw or "").strip())
    return SUB_RE.sub(lambda m: f"{m.group(1)}{SUB_TO_DOM[m.group(2)]}.{m.group(2)}.", s)


def parse_modm_refs(dst_full: str) -> tuple[list[str], list[str], list[str]]:
    matches = re.findall(r"(?:^|[^A-Z0-9_])([A-H])\.([A-Z]{2})\.([A-Z0-9_]+)", dst_full or "")
    domains, submodels, entities = [], [], []
    for d, sub, ent in matches:
        if d not in domains:
            domains.append(d)
        sm = f"{d}.{sub}"
        if sm not in submodels:
            submodels.append(sm)
        en = f"{d}.{sub}.{ent}"
        if en not in entities:
            entities.append(en)
    return domains, submodels, entities


def _norm_tokens(text: str) -> set[str]:
    return {t for t in re.split(r"[^A-Z0-9_]+", (text or "").upper()) if len(t) >= 2}


def _plain_whitepaper_text(text: str) -> str:
    """
    Translate internal engineering shorthand in display notes into plain,
    whitepaper-grounded Chinese understandable across all MODM teams.
    """
    s = str(text or "")
    replacements = [
        ("研究主表父键锚点，A 域 ST.STUDY 先写，", "研究唯一标识，归属 A 域 ST.STUDY 研究主表，"),
        ("显微病理表研究父键锚点，", "显微病理记录关联的研究唯一标识，"),
        ("临床试验研究主表父键锚点", "临床试验研究唯一标识，归属 A 域 ST.STUDY"),
        ("非临床去标识动物个体唯一锚点，", "非临床去标识实验动物唯一标识，"),
        ("不良事件关联去标识受试者锚点", "不良事件关联的去标识受试者唯一标识"),
        ("跨表研究主锚点", "跨表关联的研究唯一标识"),
        ("稳定行锚点与主键尾段", "稳定行序标识与复合主键尾段"),
        ("锚定同一次采血/留尿样本", "关联同一次采血/留尿生物样本"),
        ("A 域先写父表", "A 域研究主表"),
        ("同管样本锚点", "同管样本标识"),
        ("正交标 IS_CONTROL 支持 HCD 剥离", "独立标记对照组属性 IS_CONTROL（区分历史对照 HCD）"),
        ("正交解耦，支持剥离", "独立解耦标记，支持区分"),
        ("HCD 正交剥离", "区分历史对照 HCD"),
        ("物理阻断进入多模态训练", "拦截不进入多模态训练集"),
        ("严禁自动升格 AE", "严禁自动计为不良事件 AE"),
        ("自动升格", "自动计为"),
        ("禁升 AE", "禁自动计为 AE"),
        ("双轨映射", "原文与标准词对照保留"),
        ("双轨保留", "原值与标准值对照保留"),
    ]
    for old, new in replacements:
        s = s.replace(old, new)
    return s


def build_ef_tables(ef_payload: dict) -> tuple[list[dict], dict]:
    laser_by_ds: dict[str, dict] = {}
    ds_ids = [d[0] for d in DS_META]
    for idx_ex, ex in enumerate(ef_payload.get("laser_examples", [])):
        ds_id = ex.get("dataset_id") or ex.get("id")
        if ds_id and ds_id in ds_ids:
            laser_by_ds[ds_id] = ex
        elif idx_ex < len(ds_ids):
            laser_by_ds[ds_ids[idx_ex]] = ex

    ix_rows_by_ds: dict[str, list[dict]] = {d[0]: [] for d in DS_META}
    if DB_PATH.exists():
        conn = sqlite3.connect(f"file:{DB_PATH.as_posix()}?mode=ro", uri=True)
        conn.row_factory = sqlite3.Row
        try:
            cur = conn.cursor()
            for r in cur.execute(
                """
                SELECT ix_map_id, dataset_id, source_field, target_entity_field,
                       loss_note, ix_trace_op, loss_kind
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
    total_dom_hits: Counter[str] = Counter()
    total_dom_entities: dict[str, set[str]] = {}
    total_dom_submodels: dict[str, set[str]] = {}
    total_ops: Counter[str] = Counter()

    for ds_id, badge, dom_label, authority, accent in DS_META:
        ds_info = datasets_meta.get(ds_id, {})
        laser_ex = laser_by_ds.get(ds_id, {})
        sample_index = [(_norm_tokens(lm.get("src_col", "")), lm) for lm in laser_ex.get("mappings", [])]

        ds_dom_hits: Counter[str] = Counter()
        ds_submodels: set[str] = set()
        ds_entities: set[str] = set()
        rows = []

        for seq, r in enumerate(ix_rows_by_ds.get(ds_id, []), start=1):
            src_col = r["source_field"]
            src_toks = _norm_tokens(src_col)
            matched_sample, best_score = None, 0
            for stoks, lm in sample_index:
                inter = len(src_toks & stoks)
                if inter > best_score:
                    best_score = inter
                    matched_sample = lm
            src_val, dst_val = "", ""
            if matched_sample and best_score >= 1:
                base_src = src_col.split(".")[-1].split("/")[0].strip().upper()
                if base_src and base_src in matched_sample.get("src_col", "").upper():
                    src_val = matched_sample.get("src_val", "")
                    dst_val = matched_sample.get("dst_val", "")

            dst_full = normalize_dst_path(r["target_entity_field"])
            doms, subs, ents = parse_modm_refs(dst_full)
            op = r["ix_trace_op"] or "RETAIN"
            loss_kind = r["loss_kind"] or "EXACT"
            total_ops[op] += 1

            for d in doms:
                ds_dom_hits[d] += 1
                total_dom_hits[d] += 1
            for sm in subs:
                ds_submodels.add(sm)
                d = sm.split(".")[0]
                total_dom_submodels.setdefault(d, set()).add(sm)
            for en in ents:
                ds_entities.add(en)
                d = en.split(".")[0]
                total_dom_entities.setdefault(d, set()).add(en)

            rows.append(
                {
                    "seq": seq,
                    "src_col": src_col,
                    "src_val": src_val,
                    "dst_col": dst_full,
                    "dst_val": _plain_whitepaper_text(dst_val),
                    "ix_trace_op": op,
                    "loss_kind": loss_kind,
                    "detail": _plain_whitepaper_text(r["loss_note"] or ""),
                    "source_ref": f"field_mappings.yaml · {r['ix_map_id']}",
                    "domains": doms,
                    "submodels": subs,
                    "entities": ents,
                }
            )

        clean_title = re.sub(r"[（(]\s*10\s*项代表性映射\s*[）)]", "", laser_ex.get("title", ds_info.get("name", ds_id))).strip()
        out_tables.append(
            {
                "dataset_id": ds_id,
                "short_code": ds_id.split("_")[0],
                "badge": badge,
                "domain_label": dom_label,
                "authority": authority,
                "accent": accent,
                "title": clean_title,
                "total_rows": ds_info.get("total_rows", 0),
                "unique_subjects": ds_info.get("unique_subjects", 0),
                "encoding": ds_info.get("encoding", "utf-8"),
                "field_count": len(rows),
                "domains": sorted(ds_dom_hits.keys()),
                "domain_hits": dict(sorted(ds_dom_hits.items())),
                "submodels": sorted(ds_submodels),
                "unique_entities_count": len(ds_entities),
                "mappings": rows,
            }
        )

    summary = {
        "total_datasets": len(out_tables),
        "total_mappings": sum(t["field_count"] for t in out_tables),
        "domain_hits": dict(sorted(total_dom_hits.items())),
        "domain_entities_count": {k: len(v) for k, v in sorted(total_dom_entities.items())},
        "domain_submodels": {k: sorted(v) for k, v in sorted(total_dom_submodels.items())},
        "total_unique_entities": sum(len(v) for v in total_dom_entities.values()),
        "op_counts": dict(sorted(total_ops.items())),
    }
    return out_tables, summary


def assemble_v3_payload() -> dict:
    ef = json.loads(EF_PAYLOAD_PATH.read_text(encoding="utf-8"))
    models = json.loads(MODELS_PAYLOAD_PATH.read_text(encoding="utf-8"))
    ef_tables, ef_summary = build_ef_tables(ef)

    payload = {
        "generated_at": ef.get("generated_at", ""),
        "spec_version": "MODM v0.10 (629 Entities) · Unified Workbench v3.0",
        "kpi": {
            "total_real_records_governed": ef["kpi"]["total_real_records_governed"],
            "total_unique_subjects": ef["kpi"]["total_unique_subjects"],
            "roundtrip_total_verified_rows": ef["kpi"]["roundtrip_total_verified_rows"],
            "roundtrip_exact_match_pct": ef["kpi"]["roundtrip_exact_match_pct"],
            "ef_total_datasets": ef_summary["total_datasets"],
            "ef_total_mappings": ef_summary["total_mappings"],
            "ef_domains": list(ef_summary["domain_hits"].keys()),
            "ef_unique_entities": ef_summary["total_unique_entities"],
            "ai_models_count": models["summary"]["total_models"],
            "ai_models_mappings": models["summary"]["total_mappings"],
            "ai_models_domains": list(models["summary"]["domain_hits"].keys()),
            "ai_models_entities": models["summary"]["unique_entities_count"],
        },
        "five_models": models,
        "ef_governance": {
            "summary": ef_summary,
            "tables": ef_tables,
        },
    }

    OUT_PAYLOAD_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>MODM 生物医药多域数据治理与模型映射工作台 (v3.0)</title>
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

  /* Dynamic 4 KPI Strip */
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
  .kpi-val { font-size: 21px; font-weight: 800; color: #fff; margin: 2px 0; font-variant-numeric: tabular-nums; }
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

  /* Secondary 2-Tab Subnav */
  .ef-subnav {
    display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px;
    margin-bottom: 18px; padding: 8px; background: #e2e8f0; border-radius: 14px;
  }
  .ef-sub-btn {
    border: 1.5px solid transparent; background: rgba(255,255,255,0.72); cursor: pointer;
    padding: 11px 16px; border-radius: 10px; color: var(--ink-2);
    transition: all .15s ease; text-align: left;
    display: flex; align-items: center; justify-content: space-between; gap: 8px;
  }
  .ef-sub-btn:hover { background: #fff; color: var(--blue); border-color: #93c5fd; }
  .ef-sub-btn.active {
    background: #fff; color: var(--blue); border-color: var(--blue);
    box-shadow: 0 3px 10px rgba(37,99,235,0.14);
  }
  .ef-sub-left { display: flex; align-items: center; gap: 8px; font-size: 14.5px; font-weight: 800; }
  .tab-num { font-size: 11px; font-weight: 800; padding: 2px 7px; border-radius: 6px; background: #f1f5f9; color: #475569; }
  .ef-sub-btn.active .tab-num { background: #eff6ff; color: var(--blue); }
  .tab-tag { font-size: 11px; padding: 2px 9px; border-radius: 999px; font-weight: 700; background: #f1f5f9; color: #475569; white-space: nowrap; }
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
    padding: 10px 12px; border-bottom: 1px solid var(--line); white-space: nowrap;
  }
  td { padding: 10px 12px; border-bottom: 1px solid #f1f5f9; vertical-align: middle; }
  tr:last-child td { border-bottom: none; }
  tbody tr:hover { background: #f8fbff; }

  /* Sankey */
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

  /* Unified Mapping Stage */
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
    display: grid; grid-template-columns: 1fr 205px 1.25fr; gap: 8px;
    font-size: 11.5px; font-weight: 700; color: var(--muted);
    padding: 0 8px 8px; border-bottom: 1px solid var(--line);
  }
  .map-rows { display: flex; flex-direction: column; }
  .map-item { border-bottom: 1px dashed #e2e8f0; padding: 8px 4px; }
  .map-item:last-child { border-bottom: none; }
  .map-row {
    display: grid; grid-template-columns: 1fr 205px 1.25fr; gap: 8px; align-items: center;
  }
  .map-node {
    background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 9px;
    padding: 8px 11px; transition: all .15s; min-width: 0;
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
    border-radius: 6px; font-size: 11px; padding: 2px 9px; cursor: pointer; font-weight: 600;
  }
  .btn-mini:hover { border-color: var(--blue); color: var(--blue); background: #eff6ff; }
  .map-detail-box {
    display: none; margin-top: 7px; padding: 8px 12px; border-radius: 8px;
    background: #f8fafc; font-size: 12px; color: var(--ink-2); line-height: 1.6;
  }
  .map-detail-box.open { display: block; }

  @media (max-width: 1180px) {
    .hero-top { flex-wrap: wrap; }
    .hero-meta { align-items: flex-start; text-align: left; }
    .kpi-strip { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .nav-inner, .ef-subnav { grid-template-columns: 1fr; }
    .map-grid-head, .map-row { grid-template-columns: 1fr; }
  }
</style>
</head>
<body>

<header class="hero">
  <div class="hero-top">
    <div class="hero-title">
      <h1>MODM 生物医药多域数据治理与模型映射工作台 <span class="hero-badge">v3.0 · 对齐白皮书 v0.10</span></h1>
      <div class="hero-sub">跨 A–G 主题域统一数据底座 · AI 模型数据映射（算法侧）× 非临床与临床数据治理（研发评价侧）</div>
    </div>
    <div class="hero-meta">
      <div class="pill-real">● 统一 IX.TRACE 标准契约 · 纯真实公开库</div>
      <div id="genTime" class="mono"></div>
    </div>
  </div>
  <div class="kpi-strip" id="kpiStrip"></div>
</header>

<nav class="nav-wrap">
  <div class="nav-inner">
    <button class="pillar-btn active" data-pillar="models">
      <span class="pillar-left">
        <span class="pillar-title">🧬 AI 模型数据映射（算法侧）</span>
        <span class="pillar-sub">mRNA / GluTransformer / LNP / NanoPCT / 单细胞扰动 · 跨 A/B/C/D/G 域</span>
      </span>
      <span class="pillar-tag" id="navModelsTag">5 模型 · 77 字段</span>
    </button>
    <button class="pillar-btn" data-pillar="ef">
      <span class="pillar-left">
        <span class="pillar-title">🏥 非临床与临床数据治理（研发评价侧）</span>
        <span class="pillar-sub">6 套真实公开库 · 跨 A/B/E/F/G 五大 MODM 域 · 全量 123 列直出</span>
      </span>
      <span class="pillar-tag" id="navEfPillarTag">6 库 · 210,570 行</span>
    </button>
  </div>
</nav>

<main class="container">

  <!-- ==================== PILLAR 1: AI MODELS ==================== -->
  <section id="pillar-models" class="pillar-panel active">
    <div class="card">
      <div class="card-hd">
        <div>
          <h2>AI 模型输入字段 ⇄ MODM 数据元全量映射</h2>
          <div class="desc">与非临床/临床侧共用白皮书 v0.10 <code class="mono">A.IX.TRACE</code> 统一契约；支持「全部模型」跨模全局检索</div>
        </div>
        <span class="badge b-blue mono" id="modelsHdrBadge">5 模型 · 77 字段</span>
      </div>
      <div class="sub-tabs" id="modelTabs"></div>
      <div id="modelIntroBanner" class="intro-banner"></div>
      <div class="controls">
        <select id="mDomainFilter"><option value="ALL">全部 MODM 域</option></select>
        <select id="mSubmodelFilter"><option value="ALL">全部 MODM 子模型</option></select>
        <input id="mSearch" type="text" placeholder="搜索 源字段 / 目标数据元 / 映射说明...">
        <span id="mCountBadge" class="badge b-slate"></span>
      </div>
      <div id="modelStage"></div>
    </div>
  </section>

  <!-- ==================== PILLAR 2: NONCLINICAL & CLINICAL GOVERNANCE ==================== -->
  <section id="pillar-ef" class="pillar-panel">
    <div class="ef-subnav">
      <button type="button" class="ef-sub-btn active" data-tab="t1">
        <span class="ef-sub-left"><span class="tab-num mono">01</span>🌊 数据集概览与域流向</span>
        <span class="tab-tag">L1 6 库 → L2 5 域 → L3 3 出口</span>
      </button>
      <button type="button" class="ef-sub-btn" data-tab="t2">
        <span class="ef-sub-left"><span class="tab-num mono">02</span>🔍 全量字段映射</span>
        <span class="tab-tag" id="navEfMapTag">6 库 · 123 字段</span>
      </button>
    </div>

    <!-- SUB-TAB 1: DOMAIN FLOW SANKEY + 6 DATASETS TABLE -->
    <div id="t1" class="view-panel active">
      <div class="card">
        <div class="card-hd">
          <div>
            <h2>跨主题域数据流向桑基图（L1 数据集 → L2 MODM 主题域 → L3 一源三用出口）</h2>
            <div class="desc">点击任意数据集聚焦流向；L2 各域高度严格按数据元映射使用量成比例堆叠，L2 → L3 按白皮书用途授权精准流向</div>
          </div>
          <span class="badge b-teal">跨 A / B / E / F / G 五大域</span>
        </div>
        <div class="ds-filter-bar" id="sankeyFilterBar"></div>
        <div class="sankey-box">
          <svg id="sankeySvg" viewBox="0 0 1320 430" width="100%" height="420"></svg>
        </div>
      </div>

      <div class="card">
        <div class="card-hd">
          <div>
            <h2>6 套真实公开数据集信息总览</h2>
            <div class="desc">呈现每套库的数据权威出处、原始规模及各 MODM 域数据元使用分布，点击右侧按钮直达对应全量字段映射</div>
          </div>
          <span class="badge b-blue mono">6 库 · 210,570 行 · 123 源列</span>
        </div>
        <div class="tbl-wrap">
          <table>
            <thead>
              <tr>
                <th>数据集</th><th>所属域</th><th>数据权威出处</th><th>原始规模（行 · 个体 · 编码）</th><th>MODM 域数据元使用分布</th><th>全量映射</th>
              </tr>
            </thead>
            <tbody id="dsSummaryBody"></tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- SUB-TAB 2: FULL 123 FIELD MAPPINGS -->
    <div id="t2" class="view-panel">
      <div class="card">
        <div class="card-hd">
          <div>
            <h2>非临床与临床 6 套库全量字段映射（123 列）</h2>
            <div class="desc">与 AI 模型侧采用完全一致的 <code class="mono">A.IX.TRACE</code> 动作胶囊与筛选结构；其余专属列由 <code class="mono">AUTO_SUPP</code> 无损承接</div>
          </div>
          <span class="badge b-teal mono">IX.MAP 全量直出</span>
        </div>
        <div class="sub-tabs" id="efMapTabs"></div>
        <div id="efIntroBanner" class="intro-banner"></div>
        <div class="controls">
          <select id="efDomainFilter"><option value="ALL">全部 MODM 域</option></select>
          <select id="efSubmodelFilter"><option value="ALL">全部 MODM 子模型</option></select>
          <input id="efSearch" type="text" placeholder="搜索 源列 / 目标数据元 / 映射说明...">
          <span id="efCountBadge" class="badge b-slate"></span>
        </div>
        <div id="efMapStage"></div>
      </div>
    </div>
  </section>

</main>

<script>
const PAYLOAD = __PAYLOAD_JSON__;
const fmt = n => Number(n || 0).toLocaleString('zh-CN');
const esc = s => String(s ?? '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');

const DOMAIN_META = {
  A: { name: 'A 域 · 共享基础底座', short: 'A 域', cls: 'b-blue', color: '#2563eb' },
  B: { name: 'B 域 · 生物组学与影像', short: 'B 域', cls: 'b-teal', color: '#0891b2' },
  C: { name: 'C 域 · 分子序列与处方', short: 'C 域', cls: 'b-purple', color: '#7c3aed' },
  D: { name: 'D 域 · 工艺与质量检验', short: 'D 域', cls: 'b-amber', color: '#d97706' },
  E: { name: 'E 域 · 非临床评价', short: 'E 域', cls: 'b-teal', color: '#0d9488' },
  F: { name: 'F 域 · 临床研究与安全', short: 'F 域', cls: 'b-purple', color: '#6366f1' },
  G: { name: 'G 域 · 证据与数据交换', short: 'G 域', cls: 'b-green', color: '#059669' },
  H: { name: 'H 域 · 注册文档存根', short: 'H 域', cls: 'b-slate', color: '#64748b' }
};

const IX_OP_META = {
  RETAIN: { cn: '原样保留 · RETAIN', color: '#2563eb' },
  MAP:    { cn: '术语映射 · MAP',    color: '#0d9488' },
  PARSE:  { cn: '解析拆分 · PARSE',  color: '#d97706' },
  DERIVE: { cn: '派生标定 · DERIVE', color: '#7c3aed' }
};

const LOSS_CN = {
  EXACT: 'EXACT（100% 无损可逆）',
  CONDITIONAL: 'CONDITIONAL（依赖词表/上下文还原）',
  LOSSY: 'LOSSY（单向摘要不可逆）'
};

function renderDomainBadges(domains) {
  return (domains || []).map(d => {
    const dm = DOMAIN_META[d] || { short: d + ' 域', cls: 'b-slate' };
    return `<span class="badge ${dm.cls} mono" style="margin-left:5px;">${esc(dm.short)}</span>`;
  }).join('');
}

// Header & Dynamic 4 KPIs
const k = PAYLOAD.kpi;
document.getElementById('genTime').innerHTML = `${esc(PAYLOAD.spec_version)}<br><span style="color:#64748b;">Built ${esc(PAYLOAD.generated_at)}</span>`;

function renderHeroKpis(pillar) {
  const fmOps = (PAYLOAD.five_models.summary && PAYLOAD.five_models.summary.op_counts) || {};
  const cards = pillar === 'models' ? [
    { l: '接入 AI 模型', v: `${k.ai_models_count} 大模型`, s: 'mRNA / GluTransformer / LNP / NanoPCT / 单细胞扰动' },
    { l: '全量映射字段', v: `${k.ai_models_mappings} 字段`, s: '统一遵循白皮书 v0.10 A.IX.TRACE 契约' },
    { l: '覆盖 MODM 域与实体', v: `${(k.ai_models_domains||[]).length} 大域 · ${k.ai_models_entities} 实体`, s: `${(k.ai_models_domains||[]).join(' / ')} 跨域协同消费` },
    { l: 'IX.TRACE 动作分布', v: `RETAIN ${fmOps.RETAIN||0} · MAP ${fmOps.MAP||0}`, s: `PARSE ${fmOps.PARSE||0} · DERIVE ${fmOps.DERIVE||0}` }
  ] : [
    { l: '纯真实治理总规模', v: fmt(k.total_real_records_governed), s: `${k.ef_total_datasets} 套公开库 · ${fmt(k.total_unique_subjects)} 去标识个体` },
    { l: '全量源列映射', v: `${k.ef_total_datasets} 库 · ${k.ef_total_mappings} 字段`, s: '全量直出 · 其余列 AUTO_SUPP 兜底' },
    { l: '覆盖 MODM 域与实体', v: `${(k.ef_domains||[]).length} 大域 · ${k.ef_unique_entities} 实体`, s: `${(k.ef_domains||[]).join(' / ')} 跨域落库` },
    { l: 'SEND/SDTM 导出回读', v: `${k.roundtrip_exact_match_pct.toFixed(2)}%`, s: `${fmt(k.roundtrip_total_verified_rows)} 行逐格 0 失真通过` }
  ];
  document.getElementById('kpiStrip').innerHTML = cards
    .map(x => `<div class="kpi-card"><div class="kpi-label">${x.l}</div><div class="kpi-val">${x.v}</div><div class="kpi-sub">${x.s}</div></div>`)
    .join('');
}
renderHeroKpis('models');

document.getElementById('navModelsTag').textContent = `${k.ai_models_count} 模型 · ${k.ai_models_mappings} 字段`;
document.getElementById('modelsHdrBadge').textContent = `${k.ai_models_count} 模型 · ${k.ai_models_mappings} 字段`;
document.getElementById('navEfPillarTag').textContent = `${k.ef_total_datasets} 库 · ${fmt(k.total_real_records_governed)} 行`;
document.getElementById('navEfMapTag').textContent = `${k.ef_total_datasets} 库 · ${k.ef_total_mappings} 字段`;

// Level-1 Pillar Switching
function switchPillar(pillar) {
  document.querySelectorAll('.pillar-btn').forEach(b => b.classList.toggle('active', b.dataset.pillar === pillar));
  document.querySelectorAll('.pillar-panel').forEach(p => p.classList.toggle('active', p.id === 'pillar-' + pillar));
  renderHeroKpis(pillar);
}
document.querySelectorAll('.pillar-btn').forEach(btn => btn.addEventListener('click', () => switchPillar(btn.dataset.pillar)));

// Level-2 E+F Sub-Tab Switching
function switchEfSubTab(tabId) {
  document.querySelectorAll('.ef-sub-btn').forEach(b => b.classList.toggle('active', b.dataset.tab === tabId));
  document.querySelectorAll('#pillar-ef .view-panel').forEach(p => p.classList.toggle('active', p.id === tabId));
}
document.querySelectorAll('.ef-sub-btn').forEach(btn => btn.addEventListener('click', () => switchEfSubTab(btn.dataset.tab)));

// ==================== SHARED MAPPING STAGE RENDERER ====================
function renderUnifiedMappingRows(containerEl, rows, prefix, badgeMode) {
  if (!rows.length) {
    containerEl.innerHTML = `<div style="text-align:center; padding:26px; color:var(--muted);">当前筛选下无匹配字段映射。</div>`;
    return;
  }
  containerEl.innerHTML = `
    <div class="map-grid-head">
      <div>① 原始字段与样例值</div>
      <div style="text-align:center;">A.IX.TRACE 映射动作</div>
      <div>② MODM 目标数据元（域.子模型.实体.数据元）</div>
    </div>
    <div class="map-rows">
      ${rows.map((m, i) => {
        const opMeta = IX_OP_META[m.ix_trace_op] || { cn: m.ix_trace_op || 'RETAIN', color: '#2563eb' };
        const key = `${prefix}-${i}`;
        const tagHtml = m._groupBadge
          ? `<span class="badge ${badgeMode === 'ef' ? (m._groupBadge.startsWith('E') ? 'b-teal' : 'b-purple') : 'b-purple'} mono" style="margin-right:6px;">${esc(m._groupBadge)}</span>`
          : '';
        const srcNum = String(m.src_col).includes(' · ') ? esc(m.src_col) : `${m.seq} · ${esc(m.src_col)}`;
        const valLine = m.src_val
          ? `<div class="v mono" style="color:${badgeMode==='ef'?'var(--teal)':'var(--ink-2)'};">${badgeMode==='ef'?'样例：':''}${esc(m.src_val)}</div>`
          : `<div class="v" style="color:var(--muted);">${esc(m.detail)}</div>`;
        const dstSub = m.dst_val ? `<div class="v">${esc(m.dst_val)}</div>` : '';
        return `<div class="map-item">
          <div class="map-row">
            <div class="map-node">
              <div class="k mono">${tagHtml}${srcNum}</div>
              ${valLine}
            </div>
            <div class="map-conn">
              <div class="map-conn-line">
                <svg viewBox="0 0 205 28" preserveAspectRatio="none">
                  <path class="flow-anim" d="M 6 14 L 199 14" fill="none" stroke="${opMeta.color}" stroke-width="2.5" stroke-opacity="0.8"/>
                  <circle cx="6" cy="14" r="4" fill="${opMeta.color}"/><circle cx="199" cy="14" r="4" fill="${opMeta.color}"/>
                </svg>
                <span class="map-pill" style="border:1.5px solid ${opMeta.color};">${esc(opMeta.cn)}</span>
              </div>
              <button type="button" class="btn-mini" onclick="window._toggleDet('${key}')">ⓘ 说明</button>
            </div>
            <div class="map-node dst" style="border-left:4px solid ${opMeta.color};">
              <div class="k mono">${esc(m.dst_col)}${renderDomainBadges(m.domains)}</div>
              ${dstSub}
            </div>
          </div>
          <div class="map-detail-box" id="det-${key}" style="border-left:4px solid ${opMeta.color};">
            <strong>映射说明：</strong>${esc(m.detail || '—')}<br>
            <strong>规范出处：</strong>${esc(m.source_ref || '—')} ｜ <strong>可逆度：</strong><code class="mono">${esc(LOSS_CN[m.loss_kind] || m.loss_kind || 'EXACT')}</code>
          </div>
        </div>`;
      }).join('')}
    </div>`;
}
window._toggleDet = key => {
  const el = document.getElementById('det-' + key);
  if (el) el.classList.toggle('open');
};

function populateDomainSubmodelFilters(domSel, subSel, mappings) {
  const prevDom = domSel.value || 'ALL';
  const prevSub = subSel.value || 'ALL';
  const domSet = new Set(), subSet = new Set();
  mappings.forEach(m => {
    (m.domains || []).forEach(d => domSet.add(d));
    (m.submodels || []).forEach(s => {
      if (prevDom === 'ALL' || s.startsWith(prevDom + '.')) subSet.add(s);
    });
  });
  domSel.innerHTML = `<option value="ALL">全部 MODM 域 (${domSet.size})</option>` +
    [...domSet].sort().map(d => `<option value="${d}" ${prevDom===d?'selected':''}>${esc((DOMAIN_META[d]||{name:d+' 域'}).name)}</option>`).join('');
  subSel.innerHTML = `<option value="ALL">全部 MODM 子模型 (${subSet.size})</option>` +
    [...subSet].sort().map(s => `<option value="${s}" ${prevSub===s?'selected':''}>${esc(s)}</option>`).join('');
}

// ==================== PILLAR 1: FIVE AI MODELS ====================
const FM_TABLES = PAYLOAD.five_models.tables || [];
let activeModelIdx = 0;

function renderModelTabs() {
  const wrap = document.getElementById('modelTabs');
  wrap.innerHTML = `<button type="button" class="sub-tab ${activeModelIdx===-1?'active':''}" data-idx="-1">🌐 全部模型 <span class="cnt">${k.ai_models_mappings}</span></button>` +
    FM_TABLES.map((t, i) => `<button type="button" class="sub-tab ${i===activeModelIdx?'active':''}" data-idx="${i}">${esc(t.badge)} <span class="cnt">${t.field_count}</span></button>`).join('');
  wrap.querySelectorAll('.sub-tab').forEach(b => b.addEventListener('click', () => {
    activeModelIdx = Number(b.dataset.idx);
    document.getElementById('mDomainFilter').value = 'ALL';
    document.getElementById('mSubmodelFilter').value = 'ALL';
    renderModelTabs();
    renderModelStage();
  }));
}

function renderModelStage() {
  const isAll = activeModelIdx === -1;
  let allMappings = [];
  if (isAll) {
    document.getElementById('modelIntroBanner').innerHTML = `
      <h3>全部 5 大 AI 模型字段 × MODM 数据元全局检索 <span class="badge b-blue">${k.ai_models_mappings} 字段</span></h3>
      <div class="intro-meta mono">跨模型统一检索 ｜ 覆盖域：${esc((k.ai_models_domains||[]).join(' / '))}</div>
      <div class="intro-note">支持跨 5 个模型全局检索同名字段（如 SMILES、protein_id、count），每行左侧自动标注所属模型。</div>`;
    FM_TABLES.forEach(t => (t.mappings || []).forEach(m => allMappings.push({ ...m, _groupBadge: t.badge })));
  } else {
    const ex = FM_TABLES[activeModelIdx];
    document.getElementById('modelIntroBanner').innerHTML = `
      <h3>${esc(ex.title)} <span class="badge b-blue">${ex.field_count} 字段</span></h3>
      <div class="intro-meta mono">${esc(ex.composite_path)} ｜ 覆盖域：${esc((ex.domains||[]).join(' / '))}</div>
      <div class="intro-note">${esc(ex.note)}</div>`;
    allMappings = (ex.mappings || []).map(m => ({ ...m, _groupBadge: '' }));
  }

  const domSel = document.getElementById('mDomainFilter');
  const subSel = document.getElementById('mSubmodelFilter');
  populateDomainSubmodelFilters(domSel, subSel, allMappings);
  const dF = domSel.value, sF = subSel.value, q = document.getElementById('mSearch').value.trim().toLowerCase();

  const rows = allMappings.filter(m => {
    if (dF !== 'ALL' && !(m.domains || []).includes(dF)) return false;
    if (sF !== 'ALL' && !(m.submodels || []).includes(sF)) return false;
    if (q && !(`${m._groupBadge} ${m.src_col} ${m.src_val} ${m.dst_col} ${m.dst_val} ${m.detail}`).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById('mCountBadge').textContent = `显示 ${rows.length} / ${allMappings.length} 条`;
  renderUnifiedMappingRows(document.getElementById('modelStage'), rows, `m-${activeModelIdx}`, 'model');
}

document.getElementById('mDomainFilter').addEventListener('change', () => { document.getElementById('mSubmodelFilter').value = 'ALL'; renderModelStage(); });
document.getElementById('mSubmodelFilter').addEventListener('change', renderModelStage);
document.getElementById('mSearch').addEventListener('input', renderModelStage);

// ==================== PILLAR 2: SUB-TAB 1 (DOMAIN STACK SANKEY + 6 DATASETS TABLE) ====================
const EF_TABLES = PAYLOAD.ef_governance.tables || [];
const EF_SUM = PAYLOAD.ef_governance.summary || {};
let activeSankeyDs = 'ALL';

function renderSankeyBar() {
  const bar = document.getElementById('sankeyFilterBar');
  bar.innerHTML = `<button class="ds-chip ${activeSankeyDs==='ALL'?'active':''}" data-ds="ALL">🌐 全部 6 库 (${EF_SUM.total_mappings} 源列)</button>` +
    EF_TABLES.map(t => `<button class="ds-chip ${activeSankeyDs===t.dataset_id?'active':''}" data-ds="${t.dataset_id}"><span class="dot" style="background:${t.accent}"></span>${esc(t.badge)} (${t.field_count} 列)</button>`).join('');
  bar.querySelectorAll('.ds-chip').forEach(b => b.addEventListener('click', () => {
    activeSankeyDs = b.dataset.ds; renderSankeyBar(); renderSankeySvg();
  }));
}

function renderSankeySvg() {
  const svg = document.getElementById('sankeySvg');
  const leftNodes = EF_TABLES.map((t, i) => ({ ...t, y: 28 + i * 64, h: 48 }));

  // L2: Stack used MODM domains strictly proportional to field-mapping hit count
  const domOrder = ['F', 'E', 'A', 'G', 'B'];
  const activeTables = activeSankeyDs === 'ALL' ? leftNodes : leftNodes.filter(n => n.dataset_id === activeSankeyDs);

  const globalDomHits = {};
  domOrder.forEach(d => { globalDomHits[d] = EF_SUM.domain_hits[d] || 0; });
  const totalGlobalHits = Object.values(globalDomHits).reduce((a, b) => a + b, 0) || 1;

  const activeDomHits = {};
  domOrder.forEach(d => {
    activeDomHits[d] = activeTables.reduce((s, t) => s + ((t.domain_hits && t.domain_hits[d]) || 0), 0);
  });

  // Compute proportional heights for L2 stacked domains (total usable height = 356px, gap = 8px)
  const availH = 356 - (domOrder.length - 1) * 8;
  const minH = 36;
  const rawHeights = domOrder.map(d => Math.max(minH, Math.round((globalDomHits[d] / totalGlobalHits) * availH)));
  const sumRaw = rawHeights.reduce((a, b) => a + b, 0);
  const scaleFactor = availH / sumRaw;
  let curY = 28;
  const midNodes = domOrder.map((d, idx) => {
    const h = Math.max(minH, Math.round(rawHeights[idx] * scaleFactor));
    const dm = DOMAIN_META[d];
    const node = {
      dom: d, label: dm.name, color: dm.color,
      hits: activeDomHits[d],
      entities: (EF_SUM.domain_entities_count && EF_SUM.domain_entities_count[d]) || 0,
      y: curY, h
    };
    curY += h + 8;
    return node;
  });

  const rightNodes = [
    { id: 'R_SCI', label: '① 科研分析视图', sub: '全量留痕 · 跨 A/B/E/F/G 域溯源分析', y: 34, h: 100, color: '#2563eb' },
    { id: 'R_AI',  label: '② AI 训练安全快照', sub: '授权+门禁过滤 · 含 A/B/E/F 域多模态特征', y: 158, h: 104, color: '#7c3aed' },
    { id: 'R_REG', label: '③ CTD / SEND·SDTM 出口', sub: `A/E/F/G 域合规递交 · ${fmt(k.roundtrip_total_verified_rows)} 行 100% 回读`, y: 286, h: 102, color: '#0d9488' }
  ];

  // L1 -> L2 links (dataset -> MODM domains)
  let paths = '';
  leftNodes.forEach((ln, li) => {
    const isSel = activeSankeyDs === 'ALL' || activeSankeyDs === ln.dataset_id;
    const op = isSel ? 0.52 : 0.07;
    const x1 = 278, y1 = ln.y + ln.h / 2, x2 = 515;
    midNodes.forEach(mn => {
      const cnt = (ln.domain_hits && ln.domain_hits[mn.dom]) || 0;
      if (!cnt) return;
      const w = Math.max(2, Math.min(11, cnt * 0.38));
      const y2 = mn.y + Math.min(mn.h - 10, 12 + li * ((mn.h - 20) / 6));
      paths += `<path class="flow-path ${isSel && activeSankeyDs!=='ALL'?'flow-anim':''}" d="M${x1},${y1} C${x1+105},${y1} ${x2-105},${y2} ${x2},${y2}" fill="none" stroke="${ln.accent}" stroke-width="${isSel && activeSankeyDs!=='ALL'?w+2:w}" stroke-opacity="${op}"><title>${esc(ln.badge)} → ${esc(mn.label)}：${cnt} 个源列映射</title></path>`;
    });
  });

  // L2 -> L3 links (strictly accurate per whitepaper semantics)
  // A/E/F -> all 3 outlets; B (species+WSI) -> R_SCI + R_AI (not REG tabular); G (SD/EV) -> R_SCI + R_REG (not AI features)
  const domToOutlets = {
    F: [0, 1, 2],
    E: [0, 1, 2],
    A: [0, 1, 2],
    G: [0, 2],
    B: [0, 1]
  };
  midNodes.forEach(mn => {
    const outs = domToOutlets[mn.dom] || [0];
    const hasActive = mn.hits > 0;
    const x1 = 805, x2 = 1020;
    outs.forEach((ri, oi) => {
      const r = rightNodes[ri];
      const y1 = mn.y + (mn.h / (outs.length + 1)) * (oi + 1);
      const y2 = r.y + 24 + domOrder.indexOf(mn.dom) * 12;
      const w = Math.max(2.2, Math.min(8.5, (mn.hits || 2) * 0.16));
      paths += `<path class="flow-path ${hasActive?'flow-anim':''}" d="M${x1},${y1} C${x1+95},${y1} ${x2-95},${y2} ${x2},${y2}" fill="none" stroke="${mn.color}" stroke-width="${w}" stroke-opacity="${hasActive?0.52:0.08}"><title>${esc(mn.label)} → ${esc(r.label)}</title></path>`;
    });
  });

  let boxes = '';
  leftNodes.forEach(n => {
    const isSel = activeSankeyDs === 'ALL' || activeSankeyDs === n.dataset_id;
    boxes += `<g style="cursor:pointer; opacity:${isSel?1:0.35}" onclick="window._pickSankey('${n.dataset_id}')">
      <rect x="14" y="${n.y}" width="264" height="${n.h}" rx="10" fill="#fff" stroke="${n.accent}" stroke-width="${activeSankeyDs===n.dataset_id?2.8:1.5}"/>
      <rect x="14" y="${n.y}" width="7" height="${n.h}" rx="3" fill="${n.accent}"/>
      <text x="30" y="${n.y+21}" font-size="12.5" font-weight="700" fill="#0f172a">${esc(n.badge)}</text>
      <text x="30" y="${n.y+38}" font-size="11" fill="#64748b">${fmt(n.total_rows)} 行 · ${n.field_count} 源列 · ${n.domains.join('/')}</text>
    </g>`;
  });
  midNodes.forEach(m => {
    const isCompact = m.h < 52;
    boxes += `<g style="opacity:${m.hits>0?1:0.35}">
      <rect x="515" y="${m.y}" width="290" height="${m.h}" rx="10" fill="#fff" stroke="${m.color}" stroke-width="2"/>
      <rect x="515" y="${m.y}" width="8" height="${m.h}" rx="3" fill="${m.color}"/>
      <text x="533" y="${m.y + (isCompact ? 23 : 26)}" font-size="${isCompact?12:13.5}" font-weight="800" fill="#0f172a">${esc(m.label)}</text>
      ${isCompact
        ? `<text x="793" y="${m.y+23}" text-anchor="end" font-size="11.5" font-weight="800" fill="${m.color}">${m.hits} 映射 · ${m.entities} 实体</text>`
        : `<text x="533" y="${m.y+48}" font-size="12" font-weight="800" fill="${m.color}">${m.hits} 源列映射 · ${m.entities} 个标准实体</text>
           <text x="533" y="${m.y+67}" font-size="11" fill="#64748b">子模型：${esc((EF_SUM.domain_submodels[m.dom]||[]).join(' · '))}</text>`}
    </g>`;
  });
  rightNodes.forEach(r => {
    boxes += `<g>
      <rect x="1020" y="${r.y}" width="284" height="${r.h}" rx="12" fill="#0f172a" stroke="${r.color}" stroke-width="2"/>
      <text x="1038" y="${r.y+38}" font-size="14" font-weight="800" fill="#fff">${esc(r.label)}</text>
      <text x="1038" y="${r.y+63}" font-size="11.5" fill="#cbd5e1">${esc(r.sub)}</text>
    </g>`;
  });
  const hdrs = `
    <text x="16" y="16" font-size="11" font-weight="800" fill="#64748b">L1 原始公开库（6 套真实源）</text>
    <text x="517" y="16" font-size="11" font-weight="800" fill="#64748b">L2 MODM 主题域（按数据元映射使用量堆叠）</text>
    <text x="1022" y="16" font-size="11" font-weight="800" fill="#64748b">L3 一源三用出口（按用途授权精准连线）</text>`;
  svg.innerHTML = hdrs + paths + boxes;
}
window._pickSankey = id => { activeSankeyDs = (activeSankeyDs === id ? 'ALL' : id); renderSankeyBar(); renderSankeySvg(); };

function renderDatasetSummaryTable() {
  document.getElementById('dsSummaryBody').innerHTML = EF_TABLES.map((t, idx) => {
    const domBadges = Object.entries(t.domain_hits || {}).map(([d, cnt]) => {
      const dm = DOMAIN_META[d] || { short: d + ' 域', cls: 'b-slate' };
      return `<span class="badge ${dm.cls} mono">${esc(dm.short)} ${cnt}</span>`;
    }).join(' ');
    const isE = t.short_code.startsWith('E');
    return `<tr>
      <td style="font-weight:700; color:var(--ink);">${esc(t.badge)}</td>
      <td><span class="badge ${isE?'b-teal':'b-purple'}">${esc(t.domain_label)}</span></td>
      <td style="color:var(--ink-2);">${esc(t.authority)}</td>
      <td class="mono" style="font-size:12px;"><strong>${fmt(t.total_rows)}</strong> 行 · ${fmt(t.unique_subjects)} 个体<br><span style="color:var(--muted); font-size:11px;">编码：${esc(t.encoding)}</span></td>
      <td><div style="display:flex; flex-wrap:wrap; gap:5px;">${domBadges}</div></td>
      <td><button type="button" class="btn-mini" onclick="window._jumpToEfMap(${idx})">查看 ${t.field_count} 列映射 →</button></td>
    </tr>`;
  }).join('');
}

window._jumpToEfMap = idx => {
  activeEfIdx = idx;
  document.getElementById('efDomainFilter').value = 'ALL';
  document.getElementById('efSubmodelFilter').value = 'ALL';
  renderEfMapTabs();
  renderEfMapStage();
  switchEfSubTab('t2');
};

// ==================== PILLAR 2: SUB-TAB 2 (FULL 123 FIELD MAPPINGS) ====================
let activeEfIdx = 0;

function renderEfMapTabs() {
  const wrap = document.getElementById('efMapTabs');
  wrap.innerHTML = `<button type="button" class="sub-tab ${activeEfIdx===-1?'active':''}" data-idx="-1">🌐 全部 6 库 <span class="cnt">${EF_SUM.total_mappings} 列</span></button>` +
    EF_TABLES.map((t, i) => `<button type="button" class="sub-tab ${i===activeEfIdx?'active':''}" data-idx="${i}">${esc(t.badge)} <span class="cnt">${t.field_count} 列</span></button>`).join('');
  wrap.querySelectorAll('.sub-tab').forEach(b => b.addEventListener('click', () => {
    activeEfIdx = Number(b.dataset.idx);
    document.getElementById('efDomainFilter').value = 'ALL';
    document.getElementById('efSubmodelFilter').value = 'ALL';
    renderEfMapTabs();
    renderEfMapStage();
  }));
}

function renderEfMapStage() {
  const isAll = activeEfIdx === -1;
  let allMappings = [];
  if (isAll) {
    document.getElementById('efIntroBanner').innerHTML = `
      <h3>全部 6 套真实公开库源列全局检索 <span class="badge b-teal">${EF_SUM.total_mappings} 条全量源列</span></h3>
      <div class="intro-meta">跨 A / B / E / F / G 五大 MODM 域 ｜ 共涉及 ${EF_SUM.total_unique_entities} 个标准实体</div>`;
    EF_TABLES.forEach(t => (t.mappings || []).forEach(m => allMappings.push({ ...m, _groupBadge: t.short_code })));
  } else {
    const ex = EF_TABLES[activeEfIdx];
    document.getElementById('efIntroBanner').innerHTML = `
      <h3>${esc(ex.title)} <span class="badge b-teal">${ex.field_count} 条全量源列</span></h3>
      <div class="intro-meta">${esc(ex.authority)} ｜ ${fmt(ex.total_rows)} 行 · ${fmt(ex.unique_subjects)} 个体 · 覆盖域：${esc(ex.domains.join(' / '))}</div>`;
    allMappings = (ex.mappings || []).map(m => ({ ...m, _groupBadge: '' }));
  }

  const domSel = document.getElementById('efDomainFilter');
  const subSel = document.getElementById('efSubmodelFilter');
  populateDomainSubmodelFilters(domSel, subSel, allMappings);
  const dF = domSel.value, sF = subSel.value, q = document.getElementById('efSearch').value.trim().toLowerCase();

  const rows = allMappings.filter(m => {
    if (dF !== 'ALL' && !(m.domains || []).includes(dF)) return false;
    if (sF !== 'ALL' && !(m.submodels || []).includes(sF)) return false;
    if (q && !(`${m._groupBadge} ${m.src_col} ${m.src_val} ${m.dst_col} ${m.dst_val} ${m.detail}`).toLowerCase().includes(q)) return false;
    return true;
  });
  document.getElementById('efCountBadge').textContent = `显示 ${rows.length} / ${allMappings.length} 列`;
  renderUnifiedMappingRows(document.getElementById('efMapStage'), rows, `ef-${activeEfIdx}`, 'ef');
}

document.getElementById('efDomainFilter').addEventListener('change', () => { document.getElementById('efSubmodelFilter').value = 'ALL'; renderEfMapStage(); });
document.getElementById('efSubmodelFilter').addEventListener('change', renderEfMapStage);
document.getElementById('efSearch').addEventListener('input', renderEfMapStage);

// Boot
renderModelTabs();
renderModelStage();
renderSankeyBar();
renderSankeySvg();
renderDatasetSummaryTable();
renderEfMapTabs();
renderEfMapStage();
</script>
</body>
</html>
"""


def main() -> None:
    payload = assemble_v3_payload()
    payload_str = json.dumps(payload, ensure_ascii=False).replace("</script>", "<\\/script>")
    html = HTML_TEMPLATE.replace("__PAYLOAD_JSON__", payload_str)
    OUT_HTML.write_text(html, encoding="utf-8")
    print(f"DONE! v3 payload: {OUT_PAYLOAD_PATH.name} ({OUT_PAYLOAD_PATH.stat().st_size / 1024:.1f} KB)")
    print(f"DONE! v3 HTML   : {OUT_HTML.name} ({OUT_HTML.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
