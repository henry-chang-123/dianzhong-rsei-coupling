# -*- coding: utf-8 -*-
"""遥感论文草版所需数字：RSEI 五级面积占比、转移矩阵、FVC 统计与相关、耦合 D 统计、县均值/夜光极值"""
import arcpy
import csv
import json
import os
import numpy as np
from collections import Counter

GDB = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.gdb"
OUT = r"D:\zcode task1\rs_paper_stats.json"
YEARS = (2010, 2015, 2020, 2024)
CLS = ["差", "较差", "中等", "良", "优"]
BINS = [0, 0.2, 0.4, 0.6, 0.8, 1.01]


def arr(name):
    a = arcpy.RasterToNumPyArray(os.path.join(GDB, name), nodata_to_value=np.nan).astype("float64")
    a[~np.isfinite(a) | (a < -1000) | (a > 100)] = np.nan
    return a


res = {}
# ---------- RSEI 五级面积占比 ----------
r = {}
for y in YEARS:
    a = arr(f"RSEI_{y}")
    v = a[np.isfinite(a)]
    r[y] = a
    cnt = [(v >= BINS[i]) & (v < BINS[i + 1]) for i in range(5)]
    props = [float(c.sum()) / v.size for c in cnt]
    res[f"proportions_{y}"] = [round(p * 100, 1) for p in props]
    res[f"rsei_stats_{y}"] = {"n": int(v.size), "mean": round(float(v.mean()), 3), "min": round(float(v.min()), 3), "max": round(float(v.max()), 3)}

# ---------- 转移矩阵 2010 -> 2024（像元）----------
a10, a24 = r[2010], r[2024]
ok = np.isfinite(a10) & np.isfinite(a24)
c10 = np.clip(np.digitize(a10[ok], BINS[1:-1]), 0, 4)
c24 = np.clip(np.digitize(a24[ok], BINS[1:-1]), 0, 4)
m = np.zeros((5, 5), dtype="int64")
for i in range(5):
    for j in range(5):
        m[i, j] = int(((c10 == i) & (c24 == j)).sum())
tot = m.sum()
res["transfer_counts"] = m.tolist()
res["transfer_pct"] = np.round(m / tot * 100, 1).tolist()
res["transfer_n"] = int(tot)
res["transfer_row_pct"] = np.round(m / m.sum(axis=1, keepdims=True) * 100, 1).tolist()

# ---------- FVC 统计 + RSEI 相关 ----------
for y in YEARS:
    f = arr(f"FVC_{y}")
    v = f[np.isfinite(f)]
    ok2 = np.isfinite(f) & np.isfinite(r[y])
    res[f"fvc_{y}"] = {"mean": round(float(v.mean()), 3), "min": round(float(v.min()), 3), "max": round(float(v.max()), 3),
                       "corr_rsei": round(float(np.corrcoef(f[ok2], r[y][ok2])[0, 1]), 3), "n": int(ok2.sum())}

# ---------- 县均值表 ----------
with open(r"E:\知识库\Notes\遥感作业\RSEI_县均值分级.csv", encoding="utf-8-sig") as fh:
    rows = list(csv.DictReader(fh))
county = {}
for y in YEARS:
    vals = sorted((float(x[f"RSEI_{y}"]), x["县名"]) for x in rows)
    county[y] = {"min": vals[:3], "max": vals[-3:], "range": [vals[0][0], vals[-1][0]],
                 "levels": dict(Counter(x[f"自然断点_{y}"] for x in rows))}
res["county"] = county
chg = sorted((float(x["chg_10_24"]), x["县名"]) for x in rows)
res["county_chg"] = {"min": chg[:3], "max": chg[-3:], "up": sum(1 for c, _ in chg if c > 0), "down": sum(1 for c, _ in chg if c < 0)}
res["county_2024_top"] = sorted(((float(x["RSEI_2024"]), x["县名"]) for x in rows), reverse=True)[:5]

# ---------- 耦合协调 ----------
with open(r"E:\知识库\Notes\遥感作业\耦合协调度_分县汇总.csv", encoding="utf-8-sig") as fh:
    wrows = list(csv.DictReader(fh))
cres = {}
for y in (2015, 2020, 2024):
    ds = np.array([float(x[f"D_{y}"]) for x in wrows])
    types = Counter(x[f"类型_{y}"] for x in wrows)
    grades = Counter(x[f"D等级_{y}"] for x in wrows)
    cres[y] = {"mean": round(float(ds.mean()), 3), "median": round(float(np.median(ds)), 3),
               "min": round(float(ds.min()), 3), "max": round(float(ds.max()), 3),
               "types": dict(types), "grades": dict(grades)}
    top = sorted(((float(x[f"D_{y}"]), x["县名"]) for x in wrows), reverse=True)[:5]
    low = sorted(((float(x[f"D_{y}"]), x["县名"]) for x in wrows))[:5]
    cres[y]["top"] = top
    cres[y]["low"] = low
res["coupling"] = cres
dchg = [float(x["D变化_2015_2024"]) for x in wrows]
res["coupling_chg"] = {"up": sum(1 for c in dchg if c > 0), "down": sum(1 for c in dchg if c < 0),
                       "min": (min(dchg), wrows[dchg.index(min(dchg))]["县名"]),
                       "max": (max(dchg), wrows[dchg.index(max(dchg))]["县名"])}
# 夜光均值（县级）
nl = {}
for y in (2015, 2020, 2024):
    vals = sorted(((float(x[f"夜光均值_{y}"]), x["县名"]) for x in wrows), reverse=True)
    nl[y] = {"top5": vals[:5], "median": round(float(np.median([v for v, _ in vals])), 3)}
res["nightlight"] = nl
# D 值按 2024 排序前 10
res["D2024_sorted"] = sorted(((float(x["D_2024"]), x["县名"]) for x in wrows), reverse=True)

# ---------- PCA 统计 ----------
pca = json.load(open(r"D:\zcode task1\滇中专题图\data\steps\rsei_pca_stats_all.json", encoding="utf-8"))
res["pca"] = {k: {"n_scenes": v["n_scenes"], "pc1_share": round(v["pc1_share"] * 100, 1),
                  "w": [round(w, 3) for w in v["w_pc1"]]} for k, v in pca.items()}

with open(OUT, "w", encoding="utf-8") as fh:
    json.dump(res, fh, ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1)[:6000])
print("SAVED", OUT)
