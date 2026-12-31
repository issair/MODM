# MODM Nonclinical (E-Domain) & Clinical (F-Domain) Data Governance Practice

面向生物医药 **MODM（Model-Oriented Data Model，面向建模的企业级逻辑数据模型，对齐白皮书 v0.10：629 实体 = 476 基本 + 118 制表 + 35 扩展）** 的非临床（E 域）与临床（F 域）双域数据治理实践仓库。  
包含 **6 套纯真实公开数据集**（压缩归档）、**双层声明式映射契约（16 条通用元规则 `mapping_principles.yaml` + 123 条全量底层字段 `field_mappings.yaml` + `AUTO_SUPP` 兜底）**、**A–E 五类争议分流与声明式裁决账本**、**已清洗成品 SQLite 数据库与建表 SQL**、**SEND / SDTM 导出回读零失真校验**，以及基于**三段式解耦**编译的**融合精简版门户网页（五大 AI 模型 77 字段 × E+F 双域治理）**与**完整深度版离线质检工作台**。

> **⚠️ 三种使用方式（请按需选择）**  
> 1. **零代码直接打开离线质检工作台（三版并行）**：  
>    - **第三版统一契约极简版（推荐新维护入口）**：打开 [`unified_workbench_v3/modm_unified_workbench_v3.html`](unified_workbench_v3/modm_unified_workbench_v3.html)（独立目录归集，统一采用白皮书 `A.IX.TRACE` 动作契约，含跨主题域堆叠桑基图、6 库总览与全量字段映射，详见 [`unified_workbench_v3/README.md`](unified_workbench_v3/README.md)）；  
>    - **第二版融合精简版（GitHub Pages `index.html` 当前入口）**：打开 [`reports/modm_unified_workbench_lite.html`](reports/modm_unified_workbench_lite.html)；  
>    - **第一版完整深度质检版（平行保留）**：打开 [`reports/modm_ef_governance_workbench.html`](reports/modm_ef_governance_workbench.html) 浏览 E+F 完整 5-Tab 详细视图；  
> 2. **直接查看已清洗好的数据库（免跑代码）**：打开 [`output/prebuilt/modm_ef_schema.sql`](output/prebuilt/modm_ef_schema.sql) 即可浏览全部 20 张表建表 SQL（含 v0.10 附录 H 扩展字段）；解压 [`output/prebuilt/modm_ef_middle_layer.db.zip`](output/prebuilt/modm_ef_middle_layer.db.zip) 即可直接用 SQLite 工具查询 210,570 条治理后记录；  
> 3. **从原始数据重新跑一遍治理并生成交互网页**：6 套原始数据集已压缩存放在 [`data/archives/`](data/archives/README_请先解压.md)（7 个 `.zip`，合计 21.62 MB），**运行脚本前请务必先执行解压**：
>    ```bash
>    python scripts/unpack_datasets.py
>    ```

---

## 一、核心实证结果（100% 纯真实公开数据，沙盒独立隔离）

| 指标 | 实测结果 | 口径说明 |
| :--- | :---: | :--- |
| **入库纯真实记录** | **210,570 条** | 非临床 E 域 `19,308` 条 + 临床 F 域 `191,262` 条（2 项演练沙盒物理隔离，不计入总数） |
| **去标识个体主索引** | **30,644 个** | 跨 6 套公开库的实验动物与临床受试者（100 + 6,835 + 3,868 + 306 + 19,435 + 100） |
| **SEND / SDTM 导出回读** | **62,027 / 62,027（100.00%）** | `E1 MI`（2,447 行）+ `F1 LB`（59,580 行）逐格比对零失真（含 `<40` 界限符与 `NULL` 保护） |
| **标准中间层与双层映射** | **20 业务表 / 16 条元规则 + 123 条全量源列** | SQLite 标准库（`ix_map` 123 行 + `AUTO_SUPP` 兜底 + F1 `PROJECTION_STATE=PARTIAL` 实证核查） |
| **融合门户与跨模型映射** | **5 大 AI 模型 / 77 字段（跨 A/B/C/D/G 域）** | 三段式解耦平行融合 `full-mRNA / GluTransformer / LNP / NanoPCT / 单细胞扰动` 至零外链单文件门户网页 |

---

## 二、从零复现指南（解压 → 治理 → 生成数据库与 HTML 工作台）

### 1. 准备 Python 环境（推荐 Python 3.10+）

```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

### 2. 解压 6 套公开数据集（必须步骤）

```bash
python scripts/unpack_datasets.py
```

该脚本会将 `data/archives/` 下的 7 个压缩包自动解压至 `.gitignore` 管理的本地 `data/raw/` 与 `data/extracted/` 目录，并核验关键文件完整性。

### 3. 运行治理流水线与工作台编译

```bash
# Step A（可选）：探查 6 套原始数据集表头、编码与脏数据画像
python scripts/probe_all_6_datasets.py

# Step B：执行 MODM E+F 双域治理（生成本地 output/modm_ef_middle_layer.db、回读 CSV 与 JSON 载荷）
python pipeline/run_modm_ef_pipeline.py

# Step C：同步展示层 JSON 并编译完整深度版工作台（生成 output/workbench_display_payload.json 与 reports/modm_ef_governance_workbench.html）
python pipeline/build_workbench_html.py

# Step D（可选，已提供展示载荷时可直接运行）：编译融合精简版门户网页（生成 reports/modm_unified_workbench_lite.html）
python pipeline/build_unified_lite_workbench.py
```

运行完成后，直接双击打开 `reports/modm_unified_workbench_lite.html`（融合精简门户版）或 `reports/modm_ef_governance_workbench.html`（完整深度 5-Tab 版）即可离线交互查看，并在 `output/modm_ef_middle_layer.db` 查看与预构建版完全一致的数据库文件。

---

## 三、内置 6 套公开真实数据集清单（位于 `data/archives/`）

| 编号 | 数据集 | 域 | 体量 | 来源与开源协议 | 核心验证场景 |
| :---: | :--- | :---: | :--- | :--- | :--- |
| **E1** | **PHUSE PDS（SEND）** | E 非临床 | `MI` 2,447 行 / 100 动物 | PHUSE 官方示例包 | SEND 标准映射、空分级禁倒填（`E-R04`）、100% 导出回读 |
| **E2** | **Open TG-GATEs** | E 非临床 | 病理 12,861 行 × WSI 52,879 行 | 日本 NBDC / NIBIOHN（CC-BY） | 日文 `cp932` 转码、4 类表内异常（36 空病变/7 组 `SP_FLG` 冲突/81 组亚部位双严重度/1 组重复）、WSI 防盲连、HCD 对照剥离 |
| **E3** | **NIH NTP / CEBS** | E 非临床 | 临检 2,000 + 器官重 2,000 行 | 美国 NIH/NIEHS（Public Domain） | 非 SEND 源 818 条单位换算、术语双轨与动物转归分母联动 |
| **F1** | **PHUSE CDISCPILOT01（SDTM）** | F 临床 | 检验 59,580 + AE 961 + SV 3,559 | CDISC / PHUSE 官方试点包 | `cp1252` 修复、`<40 mg/dL` 界限符严守 `STD_NUM=NULL`、6,129 部分日期、985 计划外访视、100% 回读 |
| **F2** | **IST International Stroke Trial** | F 临床 | 19,435 患者 × 112 列（v1 + v2） | 爱丁堡大学 DataShare（CC-BY） | 真实 III 期 RCT 双版本修订链不覆写（19,435 行 / 11 列变更）、`C/U/NA` 缺失四分法 |
| **F3** | **MIT MIMIC-IV Demo v2.2** | F 临床 | 100 例 ICU 患者 / 107,727 行检验 | MIT PhysioNet（ODbL 1.0） | 12 条 `>` 界限符、缺单位/参考范围、40,275 条检验异常严禁自动升格为不良事件（AE） |

> 注：所有数据集版权及许可均归原发布机构所有，本仓库仅收录公开可自由获取的非受限子集用于数据治理方法验证与复现研究。

---

## 四、仓库目录结构

```text
modm-ef-governance/
├── README.md                                # 本说明文档
├── index.html                               # GitHub Pages 根入口（自动跳转至融合精简版工作台）
├── requirements.txt                         # Python 依赖清单
├── .gitignore                               # 忽略解包数据、本地环境、临时缓存及内部文档
├── config/
│   ├── mapping_principles.yaml              # 通用映射元规则层（16 条，不绑定任何表头名，可供任意 AI 泛化复用）
│   ├── field_mappings.yaml                  # 全量底层具体字段映射层（123 条，覆盖 6 套库实读源列 + AUTO_SUPP 兜底）
│   └── arbitrations.yaml                    # 专家声明式裁决账本（对齐 v0.10 HP.FINAL/DQ.AUDIT，支持重洗 100 次自动重放）
├── reports/
│   ├── modm_unified_workbench_lite.html     # 融合精简版离线门户（五大 AI 模型 77 字段 × E+F 双域治理，Pages 默认入口）
│   └── modm_ef_governance_workbench.html    # 完整深度版 E+F 5-Tab 离线质检工作台（平行保留）
├── data/
│   └── archives/                            # 6 套公开数据集精简压缩包（使用前请先解压）
│       └── README_请先解压.md
├── output/
│   └── prebuilt/                            # 已清洗好的预构建成果（可直接查阅，免跑脚本）
│       ├── modm_ef_schema.sql               # 20 张核心业务表建表 SQL
│       └── modm_ef_middle_layer.db.zip      # 已清洗完整的 SQLite 数据库压缩包（解压即用）
├── scripts/
│   ├── unpack_datasets.py                   # 一键解压与完整性核验脚本
│   └── probe_all_6_datasets.py              # 6 套原始数据源探针脚本
├── pipeline/
│   ├── run_modm_ef_pipeline.py              # 核心清洗引擎（输出 SQLite、回读 CSV、治理载荷 JSON）
│   ├── build_workbench_html.py              # 第一版完整工作台编译器
│   ├── extract_five_models.py               # 第二版同事五大 AI 模型数据提取脚本
│   └── build_unified_lite_workbench.py      # 第二版融合精简门户编译器
└── unified_workbench_v3/                    # 第三版（v3.0）统一契约工作台独立目录（易维护 + 跨团队白皮书数据契约）
    ├── README.md                            # v3 说明与跨团队治理产物提取契约（可直接提供给同事或其 AI）
    ├── extract_five_models.py               # 过渡期契约适配脚本（待算法侧直接导出治理 JSON 后可替代）
    ├── build_v3_workbench.py                # v3 独立编译器（跨主题域堆叠桑基图 + 统一全量映射）
    └── modm_unified_workbench_v3.html       # v3 单文件离线 HTML 成品
```



## 开源声明与版权

本项目由 **软通动力信息技术（集团）股份有限公司（iSoftStone）** 开源并主导维护。  
Copyright © 2026 iSoftStone. All rights reserved.
