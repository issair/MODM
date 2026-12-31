"""
MODM Unified Workbench v3 — Five AI Models Extractor (Contract-Aligned)

Reads the colleague's standalone HTML (read-only) and produces a contract-aligned
JSON payload (`../output/five_models_v3_payload.json`) that shares the exact same
field-mapping schema as the Nonclinical & Clinical Governance pillar:
  - Whitepaper v0.10 A.IX.TRACE operation: RETAIN / MAP / PARSE / DERIVE
  - Whitepaper v0.10 reversibility: EXACT / CONDITIONAL / LOSSY
  - Auto-parsed MODM domains, submodels, and entities from target path
  - Clean `source_ref` (sanitizing local Excel shorthand where applicable)
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path


V3_DIR = Path(__file__).resolve().parent
REPO_DIR = V3_DIR.parent
SRC_HTML = REPO_DIR.parent / "谷硅2027" / "MODM 五大模型_白皮书实体版.html"
OUT_JSON = REPO_DIR / "output" / "five_models_v3_payload.json"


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


def infer_ix_trace_op(item: dict) -> tuple[str, str]:
    """
    Provisional whitepaper v0.10 IX.TRACE op & loss_kind inference for the colleague's
    current static mapping table (until replaced by her own governed DB/JSON output).
    """
    txt = f"{item.get('src_col', '')} {item.get('dst_col', '')} {item.get('dst_val', '')} {item.get('detail', '')}".lower()
    if any(k in txt for k in ["阈值", "二值化", "计算", "嵌入", "余弦", "衍生", "校准", "加权融合", "模型输出", "概率", "ai.output", "ml.feature"]):
        return "DERIVE", "CONDITIONAL"
    if any(k in txt for k in ["两端", "拆", "合并", "区间", "成对", "关联", "并集"]):
        return "PARSE", "CONDITIONAL"
    if any(k in txt for k in ["受控词表", "注释", "符号", "分类", "别名", "功能组", "标签", "ph.label", "gn.annot", "gn.tax", "gn.symbol"]):
        return "MAP", "CONDITIONAL"
    return "RETAIN", "EXACT"


def clean_source_ref(trace: str, badge: str) -> str:
    t = (trace or "").strip()
    if not t or "excel" in t.lower():
        return f"模型字段映射台账（{badge}）"
    if t in {"建议落点"}:
        return "MODM v0.10 建议落点"
    if "附录" in t:
        return f"MODM 白皮书 v0.10 · {t}"
    return f"MODM v0.10 · {t}"


def extract() -> dict:
    if not SRC_HTML.exists():
        raise FileNotFoundError(f"Source HTML not found: {SRC_HTML}")
    html = SRC_HTML.read_text(encoding="utf-8")
    m = re.search(r"const\s+PAYLOAD\s*=\s*(\{.*?\});", html, flags=re.S)
    if not m:
        raise ValueError("Could not locate `const PAYLOAD = {...};` in source HTML.")

    raw = json.loads(m.group(1))
    tables = []
    dom_hits: Counter[str] = Counter()
    all_submodels: set[str] = set()
    all_entities: set[str] = set()
    op_counts: Counter[str] = Counter()

    for idx, t in enumerate(raw.get("tables", []), start=1):
        badge = t.get("badge", f"Model {idx}")
        rows = []
        t_doms: Counter[str] = Counter()
        t_subs: set[str] = set()
        for seq, item in enumerate(t.get("mappings", []), start=1):
            dst_full = normalize_dst_path(item.get("dst_col", ""))
            doms, subs, ents = parse_modm_refs(dst_full)
            op, loss_kind = infer_ix_trace_op(item)
            op_counts[op] += 1
            for d in doms:
                dom_hits[d] += 1
                t_doms[d] += 1
            t_subs.update(subs)
            all_submodels.update(subs)
            all_entities.update(ents)
            rows.append(
                {
                    "seq": seq,
                    "src_col": item.get("src_col", ""),
                    "src_val": item.get("src_val", ""),
                    "dst_col": dst_full,
                    "dst_val": item.get("dst_val", ""),
                    "ix_trace_op": op,
                    "loss_kind": loss_kind,
                    "detail": item.get("detail", ""),
                    "source_ref": clean_source_ref(item.get("trace", ""), badge),
                    "domains": doms,
                    "submodels": subs,
                    "entities": ents,
                }
            )
        tables.append(
            {
                "id": f"M{idx}",
                "badge": badge,
                "title": t.get("title", ""),
                "composite_path": t.get("composite_path", ""),
                "note": t.get("note", ""),
                "field_count": len(rows),
                "domains": sorted(t_doms.keys()),
                "domain_hits": dict(sorted(t_doms.items())),
                "submodels": sorted(t_subs),
                "mappings": rows,
            }
        )

    out = {
        "schema_version": "modm-v0.10-unified-contract-v3.0",
        "summary": {
            "total_models": len(tables),
            "total_mappings": sum(t["field_count"] for t in tables),
            "domain_hits": dict(sorted(dom_hits.items())),
            "unique_submodels_count": len(all_submodels),
            "unique_entities_count": len(all_entities),
            "op_counts": dict(sorted(op_counts.items())),
        },
        "tables": tables,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    data = extract()
    s = data["summary"]
    print(
        f"DONE! v3 Five Models extracted: {s['total_models']} models / {s['total_mappings']} fields | "
        f"domains={s['domain_hits']} | entities={s['unique_entities_count']} | ops={s['op_counts']}"
    )


if __name__ == "__main__":
    main()
