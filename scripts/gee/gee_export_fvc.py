# -*- coding: utf-8 -*-
"""FVC 植被覆盖度（像元二分模型）：NDVI 5%/95% 分位作端元，四期 2x2 @300m"""
import os
import time

os.environ["HTTP_PROXY"] = "http://127.0.0.1:12450"
os.environ["HTTPS_PROXY"] = "http://127.0.0.1:12450"

import ee
import requests

OUT = r"D:\zcode task1\滇中专题图\data"
os.makedirs(OUT, exist_ok=True)

def retry(fn, n=8, wait=10):
    for i in range(n):
        try:
            return fn()
        except Exception as e:
            print(f"retry {i+1}: {str(e)[:70]}")
            time.sleep(wait)
    raise RuntimeError("多次重试失败")

retry(lambda: ee.Initialize(project="genial-aviary-510403-d0"))

RECT = ee.Geometry.Rectangle([100.5, 23.1, 105.0, 27.25])

def mask_clouds(img):
    qa = img.select("QA_PIXEL")
    mask = (qa.bitwiseAnd(1 << 3).eq(0)
            .And(qa.bitwiseAnd(1 << 4).eq(0))
            .And(qa.bitwiseAnd(1 << 1).eq(0)))
    return img.updateMask(mask)

EPOCHS = [
    ("2010", "LANDSAT/LT05/C02/T1_L2", "2010-05-01", "2010-10-31"),
    ("2015", "LANDSAT/LC08/C02/T1_L2", "2015-05-01", "2015-10-31"),
    ("2020", "LANDSAT/LC08/C02/T1_L2", "2020-05-01", "2020-10-31"),
    ("2024", "LANDSAT/LC08/C02/T1_L2", "2024-05-01", "2024-10-31"),
]

for tag, cid, d0, d1 in EPOCHS:
    out_tiles = [os.path.exists(os.path.join(OUT, f"fvc_{tag}_{t}.tif")) and
                 os.path.getsize(os.path.join(OUT, f"fvc_{tag}_{t}.tif")) > 10000
                 for t in ("sw", "se", "nw", "ne")]
    if all(out_tiles):
        print(f"FVC {tag}: exists, skip")
        continue
    col = ee.ImageCollection(cid).filterBounds(RECT).filterDate(d0, d1)
    if tag == "2024":
        col = col.merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2")
                        .filterBounds(RECT).filterDate(d0, d1))
    comp = col.map(mask_clouds).median()
    # 传感器波段：TM=SR_B4 为 NIR，OLI/OLI-2=SR_B5
    nir_name = "SR_B4" if tag == "2010" else "SR_B5"
    red_name = "SR_B3" if tag == "2010" else "SR_B4"
    sr = comp.select([nir_name, red_name]).multiply(0.0000275).add(-0.2)
    nir, red = sr.select(nir_name), sr.select(red_name)
    valid = nir.gt(0).And(red.gt(0)).And(nir.lt(1.6))
    ndvi = nir.subtract(red).divide(nir.add(red)).updateMask(valid).rename("NDVI")

    # 像元二分：5%/95% 分位作土壤/纯植被端元
    ndvi_min = ee.Number(retry(lambda: ndvi.reduceRegion(
        ee.Reducer.percentile([5]), RECT, 300, maxPixels=1e13).getInfo())["NDVI_p5"])
    ndvi_max = ee.Number(retry(lambda: ndvi.reduceRegion(
        ee.Reducer.percentile([95]), RECT, 300, maxPixels=1e13).getInfo())["NDVI_p95"])
    print(f"  [{tag}] NDVI soile={ndvi_min.getInfo():.3f} inf={ndvi_max.getInfo():.3f}")
    fvc = ndvi.subtract(ndvi_min).divide(ndvi_max - ndvi_min).clamp(0, 1).rename("FVC")

    x0, y0, x1, y1 = 100.5, 23.1, 105.0, 27.25
    xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
    tiles = {"sw": (x0, y0, xm, ym), "se": (xm, y0, x1, ym),
             "nw": (x0, ym, xm, y1), "ne": (xm, ym, x1, y1)}
    for t_tag, bb in tiles.items():
        sub = ee.Geometry.Rectangle(list(bb))

        def _d():
            url = fvc.getDownloadURL({"scale": 300, "region": sub, "crs": "EPSG:4326", "format": "GeoTIFF"})
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            if len(r.content) < 1000:
                raise RuntimeError("内容异常")
            open(os.path.join(OUT, f"fvc_{tag}_{t_tag}.tif"), "wb").write(r.content)
            return len(r.content)

        n = retry(_d)
        print(f"  FVC {tag} {t_tag}: {n/1048576:.1f} MB")

print("GEE FVC DONE")
