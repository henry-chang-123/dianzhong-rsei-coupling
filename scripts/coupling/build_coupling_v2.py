# -*- coding: utf-8 -*-
"""耦合协调度（2015/2020/2024，42 县）重算 + 出图用要素类。
- 输入：gdb 的 RSEI_2015/2020/2024（2020 已修正）分区均值、data 的 nightlight_*.tif 分区均值
- 公式与 build_coupling.py 一致：u、e 为年内跨县极差归一化（下限 0.01），
  C = 2√(ue)/(u+e)，T = (u+e)/2，D = √(CT)；|u−e|≤0.05 为同步协调型，u>e 为生态滞后型，否则城市化滞后型
- 输出：长表 耦合协调度_分区统计.csv、D 矩阵、宽表 耦合协调度_分县汇总.csv、要素类 耦合协调度_分县"""
import arcpy
import csv
import math
import os
from collections import Counter

GDB = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.gdb"
DATA = r"D:\zcode task1\滇中专题图\data"
OUTDIR = r"E:\知识库\Notes\遥感作业"
ZONES = os.path.join(GDB, "县级行政区42")
FC = os.path.join(GDB, "耦合协调度_分县")
CSVL = os.path.join(OUTDIR, "耦合协调度_分区统计.csv")
CSVD = os.path.join(OUTDIR, "耦合协调度_D矩阵.csv")
CSVW = os.path.join(OUTDIR, "耦合协调度_分县汇总.csv")
YEARS = (2015, 2020, 2024)
CITY = {"5301": "昆明市", "5303": "曲靖市", "5304": "玉溪市", "5323": "楚雄州"}
D_EDGES = [0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.7, 0.8, 0.9]
D_NAMES = ["极度失调", "严重失调", "中度失调", "轻度失调", "濒临失调",
           "勉强协调", "初级协调", "中级协调", "良好协调", "优质协调"]
arcpy.env.overwriteOutput = True


def zonal(ras, out):
    if arcpy.Exists(out):
        arcpy.management.Delete(out)
    arcpy.gp.ZonalStatisticsAsTable_sa(ZONES, "name", ras, out, "DATA", "MEAN")
    return {str(r[0]): float(r[1]) for r in arcpy.da.SearchCursor(out, ["name", "MEAN"])}


def norm(vals, lo=0.01):
    mn, mx = min(vals), max(vals)
    return [max(lo, (v - mn) / (mx - mn)) if mx > mn else lo for v in vals]


def dgrade(d):
    for edge, nm in zip(D_EDGES, D_NAMES):
        if d < edge:
            return nm
    return D_NAMES[-1]


res = {}
for y in YEARS:
    rsei = zonal(os.path.join(GDB, f"RSEI_{y}"), os.path.join(GDB, f"_zs_rsei_{y}"))
    nl = zonal(os.path.join(DATA, f"nightlight_{y}.tif"), os.path.join(GDB, f"_zs_nl_{y}"))
    counties = sorted(rsei)
    assert len(counties) == 42 and all(c in nl for c in counties), (len(counties), [c for c in counties if c not in nl])
    e, u = norm([rsei[c] for c in counties]), norm([nl[c] for c in counties])
    for i, c in enumerate(counties):
        C = 2 * math.sqrt(u[i] * e[i]) / (u[i] + e[i])
        T = (u[i] + e[i]) / 2
        D = math.sqrt(C * T)
        typ = "同步协调型" if abs(u[i] - e[i]) <= 0.05 else ("生态滞后型" if u[i] > e[i] else "城市化滞后型")
        res[(c, y)] = {"rsei_mean": rsei[c], "nl_mean": nl[c], "u": u[i], "e": e[i], "C": C, "T": T, "D": D,
                       "type": typ, "grade": dgrade(D)}
counties = sorted({c for c, _ in res})

# ---------- 长表 / D 矩阵（沿用原有列结构）----------
with open(CSVL, "w", encoding="utf-8-sig", newline="") as f:
    cols = ["county", "year", "rsei_mean", "nl_mean", "u", "e", "C", "T", "D", "type"]
    w = csv.writer(f)
    w.writerow(cols)
    for y in YEARS:
        for c in counties:
            r = res[(c, y)]
            w.writerow([c, y] + ["%.4f" % r[k] for k in ("rsei_mean", "nl_mean", "u", "e", "C", "T", "D")] + [r["type"]])
with open(CSVD, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["county"] + [str(y) for y in YEARS])
    for c in counties:
        w.writerow([c] + ["%.4f" % res[(c, y)]["D"] for y in YEARS])

# ---------- 宽表 ----------
head = ["县名", "州市", "D变化_2015_2024", "D变化_2020_2024", "类型变化_2015_2024"]
for k in ("RSEI均值", "夜光均值", "u", "e", "C", "T", "D", "类型", "D等级"):
    head += [f"{k}_{y}" for y in YEARS]
with arcpy.da.SearchCursor(ZONES, ["name", "adcode"]) as cur:
    city = {str(n): CITY.get(str(a)[:4], "?") for n, a in cur}
wrows = []
for c in counties:
    r15, r20, r24 = res[(c, 2015)], res[(c, 2020)], res[(c, 2024)]
    tchg = "不变" if r15["type"] == r24["type"] else r15["type"] + "→" + r24["type"]
    row = [c, city[c], "%.4f" % (r24["D"] - r15["D"]), "%.4f" % (r24["D"] - r20["D"]), tchg]
    for k in ("rsei_mean", "nl_mean", "u", "e", "C", "T", "D"):
        row += ["%.4f" % res[(c, y)][k] for y in YEARS]
    row += [res[(c, y)]["type"] for y in YEARS] + [res[(c, y)]["grade"] for y in YEARS]
    wrows.append(row)
with open(CSVW, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(head)
    w.writerows(wrows)

# ---------- 要素类 ----------
if arcpy.Exists(FC):
    arcpy.management.Delete(FC)
arcpy.management.CopyFeatures(ZONES, FC)
drop = [f.name for f in arcpy.ListFields(FC)
        if f.name not in ("OBJECTID", "Shape", "adcode", "name", "Shape_Length", "Shape_Area")]
if drop:
    arcpy.management.DeleteField(FC, drop)
flds = [["city", "TEXT"], ["D_chg_15_24", "DOUBLE"], ["D_chg_20_24", "DOUBLE"], ["type_chg", "TEXT"]]
for y in YEARS:
    flds += [[f"{k}_{y}", "DOUBLE"] for k in ("RSEI", "NL", "u", "e", "C", "T", "D")]
    flds += [[f"type_{y}", "TEXT"], [f"Dgrade_{y}", "TEXT"]]
arcpy.management.AddFields(FC, flds)
with arcpy.da.SearchCursor(FC, ["name"]) as cur:
    names = [str(r[0]) for r in cur]
with arcpy.da.UpdateCursor(FC, ["name", "city", "D_chg_15_24", "D_chg_20_24", "type_chg"]
                           + [f"{k}_{y}" for y in YEARS for k in ("RSEI", "NL", "u", "e", "C", "T", "D")]
                           + [f"{k}_{y}" for y in YEARS for k in ("type", "Dgrade")]) as cur:
    for row in cur:
        c = str(row[0])
        r = {y: res[(c, y)] for y in YEARS}
        row[1] = city[c]
        row[2] = round(r[2024]["D"] - r[2015]["D"], 4)
        row[3] = round(r[2024]["D"] - r[2020]["D"], 4)
        row[4] = "不变" if r[2015]["type"] == r[2024]["type"] else r[2015]["type"] + "→" + r[2024]["type"]
        i = 5
        for y in YEARS:
            for k in ("rsei_mean", "nl_mean", "u", "e", "C", "T", "D"):
                row[i] = round(r[y][k], 4)
                i += 1
        for y in YEARS:
            row[i] = r[y]["type"]
            row[i + 1] = r[y]["grade"]
            i += 2
        cur.updateRow(row)

# ---------- 汇总输出 ----------
for y in YEARS:
    ds = sorted((res[(c, y)]["D"], c) for c in counties)
    print(f"{y}: D min {ds[0][0]:.3f} ({ds[0][1]}) median {ds[21][0]:.3f} max {ds[-1][0]:.3f} ({ds[-1][1]})"
          f" | types {dict(Counter(res[(c, y)]['type'] for c in counties))}"
          f" | grades {dict(Counter(res[(c, y)]['grade'] for c in counties))}")
    print(f"   low3 {[(c, round(d, 3)) for d, c in ds[:3]]} | high3 {[(c, round(d, 3)) for d, c in ds[-3:]]}")
    bins = Counter(min(int(res[(c, y)]["D"] * 10), 9) for c in counties)
    print("   0.1 区间计数:", {f"{k / 10:.1f}-{(k + 1) / 10:.1f}": bins.get(k, 0) for k in range(10)})
chg = Counter(("不变" if res[(c, 2015)]["type"] == res[(c, 2024)]["type"] else res[(c, 2015)]["type"] + "→" + res[(c, 2024)]["type"]) for c in counties)
print("type change 2015->2024:", dict(chg))
dd = sorted((res[(c, 2024)]["D"] - res[(c, 2015)]["D"], c) for c in counties)
print("D change 15->24: n_up %d n_down %d | min %.3f (%s) max %.3f (%s)" % (
    sum(1 for d, _ in dd if d > 0), sum(1 for d, _ in dd if d < 0), dd[0][0], dd[0][1], dd[-1][0], dd[-1][1]))
print("fields:", [f.name for f in arcpy.ListFields(FC)])
print("COUPLING DONE")
