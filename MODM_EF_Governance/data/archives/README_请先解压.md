# 数据集压缩包说明（使用前请先解压）

> **重要提示**：为避免仓库中散落近百个小文件并便于 GitHub 克隆与分享，本目录已将 **6 套公开真实生物医药数据集** 打包为 7 个精简 `.zip` 压缩包（总计约 21 MB，单文件均小于 16 MB）。  
> **在运行探针或清洗脚本之前，请务必先执行解压！**

---

## 一键解压（推荐，跨平台自动校验）

在仓库根目录执行：

```bash
python scripts/unpack_datasets.py
```

脚本会自动将所有压缩包解压到 `.gitignore` 管理的本地 `data/raw/` 与 `data/extracted/` 目录，并自动核验关键数据文件是否齐全。

---

## 手动解压目录对照表（如不使用脚本）

| 压缩包文件名 | 解压目标目录 | 数据集说明与官方来源 |
| :--- | :--- | :--- |
| `E1_PHUSE_PDS_SEND.zip` | `data/raw/E1_PHUSE_PDS_SEND/` | PHUSE 官方 SEND 示例包（28 个文件，`mi.xpt` 2,447 行），公开测试集 |
| `E2_open_tggates_pathology.zip` | 复制到 `data/raw/E2_Open_TGGATES/open_tggates_pathology.zip` 并解压至 `data/extracted/E2_Open_TGGATES/` | 日本 NBDC / NIBIOHN Open TG-GATEs 大鼠病理（12,861 行，CC-BY） |
| `E2_open_tggates_pathological_image.zip` | 复制到 `data/raw/E2_Open_TGGATES/open_tggates_pathological_image.zip` 并解压至 `data/extracted/E2_Open_TGGATES/` | Open TG-GATEs 数字病理切片（WSI）元数据（52,879 行，CC-BY） |
| `E3_NTP_CEBS.zip` | `data/raw/E3_NTP_CEBS/` | 美国 NIH/NIEHS NTP CEBS 个体临床化学（2,000 行）与器官重（2,000 行），Public Domain |
| `F1_cdiscpilot_update2.zip` | 复制到 `data/raw/F1_PHUSE_CDISCPILOT01_SDTM/cdiscpilot_update2.zip` 并解压至 `data/extracted/F1_cdiscpilot_update2/` | PHUSE / CDISC CDISCPILOT01 SDTM 标准包（检验 59,580 行） |
| `F2_IST_Stroke_RCT_csv.zip` | 复制到 `data/raw/F2_IST_Stroke_RCT/F2_IST_Stroke_RCT_csv.zip` 并解压至 `data/extracted/F2_IST_Stroke_RCT/` | 爱丁堡大学 DataShare IST 国际卒中 III 期 RCT（19,435 例患者，v1+v2 CSV 与官方协议，CC-BY；已剔除未使用的 30 MB 扫描版方案 PDF） |
| `F3_mimic-iv-clinical-database-demo-2.2.zip` | 复制到 `data/raw/F3_MIMIC_IV_Demo/mimic-iv-clinical-database-demo-2.2.zip` 并解压至 `data/extracted/F3_MIMIC_IV_Demo/` | MIT PhysioNet MIMIC-IV Clinical Database Demo v2.2（100 例患者，`labevents` 107,727 行，ODbL 1.0） |
