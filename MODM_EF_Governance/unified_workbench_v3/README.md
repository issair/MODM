# MODM 生物医药多域数据治理与模型映射工作台（v3.0 独立目录）

本目录存放 **第三版（v3.0）融合工作台** 的独立编译器、成品离线 HTML 及**跨团队统一数据契约**。  
与原完整版（`reports/modm_ef_governance_workbench.html`）及第二版（`reports/modm_unified_workbench_lite.html`）完全物理隔离、互不干扰。

---

## 一、目录文件清单

| 文件 | 作用 |
| :--- | :--- |
| `modm_unified_workbench_v3.html` | 第三版单文件离线 HTML 成品（零外部 CDN，直接双击打开） |
| `build_v3_workbench.py` | 第三版独立编译器：读取各方按统一契约产出的治理 JSON 载荷，自动汇总各域实体使用量并编译 HTML |
| `extract_five_models.py` | 过渡期适配脚本（将现有五大模型映射表转为 v3 统一 JSON 契约，待算法侧直接跑通治理产出标准 JSON 后可直接替换输入文件） |
| `README.md` | 本说明文档与**跨团队治理产物提取契约** |

---

## 二、写给同事（及其 AI 助手）：如何从你的治理产物提取网页所需信息

> **核心原则**：你不需要把原始业务数据交给我们清洗，也不需要理解或套用我们非临床/临床侧的任何私有工程规则。**只需要从你按《MODM 白皮书 v0.10》完成治理后的数据库或映射表中，提取白皮书本身就定义的标准信息**，导出为下方约定的 JSON 结构即可。其余所有前端聚合统计、域占比与可视化布局，均由网页编译器自动完成。

### 1. 你需要从治理产物里提取的最小信息集（全部源自白皮书 v0.10 原生定义）

#### A. 每个数据集 / 模型的元信息（1 条/数据集）
| 字段名 | 必填 | 含义与来源（白皮书/数据源客观信息） | 示例 |
| :--- | :---: | :--- | :--- |
| `id` | 是 | 数据集或模型唯一短编号 | `"M1"` / `"DS-RNA-01"` |
| `badge` | 是 | 展示简称（用于顶部切换标签与图表） | `"全长mRNA设计模型"` |
| `title` | 是 | 完整标题 | `"full-mRNA 字段 × MODM 数据元"` |
| `authority` | 是 | 数据权威出处（公开库名/协议或白皮书出处） | `"RefSeq / Ensembl 公开转录组基准库"` |
| `total_rows` | 推荐 | 治理入库总行数（整数，若尚未入库可填 `0`） | `120000` |
| `unique_subjects` | 推荐 | 去重样本 / 个体 / 分子数（整数） | `18500` |
| `encoding` | 可选 | 原始文件编码 | `"utf-8"` |
| `note` | 是 | 一两句话简介该数据集/模型的业务定位 | `"输入目标蛋白，生成同义密码子硬约束下的优化全长 mRNA"` |
| `target_models` | 可选 | （若后续画“数据集 → MODM 域 → 目标 AI 模型”桑基图）该数据集供给哪些 AI 模型 | `["full-mRNA", "GluTransformer"]` |

#### B. 每条字段映射记录（直接来自白皮书 `A.IX.MAP` / `A.IX.TRACE`）
| 字段名 | 必填 | 白皮书依据与取值说明 | 示例 |
| :--- | :---: | :--- | :--- |
| `seq` | 是 | 字段序号（`1, 2, 3...`） | `1` |
| `src_col` | 是 | 原始数据表中的源字段名 | `"taxonomy_id"` |
| `src_val` | 推荐 | 从原始数据抽取的 1 条代表性样例值（脱敏） | `"9606"` |
| `dst_col` | 是 | **白皮书 v0.10 四级标准路径：`域.子模型.实体.数据元`**（多目标用 `/` 分隔） | `"B.GN.TAX.TAXON_ID"` |
| `dst_val` | 推荐 | 目标数据元中文含义或标准化后的样例值 | `"分类编号"` |
| `ix_trace_op` | 是 | **白皮书 v0.10（p.457 `A.IX.TRACE`）4 选 1 原子动作**：<br>• `RETAIN`：原文无损直留<br>• `MAP`：受控术语映射或单位换算<br>• `PARSE`：字段拆分或合并解析<br>• `DERIVE`：按规则计算派生或打标 | `"MAP"` |
| `loss_kind` | 是 | **白皮书 v0.10（p.457 `A.IX.TRACE`）3 选 1 可逆度**：<br>• `EXACT`：100% 无损可逆<br>• `CONDITIONAL`：依赖词表或上下文还原<br>• `LOSSY`：多对一归并或单向摘要 | `"CONDITIONAL"` |
| `detail` | 是 | 一句话直白说明该字段的映射含义或保真要求 | `"连同 NCBI Taxonomy 分类体系版本一并保存"` |
| `source_ref` | 是 | 规范出处（白皮书章节/页码，或你自己的映射规则编号） | `"MODM 白皮书 v0.10 · 附录G p.449"` |

---

### 2. 不需要你手写、由网页脚本自动解析计算的字段
只要你按上面把 `dst_col` 规范写成 `域.子模型.实体.数据元`，以下信息**全部由 `build_v3_workbench.py` 自动计算**，无需在你的治理脚本里重复统计：
* `domains`（归属主题域，如 `["B"]`）
* `submodels`（归属逻辑子模型，如 `["B.GN"]`）
* `entities`（归属去重标准实体，如 `["B.GN.TAX"]`）
* 各 MODM 域被映射命中的总次数、各域去重实体数、以及桑基图中间层（L2）的堆叠比例与连线粗细。

---

### 3. 标准 JSON 输出模板（发给你的 AI 直接照此导出即可）

```json
{
  "schema_version": "modm-v0.10-unified-contract-v3.0",
  "tables": [
    {
      "id": "M1",
      "badge": "全长mRNA设计模型",
      "title": "full-mRNA 输入字段 × MODM 数据元",
      "authority": "RefSeq / Ensembl 公开转录组与蛋白序列库",
      "total_rows": 120000,
      "unique_subjects": 18500,
      "encoding": "utf-8",
      "note": "输入目标蛋白，在同义密码子硬约束下生成并优化全长 mRNA 序列。",
      "target_models": ["full-mRNA"],
      "mappings": [
        {
          "seq": 1,
          "src_col": "taxonomy_id",
          "src_val": "9606",
          "dst_col": "B.GN.TAX.TAXON_ID",
          "dst_val": "分类编号",
          "ix_trace_op": "MAP",
          "loss_kind": "CONDITIONAL",
          "detail": "按 NCBI Taxonomy 分类体系保存物种分类编号与版本",
          "source_ref": "MODM 白皮书 v0.10 · B/GN"
        }
      ]
    }
  ]
}
```

### 4. 本地编译命令（工作区根目录执行）
将你产出的标准 JSON 放到 `output/five_models_v3_payload.json` 后，执行下面 1 行即可重编 v3 网页：
```powershell
& ".\.venv\Scripts\python.exe" ".\MODM_EF双域清洗实践\unified_workbench_v3\build_v3_workbench.py"
```
