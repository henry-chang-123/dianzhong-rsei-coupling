# -*- coding: utf-8 -*-
"""RSEI 多期：2010(TM)/2015(L8)/2020(L8)/2024(L8+9)，窗口 5-10 月，2x2 @300m"""
import os
import time

os.environ["HTTP_PROXY"] = "http://127.0.0.1:12450"
os.environ["HTTPS_PROXY"] = "http://127.0.0.1:12450"

import ee
import requests
import numpy as np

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

def normalize(img):
    stats = retry(lambda: img.reduceRegion(ee.Reducer.minMax(), RECT, SCALE, maxPixels=1e13).getInfo())
    print("  stats:", {k: round(v, 3) for k, v in stats.items()})
    band = img.bandNames().get(0).getInfo()
    mn, mx = stats[band + "_min"], stats[band + "_max"]
    return img.subtract(mn).divide(mx - mn).clamp(0, 1)

def rsei_for_year(tag, col, is_tm):
    comp = col.map(mask_clouds).median()
    if is_tm:
        # TM: SR_B1蓝 SR_B2绿 SR_B3红 SR_B4近红 SR_B5短红外 SR_B7长红外
        sr = sr_scaled(comp, is_tm)
        blue, green, red = sr.select("SR_B1"), sr.select("SR_B2"), sr.select("SR_B3")
        nir, swir1, swir2 = sr.select("SR_B4"), sr.select("SR_B5"), sr.select("SR_B7")
        wet = (blue.multiply(0.1509)
               .add(green.multiply(0.1973))
               .add(red.multiply(0.3279))
               .add(nir.multiply(0.3406))
               .add(swir1.multiply(-0.7117))
               .add(swir2.multiply(-0.4573))).rename("WET")  # Crist & Cicone 1984
        lst = comp.select("ST_B6").multiply(0.00341802).add(149.0) \
            .subtract(273.15).clamp(-10.0, 55.0).rename("LST")
        valid = (sr.select("SR_B1").gt(0)
                 .And(sr.select("SR_B2").gt(0))
                 .And(sr.select("SR_B3").gt(0))
                 .And(sr.select("SR_B4").gt(0))
                 .And(sr.select("SR_B5").gt(0))
                 .And(sr.select("SR_B7").gt(0))
                 .And(nir.lt(1.6)))
    else:
        # OLI/OLI-2: SR_B2蓝 SR_B3绿 SR_B4红 SR_B5近红 SR_B6短红外 SR_B7长红外
        sr = sr_scaled(comp, is_tm)
        blue, green, red = sr.select("SR_B2"), sr.select("SR_B3"), sr.select("SR_B4")
        nir, swir1 = sr.select("SR_B5"), sr.select("SR_B6")
        wet = (blue.multiply(0.1511)
               .add(green.multiply(0.1973))
               .add(red.multiply(0.3283))
               .add(nir.multiply(0.3407))
               .add(swir1.multiply(-0.7117))).rename("WET")  # Baig 2014
        lst_band = "ST_B10"
        lst = comp.select(lst_band).multiply(0.00341802).add(149.0) \
            .subtract(273.15).clamp(-10.0, 55.0).rename("LST")
        valid = (sr.select("SR_B2").gt(0)
                 .And(sr.select("SR_B3").gt(0))
                 .And(sr.select("SR_B4").gt(0))
                 .And(sr.select("SR_B5").gt(0))
                 .And(sr.select("SR_B6").gt(0))
                 .And(sr.select("SR_B7").gt(0))
                 .And(nir.lt(1.6)))
    ndvi = nir.subtract(red).divide(nir.add(red)).rename("NDVI")
    si = swir1.add(red).subtract(nir).subtract(blue) \
        .divide(swir1.add(red).add(nir).add(blue))
    ibi = swir1.multiply(1.5).subtract(nir.add(green).divide(2)) \
        .divide(swir1.multiply(1.5).add(nir.add(green).divide(2)))
    ndbsi = si.add(ibi).divide(2).rename("NDBSI")

    indicators = ndvi.addBands(wet).addBands(ndbsi).addBands(lst).updateMask(valid)

    norm_stack = None
    for name in BANDS:
        n = normalize(indicators.select(name))
        norm_stack = n if norm_stack is None else norm_stack.addBands(n)
    norm_stack = norm_stack.rename(BANDS)

    bands_list = retry(lambda: norm_stack.bandNames().getInfo())
    means = retry(lambda: norm_stack.reduceRegion(ee.Reducer.mean(), RECT, SCALE, maxPixels=1e13))
    means_list = ee.List(means.values(bands_list))
    centered = norm_stack.subtract(ee.Image.constant(means_list)).rename(BANDS)

    arr = centered.toArray()
    covar = arr.reduceRegion(ee.Reducer.centeredCovariance(), RECT, SCALE, maxPixels=1e13)
    covar_info = retry(lambda: covar.getInfo())
    cov_mat = np.array(covar_info["array"], dtype=float)
    eig_vals, eig_vecs = np.linalg.eigh(cov_mat)
    print(f"  [{tag}] eigen:", np.round(eig_vals, 4))
    sign = -1.0 if eig_vecs[0, 3] < 0 else 1.0  # PC1(最大方差列) 的 NDVI 载荷校正
    w_pc1 = eig_vecs[:, 3] * sign
    print(f"  [{tag}] PC1 weights:", np.round(w_pc1, 4))
    const_img = ee.Image.constant([float(w_pc1[0]), float(w_pc1[1]),
                                   float(w_pc1[2]), float(w_pc1[3])]).rename(BANDS)
    pc1 = centered.multiply(const_img).reduce(ee.Reducer.sum()).select([0]).rename("RSEI0")
    mm = retry(lambda: pc1.reduceRegion(ee.Reducer.minMax(), RECT, SCALE, maxPixels=1e13).getInfo())
    rsei = pc1.subtract(mm["RSEI0_min"]).divide(mm["RSEI0_max"] - mm["RSEI0_min"]) \
        .clamp(0, 1).rename("RSEI")
    return rsei

x0, y0, x1, y1 = 100.5, 23.1, 105.0, 27.25
xm, ym = (x0 + x1) / 2, (y0 + y1) / 2
tiles = {"sw": (x0, y0, xm, ym), "se": (xm, y0, x1, ym),
         "nw": (x0, ym, xm, y1), "ne": (xm, ym, x1, y1)}

EPOCHS = [
    ("2010", "LANDSAT/LT05/C02/T1_L2", "2010-05-01", "2010-10-31", True),
    ("2015", "LANDSAT/LC08/C02/T1_L2", "2015-05-01", "2015-10-31", False),
    ("2020", "LANDSAT/LC08/C02/T1_L2", "2020-05-01", "2020-10-31", False),
    ("2024", "LANDSAT/LC08/C02/T1_L2", "2024-05-01", "2024-10-31", False),  # L8
]
for tag, cid, d0, d1, is_tm in EPOCHS:
    if all(os.path.exists(os.path.join(OUT, f"rsei_{tag}_{t}.tif")) and
           os.path.getsize(os.path.join(OUT, f"rsei_{tag}_{t}.tif")) > 100000 for t in tiles):
        print(f"== RSEI {tag}: tiles exist, skip")
        continue
    col = ee.ImageCollection(cid).filterBounds(RECT).filterDate(d0, d1)
    if tag == "2024":
        col = col.merge(ee.ImageCollection("LANDSAT/LC09/C02/T1_L2")
                        .filterBounds(RECT).filterDate(d0, d1))
    print(f"== RSEI {tag} ({cid.split('/')[-1]}) scenes:", retry(lambda: col.size().getInfo()))
    rsei = rsei_for_year(tag, col, is_tm)
    for t_tag, bb in tiles.items():
        sub = ee.Geometry.Rectangle(list(bb))

        def _d():
            url = rsei.getDownloadURL({"scale": SCALE, "region": sub, "crs": "EPSG:4326", "format": "GeoTIFF"})
            r = requests.get(url, timeout=300)
            r.raise_for_status()
            if len(r.content) < 1000:
                raise RuntimeError("内容异常")
            path = os.path.join(OUT, f"rsei_{tag}_{t_tag}.tif")
            open(path, "wb").write(r.content)
            return len(r.content)

        n = retry(_d)
        print(f"  RSEI {tag} {t_tag}: {n/1048576:.1f} MB")

print("GEE RSEI MULTI-EPOCH DONE")
