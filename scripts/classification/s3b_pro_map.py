# -*- coding: utf-8 -*-
"""步骤 3b：在 Pro 工程中新建地图"土地利用2020"与同名布局（不动既有地图；Pro 关闭时运行）。
图层：2020 年土地覆被分类栅格（唯一值 6 色）+ 市级行政边界 + 滇中城市群边界。"""
import arcpy
import os

APRX = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.aprx"
GDB = r"E:\知识库\Notes\遥感作业\MyProject1\MyProject1.gdb"
TMPP = r"D:\zcode task1\rsei_clf\data\pro_preview"
MAP, LAY = "土地利用2020", "土地利用2020"
EXT = arcpy.Extent(100.718, 23.314, 104.820, 27.052)
CLASSES = {1: ("林地", (58, 143, 58)), 2: ("灌草地", (201, 221, 138)), 3: ("耕地", (243, 212, 107)),
           4: ("水体", (91, 155, 213)), 5: ("建设用地", (232, 96, 90)), 6: ("裸地", (191, 168, 143))}
os.makedirs(TMPP, exist_ok=True)
arcpy.env.workspace = GDB

# 栅格属性表：挂上类别名称字段
ras = os.path.join(GDB, "LC2020_RF")
if not arcpy.ListFields(ras, "ClassName"):
    arcpy.management.BuildRasterAttributeTable(ras, "NONE")
    arcpy.management.AddField(ras, "ClassName", "TEXT", field_length=20)
with arcpy.da.UpdateCursor(ras, ["Value", "ClassName"]) as cur:
    for row in cur:
        row[1] = CLASSES.get(row[0], ("",))[0]
        cur.updateRow(row)
print("rat rows:", [r for r in arcpy.da.SearchCursor(ras, ["Value", "ClassName", "Count"])])

proj = arcpy.mp.ArcGISProject(APRX)
for item in proj.listMaps(MAP) + proj.listLayouts(LAY):
    proj.deleteItem(item)


def strip_basemap(m):
    for l in m.listLayers():
        if l.isBasemapLayer:
            m.removeLayer(l)


def hollow(lyr, rgb, width):
    sym = lyr.symbology
    sym.renderer.symbol.color = {"RGB": [0, 0, 0, 0]}
    sym.renderer.symbol.outlineColor = {"RGB": list(rgb) + [100]}
    sym.renderer.symbol.size = width
    lyr.symbology = sym


m = proj.createMap(MAP)
strip_basemap(m)
lyr = m.addDataFromPath(ras)
lyr.name = "2020 年土地覆被（随机森林）"
sym = lyr.symbology
c = sym.colorizer
print("colorizer:", c.type, "| field:", c.field)
assert c.type == "RasterUniqueValueColorizer"
name2rgb = {v[0]: v[1] for v in CLASSES.values()}
for it in c.groups[0].items:
    lab = it.label
    print("  before:", it.values, lab, it.color)
    if lab in name2rgb:
        it.color = {"RGB": list(name2rgb[lab]) + [100]}
lyr.symbology = sym
sym = lyr.symbology
for it in sym.colorizer.groups[0].items:
    print("  after:", it.values, it.label, it.color)

b1 = m.addDataFromPath(os.path.join(GDB, "市行政边界"))
b1.name = "市级行政边界"
hollow(b1, (110, 110, 110), 0.8)
b2 = m.addDataFromPath(os.path.join(GDB, "滇中城市群"))
b2.name = "滇中城市群边界"
hollow(b2, (40, 40, 40), 1.2)

# 布局：16 × 16.6 cm，仅图框（图例/标题由用户在 Pro 中按需添加）
lay = proj.createLayout(160, 166, "MILLIMETER", LAY)
w = 156.0
h = round(w * EXT.height / EXT.width, 2)
mf = lay.createMapFrame(arcpy.Extent(2, 2, 2 + w, 2 + h), m, "mfLC")
mf.camera.setExtent(EXT)
try:
    leg = lay.createMapSurround(arcpy.Extent(112, 112, 156, 158), "LEGEND", m, "legendLC")
    leg.title = "土地覆被类型"
    leg.fitToFrame = True
    print("legend added")
except Exception as e:
    print("legend skipped:", e)

# 预览（临时地图/布局，导出后删除，不入工程）
tm = proj.createMap("_tmpLC")
strip_basemap(tm)
for l in m.listLayers():
    tm.addLayer(l)
W = 150.0
H = round(150.0 * EXT.height / EXT.width, 1)
lo = proj.createLayout(W, H, "MILLIMETER", "_tmpLLC")
mf2 = lo.createMapFrame(arcpy.Extent(0, 0, W, H), tm, "mf")
mf2.camera.setExtent(EXT)
lo.exportToPNG(os.path.join(TMPP, "preview_lc2020.png"), 120)
lay.exportToPNG(os.path.join(TMPP, "preview_layout_lc2020.png"), 100)
proj.deleteItem(lo)
proj.deleteItem(tm)
proj.save()

p2 = arcpy.mp.ArcGISProject(APRX)
print("maps:", [mp.name for mp in p2.listMaps()], "| layouts:", [l.name for l in p2.listLayouts()])
mm = p2.listMaps(MAP)[0]
print("TOC:", [(x.name, x.visible) for x in mm.listLayers()])
print("S3B DONE")
