# -*- coding: utf-8 -*-
"""四期 RSEI 的归一化范围、PCA 特征值/载荷、PC1 贡献率（只算统计量，不导出影像）。
处理与 gee_export_rsei_multi.py 逐行一致，供论文的 RSEI 载荷表使用。"""
import os
import json
import time

os.environ["HTTP_PROXY"] = "http://127.0.0.1:12450"
os.environ["HTTPS_PROXY"] = "http://127.0.0.1:12450"

import ee
import numpy as np

OUT = r"D:\zcode task1\滇中专题图\data\steps\rsei_pca_stats_all.json"


def retry(fn, n=8, wait=10):
    for i in range(n):
        try:
            return fn()
        except Exception as e:
            print(f"retry {i+1}: {str(e)[:100]}", flush=True)
            time.sleep(wait)
    raise RuntimeError("多次重试失败")


retry(lambda: ee.Initialize(project="genial-aviary-510403-d0"))

RECT = ee.Geometry.Rectangle([100.5, 23.1, 105.0, 27.25])
SCALE = 300
BANDS = ["NDVI", "WET", "NDBSI", "LST"]


def mask_clouds(img):
    qa = img.select("QA_PIXEL")
    mask = (qa.bitwiseAnd(1 << 3).eq(0)
            .And(qa.bitwiseAnd(1 << 4).eq(0))
            .And(qa.bitwiseAnd(1 << 1).eq(0)))
    return img.updateMask(mask)


def sr_scaled(img, is_tm):
    names = ["SR_B1", "SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B7"] if is_tm else \
            ["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]
    return img.select(names).multiply(0.0000275).add(-0.2)


def indicators(col, is_tm):
    comp = col.map(mask_clouds).median()
    sr = sr_scaled(comp, is_tm)
    if is_tm:
        blue, green, red = sr.select("SR_B1"), sr.select("SR_B2"), sr.select("SR_B3")
        nir, swir1, swir2 = sr.select("SR_B4"), sr.select("SR_B5"), sr.select("SR_B7")
        wet = (blue.multiply(0.1509).add(green.multiply(0.1973)).add(red.multiply(0.3279))
               .add(nir.multiply(0.3406)).add(swir1.multiply(-0.7117)).add(swir2.multiply(-0.4573)).rename("WET"))
        lst = comp.select("ST_B6").multiply(0.00341802).add(149.0).subtract(273.15).clamp(-10.0, 55.0).rename("LST")
        valid = (blue.gt(0).And(green.gt(0)).And(red.gt(0)).And(nir.gt(0)).And(swir1.gt(0))
                 .And(swir2.gt(0)).And(nir.lt(1.6)))
    else:
        blue, green, red = sr.select("SR_B2"), sr.select("SR_B3"), sr.select("SR_B4")
        nir, swir1 = sr.select("SR_B5"), sr.select("SR_B6")
        wet = (blue.multiply(0.1511).add(green.multiply(0.1973)).add(red.multiply(0.3283))
               .add(nir.multiply(0.3407)).add(swir1.multiply(-0.7117)).rename("WET"))
        lst = comp.select("ST_B10").multiply(0.00341802).add(149.0).subtract(273.15).clamp(-10.0, 55.0).rename("LST")
        valid = (blue.gt(0).And(green.gt(0)).And(red.gt(0)).And(nir.gt(0)).And(swir1.gt(0))
                 .And(sr.select("SR_B7").gt(0)).And(nir.lt(1.6)))
    ndvi = nir.subtract(red).divide(nir.add(red)).rename("NDVI")
    si = swir1.add(red).subtract(nir).subtract(blue).divide(swir1.add(red).add(nir).add(blue))
    ibi = swir1.multiply(1.5).subtract(nir.add(green).divide(2)).divide(swir1.multiply(1.5).add(nir.add(green).divide(2)))
    ndbsi = si.add(ibi).divide(2).rename("NDBSI")
    return ndvi.addBands(wet).addBands(ndbsi).addBands(lst).updateMask(valid)


EPOCHS = [
    ("2010", "LANDSAT/LT05/C02/T1_L2", "2010-05-01", "2010-10-31", True),
    ("2015", "LANDSAT/LC08/C02/T1_L2", "2015-05-01", "2015-10-31", False),
    ("2020", "LANDSAT/LC08/C02/T1_L2", "2020-05-01", "2020-10-31", False),
    ("2024", "LANDSAT/LC08/C02/T1_L2", "2024-05-01", "2024-10-31", False),
]
out = {}
for tag, cid, d0, d1, is_tm in EPOCHS:
    col = ee.ImageCollection(cid).filterBounds(RECT).filterDate(d0, d1)
    if tag == "2024":
        col = col.merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2").filterBounds(RECT).filterDate(d0, d1))
    ind = indicators(col, is_tm)
    mm = retry(lambda: ind.reduceRegion(ee.Reducer.minMax(), RECT, SCALE, maxPixels=1e13).getInfo())
    mn = {b: mm[b + "_min"] for b in BANDS}
    mx = {b: mm[b + "_max"] for b in BANDS}
    st = ind
    for b in BANDS:
        n = ind.select(b).subtract(mn[b]).divide(mx[b] - mn[b]).clamp(0, 1).rename(b)
        st = st.addBands(n) if b != "NDVI" else n
    st = st.rename(BANDS)
    means = retry(lambda: st.reduceRegion(ee.Reducer.mean(), RECT, SCALE, maxPixels=1e13).getInfo())
    centered = st.subtract(ee.Image.constant([means[b] for b in BANDS])).rename(BANDS)
    cov_info = retry(lambda: centered.toArray().reduceRegion(
        ee.Reducer.centeredCovariance(), RECT, SCALE, maxPixels=1e13).getInfo())
    cov = np.array(cov_info["array"], dtype=float)
    ev, evec = np.linalg.eigh(cov)
    sign = -1.0 if evec[0, 3] < 0 else 1.0
    w = evec[:, 3] * sign
    pc1 = centered.multiply(ee.Image.constant([float(x) for x in w]).rename(BANDS)).reduce(ee.Reducer.sum()).select([0]).rename("RSEI0")
    pmm = retry(lambda: pc1.reduceRegion(ee.Reducer.minMax(), RECT, SCALE, maxPixels=1e13).getInfo())
    out[tag] = {"n_scenes": retry(lambda: col.size().getInfo()), "min": mn, "max": mx,
                "means": {b: means[b] for b in BANDS}, "cov": cov.tolist(), "eigen": ev.tolist(),
                "w_pc1": w.tolist(), "pc1_share": float(ev[3] / ev.sum()), "pc1_min": pmm["RSEI0_min"], "pc1_max": pmm["RSEI0_max"]}
    print(f"{tag}: scenes={out[tag]['n_scenes']} PC1 share={out[tag]['pc1_share']:.4f} w={np.round(w, 4)}", flush=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
print("PCA STATS DONE", flush=True)
