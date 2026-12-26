# -*- coding: utf-8 -*-
"""VIIRS 夜光下载（MONTHLY_V1/VCMSLCFG 年均合成）：2015/2020/2024"""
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
COL = "NOAA/VIIRS/DNB/MONTHLY_V1/VCMSLCFG"

for year in (2015, 2020, 2024):
    img = (ee.ImageCollection(COL)
           .filterBounds(RECT)
           .filterDate(f"{year}-01-01", f"{year + 1}-01-01")
           .select("avg_rad")
           .mean()
           .clip(RECT))
    n_img = retry(lambda: ee.ImageCollection(COL)
                  .filterBounds(RECT)
                  .filterDate(f"{year}-01-01", f"{year + 1}-01-01").size().getInfo())
    print(f"{year}: {n_img} monthly images")

    def _d():
        url = img.getDownloadURL({"scale": 463, "region": RECT, "crs": "EPSG:4326", "format": "GeoTIFF"})
        r = requests.get(url, timeout=300)
        r.raise_for_status()
        if len(r.content) < 1000:
            raise RuntimeError("内容异常")
        path = os.path.join(OUT, f"nightlight_{year}.tif")
        open(path, "wb").write(r.content)
        return len(r.content)

    n = retry(_d)
    print(f"nightlight {year}: {n/1048576:.1f} MB")

print("VIIRS EXPORT DONE")
