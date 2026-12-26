# -*- coding: utf-8 -*-
"""步骤 1：训练/测试样本 —— 以 ESA WorldCover 2020 (10 m) 为标签源，分层随机抽样。
① 按 6 类各抽 1200 个候选点（60 m 格点，seed 固定；逐类单独抽样并先落到本地——
   GEE 单次 getInfo 上限 5000 要素，toList 分页同样会被中止）
② 邻域一致性过滤：以候选点为中心的 30 m×30 m 方窗（约等于一个 Landsat 像元）内 WorldCover 类别须单一，
   以剔除类别边界上的混合像元（Image.translate 在 sampleRegions 中不生效，已用 check_translate.py 证实；
   9 点平移取样会触发 5000 要素限制，故用 reduceRegions 直方图）
③ 提取 2020 年 Landsat 8 生长季中值合成的 11 个光谱—指数特征值（无效像元剔除）；入选样本点再补提 SRTM 高程、坡度
④ 每类保留 400 点，按类 70/30 划分训练集/测试集
各步中间结果缓存于 data/cache/，重跑不重复请求。
输出：samples_candidates.csv / samples_train.csv / samples_test.csv / samples_summary.json"""
import os
import sys
import json
import csv
import math
import random
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

N_CAND = 1200
N_KEEP = 400
HALF = 15.0  # 方窗半宽 (m) -> 30 m × 30 m
CACHE = os.path.join(DATA, "cache")
os.makedirs(CACHE, exist_ok=True)


def cload(name):
    p = os.path.join(CACHE, name + ".json")
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def csave(name, obj):
    json.dump(obj, open(os.path.join(CACHE, name + ".json"), "w", encoding="utf-8"))


def chunks(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i + n]


t0 = time.time()
init()
reg = region()
feats, col = build_features()
n_scenes = retry(lambda: col.size().getInfo())
print("Landsat 8 scenes 2020-05-01..10-31:", n_scenes, flush=True)

wc = ee.ImageCollection("ESA/WorldCover/v100").first().select("Map")
lc = wc.remap(list(WC_MAP.keys()), [WC_MAP[k] for k in WC_MAP]).rename("class")

# ① 候选点
pts = cload("pts")
if not pts:
    pts, k = [], 0
    for c in CLASS_IDS:
        fc = lc.updateMask(lc.eq(c)).stratifiedSample(
            numPoints=N_CAND, classBand="class", region=reg, scale=60, seed=SEED + c,
            classValues=[c], classPoints=[N_CAND], geometries=True, tileScale=4)
        got = retry(lambda: fc.getInfo()["features"])
        for f in got:
            xy = f["geometry"]["coordinates"]
            pts.append({"sid": f"s{k:05d}", "lon": round(xy[0], 7), "lat": round(xy[1], 7),
                        "class": int(f["properties"]["class"])})
            k += 1
        print(f"  class {CLASSES[c]}: {len(got)} candidates", flush=True)
    csave("pts", pts)
print(f"candidates: {len(pts)} [{time.time()-t0:.0f}s]", flush=True)

# 中心点 WorldCover 原始类别
wc_c = cload("wc_center")
if not wc_c:
    wc_c = {}
    for ci, ch in enumerate(chunks(pts, 2000)):
        res = retry(lambda: wc.sampleRegions(fc_from_rows(ch), ["sid"], projection=wc.projection()).getInfo()["features"])
        for f in res:
            wc_c[f["properties"]["sid"]] = f["properties"]["Map"]
        print(f"  wc center chunk {ci+1}: {len(res)} [{time.time()-t0:.0f}s]", flush=True)
    csave("wc_center", wc_c)

# ② 30 m×30 m 方窗内的类别直方图
hist = cload("hist_win30")
if not hist:
    hist = {}
    squares = []
    for p in pts:
        dlat = HALF / 111132.95
        dlon = HALF / (111319.49 * math.cos(math.radians(p["lat"])))
        squares.append(ee.Feature(ee.Geometry.Rectangle(
            [p["lon"] - dlon, p["lat"] - dlat, p["lon"] + dlon, p["lat"] + dlat]), {"sid": p["sid"]}))
    for ci, ch in enumerate(chunks(squares, 2000)):
        res = retry(lambda: wc.reduceRegions(ee.FeatureCollection(ch), ee.Reducer.frequencyHistogram(), 10)
                    .getInfo()["features"])
        for f in res:
            hist[f["properties"]["sid"]] = f["properties"]["histogram"]
        print(f"  win30 chunk {ci+1}: {len(res)} [{time.time()-t0:.0f}s]", flush=True)
    csave("hist_win30", hist)
print(f"windows30: {len(hist)} [{time.time()-t0:.0f}s]", flush=True)

# ③ 特征值（合成影像默认投影 UTM，30 m）
ft = cload("features")
if not ft:
    ft = {}
    for ci, ch in enumerate(chunks(pts, 2000)):
        res = retry(lambda: feats.sampleRegions(fc_from_rows(ch), ["sid"], scale=30).getInfo()["features"])
        for f in res:
            ft[f["properties"]["sid"]] = f["properties"]
        print(f"  features chunk {ci+1}: {len(res)} [{time.time()-t0:.0f}s]", flush=True)
    csave("features", ft)
print(f"with features: {len(ft)} [{time.time()-t0:.0f}s]", flush=True)

rows = []
for p in pts:
    sid = p["sid"]
    if sid not in ft or sid not in hist:
        continue
    r = dict(p)
    r["wc_raw"] = int(wc_c[sid])
    r["class"] = WC_MAP[r["wc_raw"]]
    h = hist[sid]
    r["n_cls_win30"] = len(h)
    r["pure"] = int(len(h) == 1 and int(next(iter(h))) == r["wc_raw"])
    r.update({b: ft[sid][b] for b in FEATURES if b in ft[sid]})
    rows.append(r)

by_cls = {}
for r in rows:
    by_cls.setdefault(r["class"], []).append(r)
summary = {"n_scenes": n_scenes, "n_candidates_per_class": N_CAND, "window_m": f"{2*HALF:.0f}x{2*HALF:.0f}",
           "purity_rule": "WorldCover classes within the 30 m x 30 m window centred on the candidate are all the same",
           "seed": SEED, "per_class": {}}
train, test = [], []
for c in CLASS_IDS:
    allc = by_cls.get(c, [])
    pure = [r for r in allc if r["pure"] == 1]
    random.Random(SEED + c).shuffle(pure)
    keep = pure[:N_KEEP]
    n_tr = round(len(keep) * 0.7)
    for i, r in enumerate(keep):
        (train if i < n_tr else test).append(r)
    summary["per_class"][CLASSES[c]] = {
        "candidates": len(allc), "pure_30m": len(pure), "pure_ratio": round(len(pure) / max(len(allc), 1), 3),
        "kept": len(keep), "train": n_tr, "test": len(keep) - n_tr}

# ③-b 地形因子（ELEV、SLOPE）只为入选样本点提取
topo_v = cload("topo")
if not topo_v:
    topo_v = {}
    for ci, ch in enumerate(chunks(train + test, 2000)):
        res = retry(lambda: topo().sampleRegions(fc_from_rows(ch), ["sid"], scale=30).getInfo()["features"])
        for f in res:
            topo_v[f["properties"]["sid"]] = {b: f["properties"][b] for b in ("ELEV", "SLOPE")}
        print(f"  topo chunk {ci+1}: {len(res)} [{time.time()-t0:.0f}s]", flush=True)
    csave("topo", topo_v)
train = [r for r in train if r["sid"] in topo_v]
test = [r for r in test if r["sid"] in topo_v]
for r in train + test:
    r.update(topo_v[r["sid"]])
for c in CLASS_IDS:
    s = summary["per_class"][CLASSES[c]]
    n_tr = sum(1 for r in train if r["class"] == c)
    s.update({"train": n_tr, "test": sum(1 for r in test if r["class"] == c), "kept": n_tr + s["test"]})
summary["n_features"] = len(FEATURES)
print(json.dumps(summary, ensure_ascii=False, indent=1), flush=True)

fields = ["sid", "lon", "lat", "class", "wc_raw", "n_cls_win30", "pure"] + FEATURES
for name, data in [("samples_candidates", rows), ("samples_train", train), ("samples_test", test)]:
    with open(os.path.join(DATA, name + ".csv"), "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for r in data:
            w.writerow({k: (round(v, 6) if isinstance(v, float) else v) for k, v in r.items()})
    print("saved", name, len(data), flush=True)
with open(os.path.join(DATA, "samples_summary.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
print(f"S1 DONE [{time.time()-t0:.0f}s]")
