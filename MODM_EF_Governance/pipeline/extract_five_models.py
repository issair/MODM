"""
Extract and normalize the 5 AI Models -> MODM Entity Mapping payload from
the colleague's standalone HTML into a decoupled read-only JSON artifact.

Input  (read-only): ../谷硅2027/MODM 五大模型_白皮书实体版.html
Output (artifact) : output/five_models_display_payload.json
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent
SRC_HTML = BASE_DIR.parent / "谷硅2027" / "MODM 五大模型_白皮书实体版.html"
OUT_JSON = BASE_DIR / "output" / "five_models_display_payload.json"


TYPE_PILL_MAP = {
    "ST.STUDY / ST.PROJECT": "b",
    "PH.LABEL / PH.SUBJECT": "a",
    "GN.REF / GN.METRIC": "b",
    "GE.VALUE.RAW": "t",
    "GE.EDGE / GE.NETWORK": "b",
    "CE.COND / CE.ARM": "g",
    "PT.SEQ / TX.REGION": "t",
    "MO.REPRESENTATION": "p",
    "FM.COMPONENT / FM.CARGO": "a",
    "MD.EXT": "b",
    "EV.ITEM / DG.SET": "r",
    "ML.FEATURE / ML.MEMBER": "p",
    "TM.CROSS": "s",
    "TM.CONVERT": "s",
    "IX.MAP": "s",
    "ID.XREF": "s",
    "ID.REV / ID.IMPACT": "s",
}


def infer_domain(dst_col: str) -> str:
    s = (dst_col or "").strip()
    m = re.match(r"^([A-H])\.", s)
    if m:
        return m.group(1)
    m2 = re.search(r"\b([A-H])\.[A-Z]{2}\.", s)
    if m2:
        return m2.group(1)
    return "OTHER"


def extract_five_models() -> dict:
    if not SRC_HTML.exists():
        raise FileNotFoundError(f"Source HTML not found: {SRC_HTML}")

    html = SRC_HTML.read_text(encoding="utf-8")
    m = re.search(r"const\s+PAYLOAD\s*=\s*(\{.*?\});", html, flags=re.S)
    if not m:
        raise ValueError("Could not locate `const PAYLOAD = {...};` in source HTML.")

    raw = json.loads(m.group(1))
    tables = raw.get("tables", [])
    types = raw.get("types", {})

    used_types: Counter[str] = Counter()
    domain_counts: Counter[str] = Counter()
    normalized_tables = []

    for idx, t in enumerate(tables, start=1):
        mappings = []
        t_domains: Counter[str] = Counter()
        for row_i, item in enumerate(t.get("mappings", []), start=1):
            dom = infer_domain(item.get("dst_col", ""))
            m_type = item.get("type", "")
            used_types[m_type] += 1
            domain_counts[dom] += 1
            t_domains[dom] += 1
            mappings.append(
                {
                    "seq": row_i,
                    "src_col": item.get("src_col", ""),
                    "src_val": item.get("src_val", ""),
                    "type": m_type,
                    "dst_col": item.get("dst_col", ""),
                    "dst_val": item.get("dst_val", ""),
                    "detail": item.get("detail", ""),
                    "trace": item.get("trace", ""),
                    "color": item.get("color", "#2563eb"),
                    "domain": dom,
                }
            )
        normalized_tables.append(
            {
                "id": f"M{idx}",
                "badge": t.get("badge", f"Model {idx}"),
                "title": t.get("title", ""),
                "source_file": t.get("source_file", ""),
                "dg_loc": t.get("dg_loc", ""),
                "composite_path": t.get("composite_path", ""),
                "rule_badge": t.get("rule_badge", ""),
                "note": t.get("note", ""),
                "field_count": len(mappings),
                "domains": sorted(t_domains.keys()),
                "mappings": mappings,
            }
        )

    pill_map = {k: TYPE_PILL_MAP.get(k, "s") for k in types.keys()}

    out = {
        "schema_version": "modm-v0.10-five-models-v1.0",
        "source_html_name": SRC_HTML.name,
        "summary": {
            "total_models": len(normalized_tables),
            "total_mappings": sum(t["field_count"] for t in normalized_tables),
            "total_type_vocab": len(types),
            "used_type_count": len(used_types),
            "domain_counts": dict(sorted(domain_counts.items())),
        },
        "tables": normalized_tables,
        "types": types,
        "pill": pill_map,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    data = extract_five_models()
    s = data["summary"]
    print(
        f"DONE! Extracted {s['total_models']} models / {s['total_mappings']} field mappings "
        f"(domains={s['domain_counts']}) -> {OUT_JSON.name} ({OUT_JSON.stat().st_size / 1024:.1f} KB)"
    )


if __name__ == "__main__":
    main()
