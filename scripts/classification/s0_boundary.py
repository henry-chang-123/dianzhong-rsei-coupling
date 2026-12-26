# -*- coding: utf-8 -*-
r"""步骤 0：研究区边界 -> 供 GEE 使用的简化外扩边界（GeoJSON）。
来源：E:\知识库\Notes\遥感作业\data\边界_wgs84.json 的"滇中城市群"整体轮廓（42 县融合）。
处理：简化（容差 0.01°，约 1.1 km）+ 外扩 0.03°（约 3 km），保证分类结果完整覆盖真实边界；
真实裁切在本地用 gdb 精确边界完成。输出：data/boundary_geo.json + 边界信息 data/boundary_info.json"""
import json
import os
from shapely.geometry import shape, mapping
from pyproj import Geod

BASE = r"D:\zcode task1\rsei_clf"
SRC = r"E:\知识库\Notes\遥感作业\data\边界_wgs84.json"
os.makedirs(os.path.join(BASE, "data"), exist_ok=True)

with open(SRC, encoding="utf-8") as f:
    d = json.load(f)
feats = d["滇中城市群"]["features"]  # [[ring(exterior), ring(hole), ...], ...]，坐标为 [lon, lat] 或 [lon, lat, z]
print("features:", len(feats), [len(p) for p in feats])
polys = [__import__("shapely").Polygon(p[0], p[1:]) for p in feats]
orig = polys[0] if len(polys) == 1 else shape(mapping(__import__("shapely").union_all(polys)))
geod = Geod(ellps="WGS84")


def nvert(g):
    pts = getattr(g, "exterior", None)
    if pts is None:
        return sum(nvert(p) for p in g.geoms)
    n = len(pts.coords)
    for r in g.interiors:
        n += len(r.coords)
    return n


def area_km2(g):
    return abs(geod.geometry_area_perimeter(g)[0]) / 1e6


simp = orig.simplify(0.01, preserve_topology=True)
buf = simp.buffer(0.03)  # 外扩
print(f"原始: 顶点 {nvert(orig)}, 面积 {area_km2(orig):.1f} km^2, bounds {orig.bounds}")
print(f"简化: 顶点 {nvert(simp)}, 面积 {area_km2(simp):.1f} km^2")
print(f"外扩: 顶点 {nvert(buf)}, 面积 {area_km2(buf):.1f} km^2, bounds {buf.bounds}")
assert buf.contains(orig), "外扩边界未完全包含原始边界"
geo = mapping(buf)
if geo["type"] == "Polygon":
    geo = {"type": "MultiPolygon", "coordinates": [geo["coordinates"]]}
with open(os.path.join(BASE, "data", "boundary_geo.json"), "w", encoding="utf-8") as f:
    json.dump(geo, f)
info = {
    "src": SRC, "tolerance_deg": 0.01, "buffer_deg": 0.03,
    "vertices_orig": nvert(orig), "vertices_out": nvert(buf),
    "area_orig_km2": round(area_km2(orig), 1), "area_out_km2": round(area_km2(buf), 1),
    "bounds": [round(b, 4) for b in buf.bounds], "parts": len(geo["coordinates"]),
}
with open(os.path.join(BASE, "data", "boundary_info.json"), "w", encoding="utf-8") as f:
    json.dump(info, f, ensure_ascii=False, indent=1)
print(json.dumps(info, ensure_ascii=False))
