# -*- coding: utf-8 -*-
"""RSEI 处理链中间结果（以 2020 年为例）：原始单景、云掩膜、生长季中值合成、四指标、归一化与 PCA 统计量。
处理步骤与 gee_export_rsei_multi.py 完全一致，这里只是把中间量落盘，供绘制"处理流程组图"。"""
import os
import json
import time

os.environ["HTTP_PROXY"] = "http://127.0.0.1:12450"
os.environ["HTTPS_PROXY"] = "http://127.0.0.1:12450"

import ee
import requests
import numpy as np

OUT = r"D:\zcode task1\滇中专题图\data\steps"
os.makedirs(OUT, exist_ok=True)


def retry(fn, n=8, wait=10):
    for i in range(n):
        try:
            return fn()
        except Exception as e:
            print(f"retry {i+1}: {str(e)[:100]}")
            time.sleep(wait)
    raise RuntimeError("多次重试失败")


retry(lambda: ee.Initialize(project="genial-aviary-510403-d0"))

TAG, CID, D0, D1 = "2020", "LANDSAT/LC08/C02/T1_L2", "2020-05-01", "2020-10-31"
RECT = ee.Geometry.Rectangle([100.5, 23.1, 105.0, 27.25])       # 与正式计算一致（统计归一化范围用）
STUDY = ee.Geometry.Rectangle([100.718, 23.314, 104.820, 27.052])  # 出图范围 = 研究区外接矩形
SCALE = 300
BANDS = ["NDVI", "WET", "NDBSI", "LST"]


def fetch(img, name, scale, region):
    path = os.path.join(OUT, name + ".tif")
    if os.path.exists(path) and os.path.getsize(path) > 10000:
        print("  exists, skip:", name)
        return

    def _d():
        url = img.getDownloadURL({"scale": scale, "region": region, "crs": "EPSG:4326", "format": "GeoTIFF"})
        r = requests.get(url, timeout=600)
        r.raise_for_status()
        if len(r.content) < 1000:
            raise RuntimeError("content too small")
        with open(path, "wb") as f:
            f.write(r.content)
        return len(r.content)

    n = retry(_d)
    print(f"  {name}: {n/1048576:.1f} MB")


def mask_clouds(img):
    qa = img.select("QA_PIXEL")
    mask = (qa.bitwiseAnd(1 << 3).eq(0)
            .And(qa.bitwiseAnd(1 << 4).eq(0))
            .And(qa.bitwiseAnd(1 << 1).eq(0)))
    return img.updateMask(mask)


def sr_scaled(img):
    return img.select(["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]).multiply(0.0000275).add(-0.2)


col = ee.ImageCollection(CID).filterBounds(RECT).filterDate(D0, D1)
n_scenes = retry(lambda: col.size().getInfo())
print("scenes:", n_scenes)

# ---------- 1 原始单景（云量 20%~40%，便于看到云和阴影） ----------
# 选景：覆盖昆明主城、云量接近 28%（既能看到云，又不至于整景被云盖住）
pt = ee.Geometry.Point([102.83, 25.12])
scene = (col.filterBounds(pt)
         .filter(ee.Filter.gte("CLOUD_COVER", 12)).filter(ee.Filter.lte("CLOUD_COVER", 45))
         .map(lambda im: im.set("cc_dist", ee.Number(im.get("CLOUD_COVER")).subtract(28).abs()))
         .sort("cc_dist").first())
scene_info = retry(lambda: ee.Dictionary({
    "id": scene.get("system:index"),
    "date": ee.Date(scene.get("system:time_start")).format("YYYY-MM-dd"),
    "cloud_cover": scene.get("CLOUD_COVER"),
    "path": scene.get("WRS_PATH"),
    "row": scene.get("WRS_ROW"),
    "spacecraft": scene.get("SPACECRAFT_ID"),
}).getInfo())
print("scene:", scene_info)
scene_region = ee.Geometry(scene.get("system:footprint")).bounds()
SCL = 150
fetch(sr_scaled(scene).select(["SR_B4", "SR_B3", "SR_B2"]).multiply(10000).round().toInt16(), "raw_scene_rgb", SCL, scene_region)
qa = scene.select("QA_PIXEL")
cloud = (qa.bitwiseAnd(1 << 3).neq(0).Or(qa.bitwiseAnd(1 << 4).neq(0)).Or(qa.bitwiseAnd(1 << 1).neq(0))
         .rename("cloud").toUint8())
fetch(cloud, "raw_scene_cloudmask", SCL, scene_region)

# ---------- 2 生长季中值合成（与正式计算同一对象） ----------
comp = col.map(mask_clouds).median()
sr = sr_scaled(comp)
fetch(sr.select(["SR_B4", "SR_B3", "SR_B2"]).toFloat(), "composite_rgb", SCALE, STUDY)

# ---------- 3 四指标（公式与正式计算逐行一致） ----------
blue, green, red = sr.select("SR_B2"), sr.select("SR_B3"), sr.select("SR_B4")
nir, swir1 = sr.select("SR_B5"), sr.select("SR_B6")
wet = (blue.multiply(0.1511)
       .add(green.multiply(0.1973))
       .add(red.multiply(0.3283))
       .add(nir.multiply(0.3407))
       .add(swir1.multiply(-0.7117))).rename("WET")  # Baig 2014
lst = comp.select("ST_B10").multiply(0.00341802).add(149.0) \
    .subtract(273.15).clamp(-10.0, 55.0).rename("LST")
valid = (blue.gt(0).And(green.gt(0)).And(red.gt(0))
         .And(nir.gt(0)).And(swir1.gt(0)).And(sr.select("SR_B7").gt(0)).And(nir.lt(1.6)))
ndvi = nir.subtract(red).divide(nir.add(red)).rename("NDVI")
si = swir1.add(red).subtract(nir).subtract(blue) \
    .divide(swir1.add(red).add(nir).add(blue))
ibi = swir1.multiply(1.5).subtract(nir.add(green).divide(2)) \
    .divide(swir1.multiply(1.5).add(nir.add(green).divide(2)))
ndbsi = si.add(ibi).divide(2).rename("NDBSI")
indicators = ndvi.addBands(wet).addBands(ndbsi).addBands(lst).updateMask(valid)
for name in BANDS:
    fetch(indicators.select(name).toFloat(), f"ind_{name}", SCALE, STUDY)

# ---------- 4 归一化 + PCA 的统计量（与正式计算一致） ----------
minmax = retry(lambda: indicators.reduceRegion(ee.Reducer.minMax(), RECT, SCALE, maxPixels=1e13).getInfo())
mn = {b: minmax[b + "_min"] for b in BANDS}
mx = {b: minmax[b + "_max"] for b in BANDS}
norm_stack = None
for name in BANDS:
    n = indicators.select(name).subtract(mn[name]).divide(mx[name] - mn[name]).clamp(0, 1)
    norm_stack = n if norm_stack is None else norm_stack.addBands(n)
norm_stack = norm_stack.rename(BANDS)
means = retry(lambda: norm_stack.reduceRegion(ee.Reducer.mean(), RECT, SCALE, maxPixels=1e13).getInfo())
centered = norm_stack.subtract(ee.Image.constant([means[b] for b in BANDS])).rename(BANDS)
cov_info = retry(lambda: centered.toArray().reduceRegion(
    ee.Reducer.centeredCovariance(), RECT, SCALE, maxPixels=1e13).getInfo())
cov_mat = np.array(cov_info["array"], dtype=float)
eig_vals, eig_vecs = np.linalg.eigh(cov_mat)
sign = -1.0 if eig_vecs[0, 3] < 0 else 1.0  # PC1 的 NDVI 载荷校正为正
w_pc1 = eig_vecs[:, 3] * sign
const_img = ee.Image.constant([float(w) for w in w_pc1]).rename(BANDS)
pc1 = centered.multiply(const_img).reduce(ee.Reducer.sum()).select([0]).rename("RSEI0")
pc1_mm = retry(lambda: pc1.reduceRegion(ee.Reducer.minMax(), RECT, SCALE, maxPixels=1e13).getInfo())

stats = {
    "tag": TAG, "collection": CID, "window": [D0, D1], "n_scenes": n_scenes, "scene": scene_info,
    "scale": SCALE, "min": mn, "max": mx, "means": {b: means[b] for b in BANDS},
    "cov": cov_mat.tolist(), "eigen": eig_vals.tolist(), "w_pc1": w_pc1.tolist(),
    "pc1_min": pc1_mm["RSEI0_min"], "pc1_max": pc1_mm["RSEI0_max"],
}
with open(os.path.join(OUT, "steps_stats.json"), "w", encoding="utf-8") as f:
    json.dump(stats, f, ensure_ascii=False, indent=1)
print("min:", {k: round(v, 3) for k, v in mn.items()})
print("max:", {k: round(v, 3) for k, v in mx.items()})
print("eigen:", np.round(eig_vals, 5), "| PC1 share: %.2f" % (eig_vals[3] / eig_vals.sum()))
print("w_pc1:", np.round(w_pc1, 4))
print("pc1:", pc1_mm)
print("STEPS DONE")
