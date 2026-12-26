# -*- coding: utf-8 -*-
"""步骤 3c-2：把填补后的 tif 原样复制回 gdb LC2020_RF（不带 env 快照，保持 15218×13870），
并重算面积统计与 RSEI 交叉表。"""
import os
import csv
import json
import time

import numpy as np
from osgeo import gdal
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
filled_tif = os.path.join(DATA, "lc2020_rf_filled.tif")
g = gdal.Open(filled_tif)
filled_shape = (g.RasterYSize, g.RasterXSize)
g = None
arcpy.env.workspace = GDB
arcpy.env.overwriteOutput = True
arcpy.ResetEnvironments()
src = os.path.join(GDB, "LC2020_RF")
d0 = arcpy.Describe(src)
if (d0.rowCount, d0.columnCount) != filled_shape:
    log("replacing mismatched gdb raster", (d0.rowCount, d0.columnCount), "->", filled_shape)
    arcpy.management.Delete(src)
    arcpy.management.CopyRaster(filled_tif, src, nodata_value="0", pixel_type="8_BIT_UNSIGNED")
    arcpy.management.CalculateStatistics(src)
d = arcpy.Describe(src)
log("gdb LC2020_RF:", d.columnCount, d.rowCount, d.MeanCellWidth, d.Extent.XMin, d.Extent.YMax)
assert (d.rowCount, d.columnCount) == filled_shape

A2 = arcpy.RasterToNumPyArray(src, nodata_to_value=0).astype(np.uint8)
XMin, YMax = d.Extent.XMin, d.Extent.YMax
cw, ch = d.MeanCellWidth, d.MeanCellHeight
log("valid", int((A2 > 0).sum()))

# 面积统计
lat_c = YMax - (np.arange(A2.shape[0]) + 0.5) * ch
w_lat = 900.0 * np.cos(np.radians(lat_c))
area = {}
for c, name in CLASSES.items():
    nn = int((A2 == c).sum())
    a = float((w_lat[:, None] * (A2 == c)).sum() / 1e6)
    area[name] = {"pixels": nn, "km2": round(a, 1)}
tot = sum(v["km2"] for v in area.values())
for v in area.values():
    v["pct"] = round(100 * v["km2"] / tot, 2)
log("area:", json.dumps(area, ensure_ascii=False))
prev = json.load(open(os.path.join(DATA, "lc_area_stats.json"), encoding="utf-8"))
json.dump({"total_km2": round(tot, 1), "classes": area,
           "filled_pixels": prev.get("filled_pixels"), "holes_pct_of_study": prev.get("holes_pct_of_study")},
          open(os.path.join(DATA, "lc_area_stats.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)

# RSEI 交叉表
R = arcpy.RasterToNumPyArray(os.path.join(GDB, "RSEI_2020"), nodata_to_value=np.nan).astype("float64")
grade = np.clip(np.digitize(R, BINS[1:-1]), 0, 4)
okR = np.isfinite(R)
Ri, Ci = R.shape
ri = np.arange(A2.shape[0]) // 10
ci = np.arange(A2.shape[1]) // 10
vr = ri < Ri
vc = ci < Ci
G30 = np.full(A2.shape, 255, np.int16)
G30[np.ix_(vr, vc)] = np.where(okR, grade, 255)[np.ix_(ri[vr], ci[vc])]
m = (A2 > 0) & (G30 < 5)
w30 = np.repeat(w_lat, A2.shape[1]).reshape(A2.shape)
tabw = np.zeros((5, 6))
for gi in range(5):
    for c in CLASSES:
        tabw[gi, c - 1] = float((((G30 == gi) & (A2 == c) & m) * w30).sum() / 1e6)
with open(os.path.join(DATA, "rsei_lc_crosstab.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["RSEI等级", "RSEI范围"] + [f"{CLASSES[c]}_km2" for c in CLASSES] + ["合计_km2"] + [f"{CLASSES[c]}_pct" for c in CLASSES])
    for gi in range(5):
        w.writerow([GRADES[gi], f"{BINS[gi]:.1f}-{BINS[gi+1]:.1f}"] + [round(x, 1) for x in tabw[gi]] + [round(tabw[gi].sum(), 1)]
                   + [round(100 * x / tabw[gi].sum(), 2) for x in tabw[gi]])
log("crosstab (filled, km2):")
for gi in range(5):
    log("  ", GRADES[gi], np.round(tabw[gi], 1), "row%:", np.round(100 * tabw[gi] / tabw[gi].sum(), 2))
log(f"S3C2 DONE [{time.time()-t0:.0f}s]")
