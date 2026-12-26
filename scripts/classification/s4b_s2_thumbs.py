# -*- coding: utf-8 -*-
"""步骤 4：为验证点下载 Sentinel-2 10 m 真彩色图块（2020 年生长季中值合成，云/云影掩膜），拼成判读底片。
盲判设计：底片上的顺序按固定种子打乱，只显示点号 V###，不显示预测类别；顺序对照存 sheet_layout.csv。
输出：data/thumbs_raw/V###_{season}.npy、data/sheets/sheet_##_{season}.png、data/sheet_layout.csv"""
import os
import sys
import csv
import json
import math
import random
from concurrent.futures import ThreadPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from thumbs import *  # noqa

RAW = os.path.join(DATA, "thumbs_raw")
SHEETS = os.path.join(DATA, "sheets")
os.makedirs(RAW, exist_ok=True)
os.makedirs(SHEETS, exist_ok=True)
season = os.environ.get("SEASON", "grow")
ids_only = os.environ.get("IDS", "")            # 仅处理这些点（逗号分隔），用于补片
PER_SHEET = 8

init()
rows = list(csv.DictReader(open(os.path.join(DATA, "val_points.csv"), encoding="utf-8-sig")))
if ids_only:
    keep = set(ids_only.split(","))
    rows = [r for r in rows if r["vid"] in keep]
with open(os.path.join(DATA, "ingest_check.json"), encoding="utf-8") as f:
    XMin, YMin, XMax, YMax = json.load(f)["gdb_extent"]
cw = ch = 30.0 / 111319.49079327358


def get(v):
    path = os.path.join(RAW, f"{v['vid']}_{season}.npy")
    if os.path.exists(path):
        return np.load(path)
    a = fetch_rgb(float(v["lon"]), float(v["lat"]), season)
    if a is not None:
        np.save(path, a)
    return a


t0 = __import__("time").time()
with ThreadPoolExecutor(6) as ex:
    arrs = list(ex.map(get, rows))
print(f"downloaded {sum(a is not None for a in arrs)}/{len(rows)} thumbs [{__import__('time').time()-t0:.0f}s]", flush=True)

thumbs, ids = [], []
for v, a in zip(rows, arrs):
    if a is None:
        continue
    lon, lat = float(v["lon"]), float(v["lat"])
    dlat = (WIN_M / 2) / 111132.95
    dlon = (WIN_M / 2) / (111319.49 * math.cos(math.radians(lat)))
    left = XMin + int(v["col"]) * cw
    top = YMax - int(v["row"]) * ch
    sx = PX * UP / (2 * dlon)
    sy = PX * UP / (2 * dlat)
    box = ((left - (lon - dlon)) * sx, ((lat + dlat) - top) * sy, (left + cw - (lon - dlon)) * sx, ((lat + dlat) - top + ch) * sy)
    thumbs.append(make_thumb(a, box))
    ids.append(v["vid"])

order = list(range(len(ids)))
random.Random(20201219).shuffle(order)
thumbs = [thumbs[i] for i in order]
ids = [ids[i] for i in order]
layout = []
for k in range(0, len(ids), PER_SHEET):
    n = k // PER_SHEET + 1
    part_th, part_id = thumbs[k:k + PER_SHEET], ids[k:k + PER_SHEET]
    size = sheet(part_th, part_id, os.path.join(SHEETS, f"sheet_{n:02d}_{season}.png"))
    for j, vid in enumerate(part_id):
        r, c = divmod(j, 4)
        layout.append({"vid": vid, "sheet": n, "pos": f"r{r+1}c{c+1}"})
    print(f"sheet {n:02d}: {size} {[ (divmod(j,4)[0]+1, divmod(j,4)[1]+1, vid) for j, vid in enumerate(part_id)]}", flush=True)
with open(os.path.join(DATA, f"sheet_layout_{season}.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=["vid", "sheet", "pos"])
    w.writeheader()
    w.writerows(layout)
print("S4B DONE")
