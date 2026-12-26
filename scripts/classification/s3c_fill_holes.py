# -*- coding: utf-8 -*-
"""步骤 3c：分类栅格空洞填补 + 重算面积统计与 RSEI 交叉表。
背景：研究区内约 2.3% 的像元因 C2 L2 反射率掩膜（暗像元 SR≤0）无分类值，集中为城镇建成区暗像元，
      在分类图上表现为内部空洞。做法：只填"不接触栅格边界的 0 值连通域"（研究区外部 0 值不动），
      赋以最近有效像元的类别（欧氏距离变换，一次完成）。
输出：data/lc2020_rf_filled.tif；替换 gdb LC2020_RF；更新 lc_area_stats.json、rsei_lc_crosstab.csv；fill_log.json"""
import os
import csv
import json
import time

import numpy as np
from osgeo import gdal
from scipy import ndimage
import arcpy

BASE = r"D:\zcode task1\rsei_clf"
DATA = os.path.join(BASE, "data")
GDB = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.gdb"
CLASSES = {1: "林地", 2: "灌草地", 3: "耕地", 4: "水体", 5: "建设用地", 6: "裸地"}
BINS = [0, 0.2, 0.4, 0.6, 0.8, 1.01]
GRADES = ["差", "较差", "中等", "良", "优"]


def log(*a):
    print(*a, flush=True)


t0 = time.time()
arcpy.env.workspace = GDB
arcpy.env.overwriteOutput = True
src = os.path.join(GDB, "LC2020_RF")
d = arcpy.Describe(src)
A = arcpy.RasterToNumPyArray(src, nodata_to_value=0).astype(np.uint8)
XMin, YMax = d.Extent.XMin, d.Extent.YMax
cw, ch = d.MeanCellWidth, d.MeanCellHeight
log("LC2020_RF:", A.shape, "valid", int((A > 0).sum()), f"[{time.time()-t0:.0f}s]")

# ---- 内部空洞识别 ----
z = (A == 0)
lab, n = ndimage.label(z)
log("label done, components:", n, f"[{time.time()-t0:.0f}s]")
border = np.unique(np.concatenate([lab[0, :], lab[-1, :], lab[:, 0], lab[:, -1]]))
border = border[border != 0]
exterior = np.isin(lab, border)
holes = z & ~exterior
n_holes = int(holes.sum())
del lab, z
n_valid = int((A > 0).sum())
log("exterior 0-px:", int(exterior.sum()), "| interior holes:", n_holes,
    f"= {100 * n_holes / (n_valid + n_holes):.2f}% of study area")

# ---- 最近有效像元填补（距离变换） ----
inds = ndimage.distance_transform_edt(A == 0, return_indices=True, return_distances=False)
log("edt done", f"[{time.time()-t0:.0f}s]")
A2 = A.copy()
A2[holes] = A[inds[0][holes], inds[1][holes]]
del inds
log("filled:", int((A2[holes] > 0).sum()), "/", n_holes, f"[{time.time()-t0:.0f}s]")

# ---- 写 filled tif ----
filled_tif = os.path.join(DATA, "lc2020_rf_filled.tif")
drv = gdal.GetDriverByName("GTiff")
out = drv.Create(filled_tif, A.shape[1], A.shape[0], 1, gdal.GDT_Byte, options=["COMPRESS=LZW"])
out.SetGeoTransform((XMin, cw, 0, YMax, 0, -ch))
out.SetProjection(gdal.Open(os.path.join(DATA, "lc2020_rf_mosaic.tif")).GetProjection())
out.GetRasterBand(1).WriteArray(A2)
out.GetRasterBand(1).SetNoDataValue(0)
out.FlushCache()
out = None
log("saved", filled_tif)

# ---- 替换 gdb LC2020_RF ----
arcpy.management.Delete(src)
arcpy.env.snapRaster = os.path.join(GDB, "RSEI_2020")
arcpy.env.extent = arcpy.Describe(os.path.join(GDB, "RSEI_2020")).Extent
arcpy.management.CopyRaster(filled_tif, src, nodata_value="0", pixel_type="8_BIT_UNSIGNED")
arcpy.management.CalculateStatistics(src)
d2 = arcpy.Describe(src)
log("gdb LC2020_RF replaced:", d2.columnCount, d2.rowCount, d2.MeanCellWidth, d2.Extent.XMin, d2.Extent.YMax)
assert d2.columnCount == A.shape[1] and d2.rowCount == A.shape[0]

# ---- 重算面积统计 ----
lat_c = YMax - (np.arange(A.shape[0]) + 0.5) * ch
w_lat = 900.0 * np.cos(np.radians(lat_c))
area = {}
for c, name in CLASSES.items():
    nn = int((A2 == c).sum())
    a = float((w_lat[:, None] * (A2 == c)).sum() / 1e6)
    area[name] = {"pixels": nn, "km2": round(a, 1)}
tot = sum(v["km2"] for v in area.values())
for v in area.values():
    v["pct"] = round(100 * v["km2"] / tot, 2)
log("area (filled):", json.dumps(area, ensure_ascii=False))
json.dump({"total_km2": round(tot, 1), "classes": area, "filled_pixels": n_holes,
           "holes_pct_of_study": round(100 * n_holes / (n_valid + n_holes), 2)},
          open(os.path.join(DATA, "lc_area_stats.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# ---- 重算 RSEI 等级 × 土地覆被 交叉表 ----
R = arcpy.RasterToNumPyArray(os.path.join(GDB, "RSEI_2020"), nodata_to_value=np.nan).astype("float64")
grade = np.clip(np.digitize(R, BINS[1:-1]), 0, 4)
okR = np.isfinite(R)
Ri, Ci = R.shape
ri = np.arange(A2.shape[0]) // 10
ci = np.arange(A2.shape[1]) // 10
vr = (ri >= 0) & (ri < Ri)
vc = (ci >= 0) & (ci < Ci)
G30 = np.full(A2.shape, 255, np.int16)
G30[np.ix_(vr, vc)] = np.where(okR, grade, 255)[np.ix_(ri[vr], ci[vc])]
m = (A2 > 0) & (G30 < 5)
w30 = np.repeat(w_lat, A2.shape[1]).reshape(A2.shape)
tabw = np.zeros((5, 6))
for g in range(5):
    for c in CLASSES:
        tabw[g, c - 1] = float((((G30 == g) & (A2 == c) & m) * w30).sum() / 1e6)
with open(os.path.join(DATA, "rsei_lc_crosstab.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["RSEI等级", "RSEI范围"] + [f"{CLASSES[c]}_km2" for c in CLASSES] + ["合计_km2"] + [f"{CLASSES[c]}_pct" for c in CLASSES])
    for g in range(5):
        w.writerow([GRADES[g], f"{BINS[g]:.1f}-{BINS[g+1]:.1f}"] + [round(x, 1) for x in tabw[g]] + [round(tabw[g].sum(), 1)]
                   + [round(100 * x / tabw[g].sum(), 2) for x in tabw[g]])
log("crosstab (filled, km2):")
for g in range(5):
    log("  ", GRADES[g], np.round(tabw[g], 1), "row%:", np.round(100 * tabw[g] / tabw[g].sum(), 2))
json.dump({"n_holes_px": n_holes, "holes_pct_study": round(100 * n_holes / (n_valid + n_holes), 2),
           "method": "nearest valid pixel (Euclidean distance transform); exterior 0s untouched"},
          open(os.path.join(DATA, "fill_log.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
log(f"S3C DONE [{time.time()-t0:.0f}s]")
