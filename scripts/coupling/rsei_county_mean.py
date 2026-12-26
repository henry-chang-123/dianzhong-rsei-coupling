# -*- coding: utf-8 -*-
"""按县均值 RSEI 对 42 县底图做五级分级（自然断点）：
新要素类 + 工程内新地图（组图层四期）+ 预览图。Pro 关闭时才写 .aprx。"""
import arcpy
import os
import csv

GDB = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.gdb"
APRX = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.aprx"
FIGDIR = r"E:\知识库\Notes\遥感作业\figs"
CSVPATH = r"E:\知识库\Notes\遥感作业\RSEI_县均值分级.csv"
LXPATH = r"E:\知识库\Notes\遥感作业\MyProject1\县均值RSEI分级.lyrx"
PNGPATH = os.path.join(FIGDIR, "预览_县均值RSEI分级.png")
MAPNAME = "滇中_县均值RSEI"
YEARS = (2010, 2015, 2020, 2024)
FC = os.path.join(GDB, "县均值RSEI分级")
zones = os.path.join(GDB, "县级行政区42")
CITY = {"5301": "昆明市", "5303": "曲靖市", "5304": "玉溪市", "5323": "楚雄州"}
RAMP = [(218, 84, 66), (244, 160, 82), (250, 230, 120), (160, 208, 118), (70, 160, 78)]  # 低→高：红→绿（classBreaks[0] 是最低级）
LVLS = ["低", "较低", "中等", "较高", "高"]
GRADES = ["差", "较差", "中等", "良", "优"]  # 0.2 等间隔固定级（与像元分级同口径）
arcpy.env.overwriteOutput = True
os.makedirs(FIGDIR, exist_ok=True)


def jenks(vals, k=5):
    """Fisher 最优分组（即 Jenks 自然断点），返回各级上界。"""
    v = sorted(vals)
    n = len(v)
    S, Q = [0.0], [0.0]
    for x in v:
        S.append(S[-1] + x)
        Q.append(Q[-1] + x * x)

    def ss(i, j):
        return Q[j] - Q[i] - (S[j] - S[i]) ** 2 / (j - i)

    INF = float("inf")
    D = [[INF] * (n + 1) for _ in range(k + 1)]
    B = [[0] * (n + 1) for _ in range(k + 1)]
    D[0][0] = 0.0
    for c in range(1, k + 1):
        for j in range(c, n + 1):
            for i in range(c - 1, j):
                t = D[c - 1][i] + ss(i, j)
                if t < D[c][j]:
                    D[c][j], B[c][j] = t, i
    out, j = [], n
    for c in range(k, 1, -1):
        j = B[c][j]
        out.append(v[j - 1])
    return out[::-1] + [v[-1]]


def set_outline(symobj, rgb, width):
    symobj.outlineColor = {"RGB": list(rgb) + [100]}
    try:
        symobj.size = width
    except Exception as e:
        print("  outline size not set:", str(e)[:60])


# ---------- 1 分区均值 ----------
mean = {y: {} for y in YEARS}
for y in YEARS:
    tab = os.path.join(GDB, f"_zm_rsei{y}")
    if arcpy.Exists(tab):
        arcpy.management.Delete(tab)
    arcpy.sa.ZonalStatisticsAsTable(zones, "name", os.path.join(GDB, f"RSEI_{y}"), tab, "DATA", "MEAN")
    with arcpy.da.SearchCursor(tab, ["name", "MEAN", "COUNT"]) as cur:
        for nm, m, c in cur:
            mean[y][str(nm)] = (float(m), int(c))
    vals = [v[0] for v in mean[y].values()]
    print(y, "counties:", len(mean[y]), "min %.4f max %.4f" % (min(vals), max(vals)),
          "| fixed-grade counts:", [sum(1 for v in vals if (0 if v <= 0.2 else 1 if v <= 0.4 else 2 if v <= 0.6 else 3 if v <= 0.8 else 4) == g) for g in range(5)])

# ---------- 2 新要素类（不动原县界） ----------
if arcpy.Exists(FC):
    arcpy.management.Delete(FC)
arcpy.management.CopyFeatures(zones, FC)
drop = [f.name for f in arcpy.ListFields(FC)
        if f.name not in ("OBJECTID", "Shape", "adcode", "name", "Shape_Length", "Shape_Area")]
if drop:
    arcpy.management.DeleteField(FC, drop)
flds = [["city", "TEXT"], ["chg_10_24", "DOUBLE"]]
flds += [[f"RSEI_{y}", "DOUBLE"] for y in YEARS]
flds += [[f"lvl_{y}", "TEXT"] for y in YEARS]
flds += [[f"grade_{y}", "TEXT"] for y in YEARS]
arcpy.management.AddFields(FC, flds)

names = sorted(mean[2015])
with arcpy.da.UpdateCursor(FC, ["adcode", "name"] + [f"RSEI_{y}" for y in YEARS] + ["city", "chg_10_24"]) as cur:
    for row in cur:
        nm = str(row[1])
        if nm not in mean[2015]:
            print("WARN: zone missing:", nm)
            continue
        for i, y in enumerate(YEARS):
            row[2 + i] = round(mean[y][nm][0], 4)
        row[6] = CITY.get(str(row[0])[:4], "?")
        row[7] = round(mean[2024][nm][0] - mean[2010][nm][0], 4)
        cur.updateRow(row)

# ---------- 3 地图与分级渲染 ----------
proj = arcpy.mp.ArcGISProject(APRX)
writable = not proj.isReadOnly
print("isReadOnly:", proj.isReadOnly, "| maps:", [mp.name for mp in proj.listMaps()])
m = proj.createMap(MAPNAME)


def force_breaks(lyr, ubs):
    """把断点强制设为给定值（走 CIM），返回图层上实际生效的断点。"""
    try:
        cim = lyr.getDefinition("V3")
        for cb, ub in zip(cim.renderer.breaks, ubs):
            cb.upperBound = ub
        lyr.setDefinition(cim)
    except Exception as e:
        print("  CIM manual failed:", str(e)[:80])
    got = [float(b.upperBound) for b in lyr.symbology.renderer.classBreaks]
    return got if len(got) == len(ubs) else ubs


def paint(lyr, fld):
    sym = lyr.symbology
    sym.updateRenderer("GraduatedColorsRenderer")
    sym.renderer.classificationField = fld
    sym.renderer.classificationMethod = "NaturalBreaks"
    sym.renderer.breakCount = 5
    lyr.symbology = sym
    pro = [float(b.upperBound) for b in lyr.symbology.renderer.classBreaks]
    vals = sorted(round(mean[int(fld[-4:])][n][0], 4) for n in names)  # 与要素类存储值一致（4 位小数）
    mine = jenks(vals)
    print(f"  Pro natural breaks: {['%.4f' % u for u in pro]}")
    print(f"  Fisher-Jenks      : {['%.4f' % u for u in mine]}")
    ubs = pro if len(pro) == 5 and max(abs(a - b) for a, b in zip(pro, mine)) <= 1e-9 else force_breaks(lyr, mine)
    los = [vals[0]] + ubs[:-1]
    sym = lyr.symbology
    for i, b in enumerate(sym.renderer.classBreaks):
        b.label = "%.3f – %.3f" % (los[i], ubs[i])
        b.symbol.color = {"RGB": list(RAMP[i]) + [100]}
        set_outline(b.symbol, (255, 255, 255), 0.3)
    lyr.symbology = sym
    print(f"  final: {['%.4f' % u for u in ubs]} | method={lyr.symbology.renderer.classificationMethod}")
    print("  sorted:", " ".join("%.3f" % v for v in sorted(vals)))
    return ubs


lyrs, ubs_all = {}, {}
for y in YEARS:
    lyr = m.addDataFromPath(FC)
    lyr.name = f"县均值RSEI {y}"
    print(y)
    ubs_all[y] = paint(lyr, f"RSEI_{y}")
    lyrs[y] = lyr
bnd = m.addDataFromPath(os.path.join(GDB, "市行政边界"))
bnd.name = "市级行政边界"
sym = bnd.symbology
sym.renderer.symbol.color = {"RGB": [0, 0, 0, 0]}
set_outline(sym.renderer.symbol, (90, 90, 90), 1.2)
bnd.symbology = sym

# ---------- 4 等级字段回写 + CSV ----------
def cls(v, ubs):
    for i, ub in enumerate(ubs):
        if v <= ub:
            return i
    return 4

with arcpy.da.UpdateCursor(FC, ["name"] + [f"RSEI_{y}" for y in YEARS] + [f"lvl_{y}" for y in YEARS] + [f"grade_{y}" for y in YEARS]) as cur:
    for row in cur:
        for i, y in enumerate(YEARS):
            v = row[1 + i]
            row[5 + i] = LVLS[cls(v, ubs_all[y])]
            row[9 + i] = GRADES[cls(v, [0.2, 0.4, 0.6, 0.8, 1.0])]
        cur.updateRow(row)

with arcpy.da.SearchCursor(FC, ["name", "city", "adcode"] + [f"RSEI_{y}" for y in YEARS] + ["chg_10_24"]
                      + [f"lvl_{y}" for y in YEARS] + [f"grade_{y}" for y in YEARS]) as cur:
    rows = sorted(cur, key=lambda r: (r[2], r[0]))
with open(CSVPATH, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["县名", "州市", "adcode"] + [f"RSEI_{y}" for y in YEARS] + ["chg_10_24"]
               + [f"自然断点_{y}" for y in YEARS] + [f"固定级_{y}" for y in YEARS])
    w.writerows(rows)
print("csv:", CSVPATH, len(rows))

# ---------- 5 四期预览（临时地图+内存布局，用完删除） ----------
tmaps = {}
for y in YEARS:
    tm = proj.createMap(f"_tmp{y}")
    tm.addLayer(lyrs[y])
    tm.addLayer(bnd)
    tmaps[y] = tm
lay = proj.createLayout(380, 358, "MILLIMETER", "_tmpPreview")
EXT = arcpy.Extent(100.718, 23.314, 104.820, 27.052)
W = 170.0
H = round(W * EXT.height / EXT.width, 1)
pos = {2010: (15, 185), 2015: (195, 185), 2020: (15, 12), 2024: (195, 12)}
for y in YEARS:
    x, yy = pos[y]
    mf = lay.createMapFrame(arcpy.Extent(x, yy, x + W, yy + H), tmaps[y], f"mf{y}")
    mf.camera.setExtent(EXT)
    try:
        lay.createTextElement(arcpy.Point(x, yy + H + 6), text_size=14, text_font_family="Microsoft YaHei",
                              name=f"t{y}", text=f"{y} 年 RSEI 县均值（自然断点）")
    except Exception as e:
        print("title failed:", str(e)[:100])
lay.exportToPNG(PNGPATH, 110)
print("png:", PNGPATH, "| frame", W, H)

# ---------- 6 组图层 + 保存 ----------
for y in YEARS:
    lyrs[y].visible = (y == 2024)
try:
    grp = m.createGroupLayer("县均值RSEI分级", [lyrs[y] for y in reversed(YEARS)])
    m.addLayer(bnd, "TOP")
    top = grp
except Exception as e:
    print("group failed, flat layers kept:", str(e)[:80])
    top = None
for item in [lay] + list(tmaps.values()):
    proj.deleteItem(item)
if writable:
    proj.save()
    print("APRX saved. maps:", [mp.name for mp in arcpy.mp.ArcGISProject(APRX).listMaps()])
    print("TOC of", MAPNAME, ":", [l.name for l in m.listLayers()])
else:
    if top is not None:
        arcpy.management.SaveToLayerFile(top, LXPATH)
    else:
        for y in YEARS:
            arcpy.management.SaveToLayerFile(lyrs[y], os.path.join(os.path.dirname(LXPATH), f"县均值RSEI_{y}.lyrx"))
    print("APRX read-only: saved lyrx instead")
print("DONE")
