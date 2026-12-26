# 滇中城市群城镇化—生态环境耦合协调时空分析（2010—2024）

课程：遥感地学分析（结课论文）　作者：张子恒（泉州师范学院 资源与环境科学学院 地理科学专业）

本仓库为论文配套的代码与主要结果表，供复核与复现参考。**说明：脚本内保留了作者本机的绝对路径**
（如 `D:\zcode task1\...`、`E:\知识库\Notes\遥感作业\...`），运行前需按本机目录修改；
部分脚本为研究过程一次性脚本（含临时表名），不是通用软件包。

## 目录结构

```
scripts/
  gee/              GEE 端：RSEI 四期（2×2 分块导出）、夜间灯光、FVC、PCA 统计、RSEI 流程示例
  coupling/         耦合协调度重算、RSEI 县均值分级、论文统计数字（rs_paper_stats）
  classification/   2020 年土地覆被随机森林分类全流程（s0—s6）与 S2 验证图块准备
  figures/          论文图（FVC/箱线/技术路线/分类图/流程组图）与 Word 生成脚本
data/               主要结果表（县均值、耦合、分类面积、混淆矩阵、精度、交叉表）
```

## 主要数据源（详见论文 2.2 节）

- Landsat 5 TM / 8 OLI / 9 OLI-2 Collection 2 Level-2，2010、2015、2020、2024 年 5—10 月
- VIIRS 夜间灯光（MONTHLY_V1，2015/2020/2024 年均）、WorldPop 100 m（2010/2015/2020）
- SRTM 30 m DEM、ESA WorldCover 2020（10 m，11 类）
- Sentinel-2 MSI Level-2A（2020 生长季，用于分类独立验证判读）
- 42 个县级行政单元边界

## 主要流程（运行顺序）

1. **GEE**：`gee_export_rsei_multi.py`（RSEI 四期）→ `gee_export_nightlight.py` → `gee_export_fvc.py` →
   `gee_rsei_pca_stats.py` → `gee_export_rsei_steps.py`（RSEI 处理流程示例单景）；`compute_fvc_local.py`（FVC 本地计算）
2. **耦合与统计**：`build_coupling_v2.py` → `rsei_county_mean.py` → `rs_paper_stats.py`
3. **监督分类**：`s0_boundary.py` → `s1_samples.py` → `s2_train_classify.py` → `s2b_export_asset.py` →
   `s2c_download_drive.py` → `s3_mosaic_ingest.py` → `s3c_fill_holes.py` → `s3c2_copy_fixed.py` →
   `s3b_pro_map.py` → `s4b_s2_thumbs.py` → `make_zoom_sheets.py` → `s4c_write_interp.py` → `s5_confusion.py` → `s6_figdata.py`
4. **出图与成文**：`make_paper_figs.py`、`make_route_fig.py`、`make_lc_fig.py`、`make_lc_flow_fig.py`、
   `build_rs_paper.py`、`build_appendix.py`

## 主要结果（详见论文）

- 四期 RSEI 均值 0.540—0.579；2010—2024 年良及以上等级面积占比由 36.1% 升至 46.3%
- FVC 四期均值 0.570—0.636，与 RSEI 像元相关 0.847—0.889
- 耦合协调度 D 中位数 0.373 / 0.337 / 0.375（2015/2020/2024）；城市化滞后型 39、生态滞后型 2、同步协调型 1
- 2020 年土地覆被：林地 47.33%、灌草地 20.88%、耕地 22.91%、水体 1.33%、建设用地 3.56%、裸地 3.99%
- 随机森林留出测试 OA 80.6%（Kappa 0.765）；Sentinel-2 目视独立验证 OA 48.1%（Kappa 0.273）

## data/ 文件说明

| 文件 | 内容 |
| --- | --- |
| `rsei_county_mean.csv` | 42 县 4 期 RSEI 均值（含变化、自然断点/固定分级） |
| `coupling_county.csv` | 42 县 3 期耦合协调度 D、u/e/C/T、协调类型 |
| `lc_area_stats.json` | 2020 年土地覆被分类面积统计 |
| `rsei_lc_crosstab.csv` | 各 RSEI 等级 × 土地覆被面积（km²、%） |
| `accuracy_summary.json` | 目视独立验证精度指标（OA、Kappa、PA/UA、置信区间） |
| `cm_counts.csv` | 目视独立验证混淆矩阵（样本数） |
| `cm_holdout_worldcover.csv` | WorldCover 留出测试混淆矩阵 |
| `samples_summary.json`、`run_params.json` | 分类样本统计、随机森林参数 |

## 环境

Google Earth Engine（earthengine-api，Python 3.12，numpy/pandas/matplotlib/Pillow）；
ArcGIS Pro 3.4（arcpy、GDAL）；python-docx。
