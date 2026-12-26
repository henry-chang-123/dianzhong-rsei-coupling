# -*- coding: utf-8 -*-
"""步骤 6 前置：下载流程组图用的示例窗口（昆明主城—滇池一带）。
- WorldCover 2020 10 m（30 km × 30 km）
- Landsat 8 2020 生长季中值合成真彩色 30 m（同窗口）
- Sentinel-2 2020 生长季中值合成真彩色 10 m（12 km × 12 km 局部窗口，昆明主城）
输出：data/fig_win/*.npy + fig_win.json"""
import os
import sys
import io
import json
import math

import numpy as np
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
from thumbs import s2_composite, stretch, STRETCH_MAX, GAMMA  # noqa

FW = os.path.join(DATA, "fig_win")
os.makedirs(FW, exist_ok=True)
C30, H30 = (102.72, 24.95), 15.0     # 30 km 窗口：中心与半宽 (km)
C12, H12 = (102.77, 25.06), 6.0      # 12 km 窗口


def win(c, half_km):
    dlat = half_km * 1000 / 111132.95
    dlon = half_km * 1000 / (111319.49 * math.cos(math.radians(c[1])))
    return [c[0] - dlon, c[1] - dlat, c[0] + dlon, c[1] + dlat]


W30, W12 = win(C30, H30), win(C12, H12)


def fetch(img, region, scale, name):
    path = os.path.join(FW, name + ".npy")
    if os.path.exists(path):
        print("exists:", name)
        return
    for i in range(6):
        try:
            url = img.getDownloadURL({"region": ee.Geometry.Rectangle(region), "crs": "EPSG:4326",
                                      "scale": scale, "format": "NPY"})
            r = requests.get(url, timeout=1800)
            r.raise_for_status()
            arr = np.load(io.BytesIO(r.content))
            if arr.dtype.names:
                arr = np.stack([arr[n] for n in arr.dtype.names])
            np.save(path, arr)
            print(f"saved {name}: {arr.shape} {arr.dtype}", flush=True)
            return
        except Exception as e:
            print(f"  retry {i+1} {name}: {str(e)[:150]}", flush=True)
    raise RuntimeError("download failed: " + name)


init()
wc = ee.ImageCollection("ESA/WorldCover/v100").first().select("Map")
feats, col = build_features()
n_scenes = retry(lambda: col.size().getInfo())
s2 = s2_composite(*__import__("thumbs").SEASONS["grow"])
fetch(wc, W30, 10, "wc30km")
fetch(feats.select(["B4", "B3", "B2"]), W30, 30, "l8_rgb30km")
fetch(feats.select(["NDVI", "LST"]), W30, 30, "l8_ndvi_lst30km")
fetch(s2.select(["B4", "B3", "B2"]).divide(10000).toFloat(), W12, 10, "s2_rgb12km")
json.dump({"w30": W30, "w12": W12, "n_scenes": n_scenes, "stretch": [STRETCH_MAX, GAMMA]},
          open(os.path.join(DATA, "fig_win.json"), "w"), indent=1)
print("FIGDATA DONE")
