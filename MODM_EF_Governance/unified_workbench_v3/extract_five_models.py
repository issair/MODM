"""
MODM Unified Workbench v3 — Five AI Models Contract Normalizer

Reads the colleague's delivered contract JSON (`five_models_v3_payload.json`,
derived from her `5大模型原始统计_修正版.xlsx`), normalizes ordering & summary fields,
attaches accurate physical units for all 21 upstream data sources, and writes
`../output/five_models_v3_payload.json` for `build_v3_workbench.py`.
"""
from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path


V3_DIR = Path(__file__).resolve().parent
REPO_DIR = V3_DIR.parent
DELIVERY_JSON = (
    REPO_DIR.parent
    / "谷硅2027"
    / "MODM统一工作台_交付包_WJ"
    / "MODM统一工作台_交付包"
    / "five_models_v3_payload.json"
)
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

# Accurate physical units & clean authority names (zero parentheses) for all 21 upstream sources
SOURCE_UNIT_AUTH = {
    ("全长mRNA设计模型", "NCBI"): ("种物种", "NCBI Taxonomy"),
    ("全长mRNA设计模型", "NCBI RefSeq"): ("条转录本记录", "NCBI RefSeq"),
    ("全长mRNA设计模型", "公共实验数据整理"): ("条实验功能标签", "公共 mRNA 功能实验整合集"),
    ("LNP可电离脂质筛选", "PubChem"): ("个化合物分子", "PubChem"),
    ("LNP可电离脂质筛选", "RDKit"): ("条分子性质计算值", "RDKit 开源化学信息学计算"),
    ("LNP可电离脂质筛选", "LNPDB/COMET/LUMI/4CR"): ("条脂质处方实验记录", "LNPDB / COMET / LUMI / 4CR 公开库"),
    ("单细胞扰动响应模型", "VCC 2025 官方 competition_train.h5 obs.target_gene"): ("个细胞×基因 UMI 单元", "VCC 2025 官方 Replogle ARC_H1"),
    ("单细胞扰动响应模型", "ESM2_pert_features.pt（ESM-2 蛋白语言模型）"): ("维蛋白嵌入值", "Meta ESM-2 蛋白语言模型"),
    ("单细胞扰动响应模型", "GenePT_embedding_v2（GenePT 基因语义嵌入）"): ("维语义嵌入值", "GenePT v2 基因语义模型"),
    ("单细胞扰动响应模型", "STRING（9606.protein.links，蛋白互作）"): ("条蛋白互作边", "STRING 蛋白互作数据库"),
    ("单细胞扰动响应模型", "GSE295214 / KOLF2.1J(PRJNA1173491) / Feng(ERP165335) 三来源"): ("套公开扰动数据集", "NCBI GEO / ENA 公开扰动数据"),
    ("GluTransformer", "ARCHS4"): ("个 RNA-seq 样本", "ARCHS4"),
    ("GluTransformer", "Ensembl 107"): ("个基因/蛋白参考条目", "Ensembl 107"),
    ("GluTransformer", "GTEx"): ("条基因共表达边", "GTEx"),
    ("GluTransformer", "TCGA/ DiSignAtlas"): ("个疾病标注样本", "TCGA / DiSignAtlas"),
    ("GluTransformer", "TCGA"): ("例生存随访患者", "TCGA"),
    ("GluTransformer", "GDSC"): ("种癌细胞系", "GDSC"),
    ("GluTransformer", "LINCS"): ("条药物扰动样本", "LINCS"),
    ("GluTransformer", "DepMap"): ("个基因×细胞系评分", "DepMap"),
    ("NanoPCT", "蛋白冠文献整合数据集"): ("条颗粒-蛋白测定记录", "蛋白冠文献整合公开集"),
    ("NanoPCT", "UniProt"): ("个蛋白条目", "UniProt"),
}


def mapping_belongs_to_source(model_name: str, stat_source: str, m_source: str) -> bool:
    ms = clean_typo(m_source)
    ss = clean_typo(stat_source)
    if ms == ss:
        return True
    if model_name == "全长mRNA设计模型":
        if ss == "NCBI" and ms == "NCBI Taxonomy":
            return True
        if ss == "公共实验数据整理" and "PERSIST-S5" in ms:
            return True
    if model_name == "单细胞扰动响应模型":
        if ss.startswith("VCC 2025") and ms.startswith("VCC 2025"):
            return True
    return False

MODEL_SHORT_SRC = {
    "VCC 2025 官方 competition_train.h5 obs.target_gene": "VCC 2025 官方 competition_train.h5",
    "ESM2_pert_features.pt（ESM-2 蛋白语言模型）": "ESM2_pert_features.pt",
    "GenePT_embedding_v2（GenePT 基因语义嵌入）": "GenePT_embedding_v2",
    "STRING（9606.protein.links，蛋白互作）": "STRING（9606.protein.links）",
    "GSE295214 / KOLF2.1J(PRJNA1173491) / Feng(ERP165335) 三来源": "GSE295214 / KOLF2.1J(PRJNA1173491) / Feng(ERP165335)",
}


def normalize_dst_path(raw: str) -> str:
    s = re.sub(r"\b([A-H])\s*·\s*([A-Z]{2})\.", r"\1.\2.", str(raw or "").strip())
    # Fix whitepaper v0.10 mis-prefixed PH submodel (PH belongs to Domain A, not E)
    s = re.sub(r"\bE\.PH\.", "A.PH.", s)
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


def clean_typo(text: str) -> str:
    return str(text or "").replace("GenePT_emebdding_v2", "GenePT_embedding_v2").strip()


def clean_detail(text: str) -> str:
    s = clean_typo(text)
    # Remove redundant domain suffix tags like "；域 B/GN" already shown on target badge
    s = re.sub(r"[;；]\s*域\s*[A-H]/[A-Z]{2}(?:\s*及\s*[A-H]/[A-Z]{2})?(?:\s*或\s*[A-Z]{2})?", "", s)
    return s.strip(" ;；")


def build_spec_ref(raw_ref: str, submodels: list[str]) -> str:
    r = str(raw_ref or "").strip()
    sm_str = " / ".join(submodels) if submodels else "MODM 实体"
    m_app = re.search(r"附录\s*[A-H][^）)]*", r)
    if m_app:
        return f"MODM 白皮书 v0.10 · {m_app.group(0).strip()}"
    return f"MODM 白皮书 v0.10 · {sm_str}"


def normalize_delivery() -> dict:
    if not DELIVERY_JSON.exists():
        raise FileNotFoundError(f"Delivery JSON not found: {DELIVERY_JSON}")

    raw = json.loads(DELIVERY_JSON.read_text(encoding="utf-8"))

    # Sort tables by id (M1 -> M5)
    raw_tables = sorted(raw.get("tables", []), key=lambda x: str(x.get("id", "M9")))

    tables = []
    dom_hits: Counter[str] = Counter()
    dom_entities: dict[str, set[str]] = {}
    dom_submodels: dict[str, set[str]] = {}
    op_counts: Counter[str] = Counter()

    for t in raw_tables:
        t_doms: Counter[str] = Counter()
        t_subs: set[str] = set()
        t_ents: set[str] = set()
        rows = []

        for seq, m in enumerate(t.get("mappings", []), start=1):
            dst_full = normalize_dst_path(m.get("dst_col", ""))
            doms, subs, ents = parse_modm_refs(dst_full)
            op = m.get("ix_trace_op") or "RETAIN"
            loss_kind = m.get("loss_kind") or "EXACT"
            src_name = clean_typo(m.get("source", ""))
            op_counts[op] += 1

            for d in doms:
                dom_hits[d] += 1
                t_doms[d] += 1
            for sm in subs:
                t_subs.add(sm)
                d = sm.split(".")[0]
                dom_submodels.setdefault(d, set()).add(sm)
            for en in ents:
                t_ents.add(en)
                d = en.split(".")[0]
                dom_entities.setdefault(d, set()).add(en)

            m_id = f"{t.get('id', 'M')}-{seq:02d}"
            rows.append(
                {
                    "seq": seq,
                    "map_id": m_id,
                    "src_col": m.get("src_col", ""),
                    "src_val": str(m.get("src_val", "")),
                    "dst_col": dst_full,
                    "dst_val": m.get("dst_val", ""),
                    "ix_trace_op": op,
                    "loss_kind": loss_kind,
                    "detail": clean_detail(m.get("detail", "")),
                    "spec_ref": build_spec_ref(m.get("source_ref", ""), subs),
                    "source": src_name,
                    "quantity": str(m.get("quantity", "")),
                    "domains": doms,
                    "submodels": subs,
                    "entities": ents,
                }
            )

        tables.append(
            {
                "id": t.get("id", ""),
                "badge": t.get("badge", ""),
                "title": t.get("title", ""),
                "authority": t.get("authority", ""),
                "total_rows": t.get("total_rows", 0),
                "unique_subjects": t.get("unique_subjects", 0),
                "note": t.get("note", ""),
                "target_models": t.get("target_models", [t.get("badge", "")]),
                "field_count": len(rows),
                "domains": sorted(t_doms.keys()),
                "domain_hits": dict(sorted(t_doms.items())),
                "submodels": sorted(t_subs),
                "unique_entities_count": len(t_ents),
                "mappings": rows,
            }
        )

    # Normalize source_stats (21 rows) and bind exact source_id (S01..S21) onto all 74 mappings
    tables_by_badge = {t["badge"]: t for t in tables}
    source_stats = []
    stats_dom_hits: Counter[str] = Counter()
    total_bound = 0

    for idx, s in enumerate(raw.get("source_stats", []), start=1):
        sid = f"S{idx:02d}"
        model_name = s.get("model", "")
        src_clean = clean_typo(s.get("source", ""))
        std_lib = str(s.get("standard_lib", "") or "").strip()
        if std_lib.lower() == "null" or not std_lib:
            std_lib = "-"

        doms_dict = {k: int(v) for k, v in (s.get("domains") or {}).items() if int(v) > 0}
        for d, cnt in doms_dict.items():
            stats_dom_hits[d] += cnt

        t_obj = tables_by_badge.get(model_name, {})
        matched_rows = [
            m for m in t_obj.get("mappings", [])
            if mapping_belongs_to_source(model_name, src_clean, m.get("source", ""))
        ]
        for m in matched_rows:
            m["source_id"] = sid
        total_bound += len(matched_rows)

        unit, authority_clean = SOURCE_UNIT_AUTH.get(
            (model_name, src_clean), ("条记录", std_lib if std_lib != "-" else "公开研究数据集")
        )

        source_stats.append(
            {
                "id": sid,
                "model": model_name,
                "model_id": t_obj.get("id", ""),
                "standard_lib": std_lib,
                "authority": authority_clean,
                "source": src_clean,
                "display_source": MODEL_SHORT_SRC.get(src_clean, src_clean),
                "domains": doms_dict,
                "total": s.get("total", 0),
                "unit": unit,
                "field_count": len(matched_rows),
            }
        )

    # Hard assertion: every single one of the 74 mappings must be bound to exactly one source_id
    unbound = [
        (t["badge"], m["src_col"], m.get("source"))
        for t in tables
        for m in t["mappings"]
        if not m.get("source_id")
    ]
    assert not unbound, f"Unbound mappings found: {unbound}"
    assert total_bound == sum(t["field_count"] for t in tables), (
        f"Bound count mismatch: {total_bound} != {sum(t['field_count'] for t in tables)}"
    )

    out = {
        "schema_version": "modm-v0.10-unified-contract-v3.1",
        "summary": {
            "total_models": len(tables),
            "total_mappings": sum(t["field_count"] for t in tables),
            "total_sources": len(source_stats),
            "domain_hits": dict(sorted(dom_hits.items())),
            "stats_domain_hits": dict(sorted(stats_dom_hits.items())),
            "domain_entities_count": {k: len(v) for k, v in sorted(dom_entities.items())},
            "domain_submodels": {k: sorted(v) for k, v in sorted(dom_submodels.items())},
            "unique_submodels_count": sum(len(v) for v in dom_submodels.values()),
            "unique_entities_count": sum(len(v) for v in dom_entities.values()),
            "op_counts": dict(sorted(op_counts.items())),
        },
        "tables": tables,
        "source_stats": source_stats,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


def main() -> None:
    data = normalize_delivery()
    s = data["summary"]
    print(
        f"DONE! Normalized colleague delivery: {s['total_models']} models / {s['total_mappings']} fields / "
        f"{s['total_sources']} sources | stats_dom_hits={s['stats_domain_hits']} | entities={s['unique_entities_count']}"
    )
    for st in data["source_stats"]:
        if "TCGA" in st["source"]:
            print(f"  TCGA check: {st['source']} -> field_count={st['field_count']} | total={st['total']} {st['unit']}")


if __name__ == "__main__":
    main()
