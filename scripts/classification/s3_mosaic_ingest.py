# -*- coding: utf-8 -*-
"""步骤 3：分类瓦片镶嵌 -> 按研究区裁切入库 -> 入库核对 -> 面积统计 -> 按预测类分层布设验证点 -> RSEI 交叉统计。
运行环境：ArcGIS Pro Python（arcpy + GDAL）。须在 Pro 关闭时运行。"""
import os
import csv
import json
import glob
import math

import numpy as np
from osgeo import gdal
from scipy.spatial import cKDTree
import arcpy

BASE = r"D:\zcode task1\rsei_clf"
DATA = os.path.join(BASE, "data")
GDB = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.gdb"
CLASSES = {1: "林地", 2: "灌草地", 3: "耕地", 4: "水体", 5: "建设用地", 6: "裸地"}
ALLOC = {1: 42, 2: 30, 3: 42, 4: 25, 5: 28, 6: 25}     # 各层验证点数
MIN_SP = 2000.0      # 验证点最小间距 (m)
EXCL = 1000.0        # 与训练/测试样本点的最小距离 (m)
BINS = [0, 0.2, 0.4, 0.6, 0.8, 1.01]
GRADES = ["差", "较差", "中等", "良", "优"]
M_DEG_LAT = 111132.95
M_DEG_LON = 111319.49 * math.cos(math.radians(25.18))   # 研究区中部纬度的每经度米数

# ---------- 3.1 镶嵌 ----------
tiles = sorted(glob.glob(os.path.join(DATA, "tiles_drive", "*.tif"))) or sorted(glob.glob(os.path.join(DATA, "tiles", "lc2020_r*_c*.tif")))
print("tiles:", len(tiles), [os.path.basename(t) for t in tiles])
ds0 = gdal.Open(tiles[0], gdal.GA_ReadOnly)
gt0 = ds0.GetGeoTransform()
print("tile0:", ds0.RasterXSize, ds0.RasterYSize, gt0, "nodata", ds0.GetRasterBand(1).GetNoDataValue(),
      "dtype", gdal.GetDataTypeName(ds0.GetRasterBand(1).DataType))
vrt = gdal.BuildVRT(os.path.join(DATA, "tiles.vrt"), tiles)
mosaic = os.path.join(DATA, "lc2020_rf_mosaic.tif")
if os.path.exists(mosaic):
    os.remove(mosaic)
gdal.GetDriverByName("GTiff").CreateCopy(mosaic, vrt, options=["COMPRESS=LZW"])
vrt = None
dsM = gdal.Open(mosaic)
print("mosaic:", dsM.RasterXSize, dsM.RasterYSize, dsM.GetGeoTransform())
s30 = 30.0 / 111319.49079327358

# ---------- 3.2 裁切入库（网格对齐 RSEI_2020：30 m 像元恰为 300 m 像元的 10 等分） ----------
arcpy.env.workspace = GDB
arcpy.env.overwriteOutput = True
snap = os.path.join(GDB, "RSEI_2020")
se = arcpy.Describe(snap).Extent
arcpy.env.snapRaster = snap
arcpy.env.extent = se
out = os.path.join(GDB, "LC2020_RF")
if arcpy.Exists(out):
    arcpy.management.Delete(out)
rect = f"{se.XMin} {se.YMin} {se.XMax} {se.YMax}"
# 模板用"滇中城市群"（与 RSEI 裁剪所用边界一致，完全落在 RSEI 网格范围内）；
# NO_MAINTAIN_EXTENT：输出范围取输入与模板求交后向 snapRaster 对齐，像元大小保持 30 m 不变
# （MAINTAIN_EXTENT 曾把模板 县级行政区42 超出 RSEI 范围的富源县东端也拉进来，并微调像元尺寸）
arcpy.management.Clip(mosaic, rect, out, os.path.join(GDB, "滇中城市群"), "0",
                      "ClippingGeometry", "NO_MAINTAIN_EXTENT")
arcpy.management.CalculateStatistics(out)
d = arcpy.Describe(out)
print("gdb LC2020_RF:", d.columnCount, d.rowCount, d.MeanCellWidth, d.Extent.XMin, d.Extent.YMax,
      "pixel", d.pixelType)
assert abs(d.MeanCellWidth - s30) < 1e-12, "像元大小与 GEE 30 m 网格不一致"
# 与 RSEI_2020 网格的偏移（单位：30 m 像元）
off_c = int(round((d.Extent.XMin - se.XMin) / s30))
off_r = int(round((se.YMax - d.Extent.YMax) / s30))
check_grid = {"off_c": off_c, "off_r": off_r,
              "lc_cols": int(d.columnCount), "lc_rows": int(d.rowCount),
              "rsei_x10_cols_expected": 1522 * 10, "rsei_x10_rows_expected": 1387 * 10}
print("grid offsets:", check_grid)
# GEE 30 m 网格与 RSEI 300 m 网格严格 10 等分对齐（RSEI 起点 = GEE 起点 + 106 列、111 行），
# 裁剪后起点必在同一 30 m 网格上，因此只需满足 off 为整数（由 round 保证）；分组用 (off+r)//10

# ---------- 3.3 入库核对：gdb 栅格 vs 镶嵌图同网格逐像元 ----------
A = arcpy.RasterToNumPyArray(out, nodata_to_value=0)
c0 = int(round((d.Extent.XMin - dsM.GetGeoTransform()[0]) / s30))
r0 = int(round((dsM.GetGeoTransform()[3] - d.Extent.YMax) / s30))
M = dsM.ReadAsArray(c0, r0, d.columnCount, d.rowCount)
valid = A > 0
eq = float((A[valid] == M[valid]).mean())
out_valid_in_mosaic = int((valid & (M == 0)).sum())
in_mosaic_not_gdb = int(((A == 0) & (M > 0) & (r0 + np.arange(d.rowCount)[:, None] >= 0)).sum())
check = {"gdb_vs_mosaic_equal_frac": eq, "n_valid_gdb": int(valid.sum()),
         "valid_in_gdb_but_0_in_mosaic": out_valid_in_mosaic,
         "gdb_extent": [d.Extent.XMin, d.Extent.YMin, d.Extent.XMax, d.Extent.YMax],
         "mosaic_offset": [c0, r0]}
print("ingest check:", check)
assert eq == 1.0, "入库栅格与镶嵌图不一致"

# 3.3b 导出一致性：批处理导出的分类图 vs 交互式影像分类在 679 个测试点上的取值（应完全相同，
#      证明批处理重建的森林与交互式训练的森林一致）
ip = os.path.join(DATA, "img_pred_at_test_points.csv")
if os.path.exists(ip):
    same = tot_ip = 0
    diffs = []
    for r in csv.DictReader(open(ip, encoding="utf-8-sig")):
        cc = int((float(r["lon"]) - d.Extent.XMin) / d.MeanCellWidth)
        rr = int((d.Extent.YMax - float(r["lat"])) / d.MeanCellHeight)
        v = int(M[rr, cc]) if 0 <= rr < M.shape[0] and 0 <= cc < M.shape[1] else 0
        tot_ip += 1
        if v == int(r["lc"]):
            same += 1
        else:
            diffs.append((r["sid"], r["lc"], v))
    check["batch_export_vs_interactive_at_test_points"] = f"{same}/{tot_ip}"
    check["batch_export_diffs"] = diffs[:20]
    print("batch export vs interactive image classification at test points:", f"{same}/{tot_ip}")

# ---------- 3.4 面积统计（像元面积随纬度变化：900 m^2 * cos(lat)） ----------
rows_n, cols_n = A.shape
lat_c = d.Extent.YMax - (np.arange(rows_n) + 0.5) * d.MeanCellHeight
w_lat = 900.0 * np.cos(np.radians(lat_c))
area = {}
for c, name in CLASSES.items():
    n = int((A == c).sum())
    a = float((w_lat[:, None] * (A == c)).sum() / 1e6)
    area[name] = {"pixels": n, "km2": round(a, 1)}
tot = sum(v["km2"] for v in area.values())
for v in area.values():
    v["pct"] = round(100 * v["km2"] / tot, 2)
print("area:", json.dumps(area, ensure_ascii=False))
with open(os.path.join(DATA, "lc_area_stats.json"), "w", encoding="utf-8") as f:
    json.dump({"total_km2": round(tot, 1), "classes": area}, f, ensure_ascii=False, indent=1)

# ---------- 3.5 验证点：按预测类分层随机（层内简单随机，最小间距 2 km，远离训练/测试样本 1 km） ----------
tr = []
for name in ("samples_train.csv", "samples_test.csv"):
    tr += list(csv.DictReader(open(os.path.join(DATA, name), encoding="utf-8-sig")))
tr_xy = np.array([[float(r["lon"]) * M_DEG_LON, float(r["lat"]) * M_DEG_LAT] for r in tr])
tr_tree = cKDTree(tr_xy)
rng = np.random.default_rng(2020)
val = []
for c, n in ALLOC.items():
    sub = A[::3, ::3] == c
    rr, cc = np.nonzero(sub)
    rr, cc = rr * 3, cc * 3
    order = rng.permutation(len(rr))
    acc_xy = []
    for i in order:
        r, col = rr[i], cc[i]
        lon = d.Extent.XMin + (col + 0.5) * d.MeanCellWidth
        lat = d.Extent.YMax - (r + 0.5) * d.MeanCellHeight
        xy = [lon * M_DEG_LON, lat * M_DEG_LAT]
        if len(tr_tree.query_ball_point(xy, EXCL)):
            continue
        if acc_xy:
            near = cKDTree(np.array(acc_xy)).query_ball_point(xy, MIN_SP)
            if near:
                continue
        acc_xy.append(xy)
        val.append({"lon": lon, "lat": lat, "pred": c, "row": int(r), "col": int(col)})
        if len(acc_xy) >= n:
            break
    print(f"  class {CLASSES[c]}: {len(acc_xy)} validation points", flush=True)
val.sort(key=lambda v: (v["pred"], v["lon"]))
for k, v in enumerate(val):
    v["vid"] = f"V{k+1:03d}"
with open(os.path.join(DATA, "val_points.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["vid", "lon", "lat", "pred", "row", "col"])
    w.writeheader()
    for v in val:
        w.writerow({k: (round(x, 6) if isinstance(x, float) else x) for k, x in v.items()})
print("validation points:", len(val))

# ---------- 3.6 分类 x RSEI_2020 等级 交叉统计（30 m 像元按 10x10 归入 300 m RSEI 像元） ----------
R = arcpy.RasterToNumPyArray(snap, nodata_to_value=np.nan).astype("float64")
print("RSEI shape", R.shape, "LC shape", A.shape)
grade = np.clip(np.digitize(R, BINS[1:-1]), 0, 4)      # 0..4
okR = np.isfinite(R)
Rs, Cs = R.shape
# LC 像元 (r, c) -> RSEI 像元 ( (off_r+r)//10 , (off_c+c)//10 )
ri = (off_r + np.arange(A.shape[0])) // 10
ci = (off_c + np.arange(A.shape[1])) // 10
vr = (ri >= 0) & (ri < Rs)
vc = (ci >= 0) & (ci < Cs)
G30 = np.full(A.shape, 255, np.int16)
G30[np.ix_(vr, vc)] = np.where(okR, grade, 255)[np.ix_(ri[vr], ci[vc])]
check_grid["lc_rows_in_rsei"] = int(vr.sum())
check_grid["lc_cols_in_rsei"] = int(vc.sum())
check_grid["lc_valid_in_rsei_range_frac"] = float(((A > 0) & vr[:, None] & vc[None, :]).sum() / max((A > 0).sum(), 1))
print("LC within RSEI range:", check_grid)
m = (A > 0) & (G30 < 5)
tab = np.zeros((5, 6), dtype=np.int64)
for g in range(5):
    for c in CLASSES:
        tab[g, c - 1] = int(((G30 == g) & (A == c) & m).sum())
w30 = np.repeat(w_lat, A.shape[1]).reshape(A.shape)
tabw = np.zeros((5, 6))
for g in range(5):
    for c in CLASSES:
        tabw[g, c - 1] = float((((G30 == g) & (A == c) & m) * w30).sum() / 1e6)
with open(os.path.join(DATA, "rsei_lc_crosstab.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["RSEI等级", "RSEI范围"] + [f"{CLASSES[c]}_km2" for c in CLASSES] + ["合计_km2"] + [f"{CLASSES[c]}_pct" for c in CLASSES])
    for g in range(5):
        w.writerow([GRADES[g], f"{BINS[g]:.1f}-{BINS[g+1]:.1f}"] + [round(x, 1) for x in tabw[g]] + [round(tabw[g].sum(), 1)]
                   + [round(100 * x / tabw[g].sum(), 2) for x in tabw[g]])
print("crosstab (km2):")
for g in range(5):
    print("  ", GRADES[g], np.round(tabw[g], 1), "row%:", np.round(100 * tabw[g] / tabw[g].sum(), 2))
check["grid"] = check_grid
with open(os.path.join(DATA, "ingest_check.json"), "w", encoding="utf-8") as f:
    json.dump(check, f, ensure_ascii=False, indent=1)
print("S3 DONE")
