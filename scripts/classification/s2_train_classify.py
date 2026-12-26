# -*- coding: utf-8 -*-
"""步骤 2：随机森林训练、留出测试、分类图分块导出。
- 分类器：smileRandomForest，100 棵树，seed 固定（每次请求重建同一片森林）
- 留出测试：WorldCover 标签的 30% 测试集 -> 混淆矩阵（cm_holdout_worldcover.csv，仅作训练质量参考）
- 一致性核对：影像分类结果在测试点取样 vs 特征直接分类，应完全一致
- 导出：分类图按 4x4 分块，EPSG:4326，30 m，uint8；掩膜为简化外扩边界
输出：data/tiles/lc2020_r{i}_c{j}.tif、cm_holdout_worldcover.csv、holdout_predictions.csv、run_params.json"""
import os
import sys
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
import requests  # noqa

TILES = os.path.join(DATA, "tiles")
os.makedirs(TILES, exist_ok=True)
NT = int(os.environ.get("NT", "4"))            # 每边分块数
ONLY = os.environ.get("ONLY", "")              # 例如 "0,0" 只导出一块（测时）
WORKERS = int(os.environ.get("WORKERS", "4"))

init()
reg = region()
feats, col = build_features()
with open(os.path.join(DATA, "samples_train.csv"), encoding="utf-8-sig") as f:
    train_rows = list(csv.DictReader(f))
with open(os.path.join(DATA, "samples_test.csv"), encoding="utf-8-sig") as f:
    test_rows = list(csv.DictReader(f))
train, test = fc_from_rows(train_rows), fc_from_rows(test_rows)
print(f"train {len(train_rows)}, test {len(test_rows)}", flush=True)

t0 = time.time()
clf = ee.Classifier.smileRandomForest(N_TREES, seed=SEED).train(train, "class", FEATURES)
pred = test.classify(clf, "pred")
cm = pred.errorMatrix("class", "pred", CLASS_IDS)
cm_info = retry(lambda: ee.Dictionary({
    "matrix": cm.array(), "order": cm.order(), "acc": cm.accuracy(), "kappa": cm.kappa(),
    "pa": cm.producersAccuracy(), "ca": cm.consumersAccuracy()}).getInfo())
print(f"holdout (WorldCover-labelled test set): OA={cm_info['acc']:.4f} Kappa={cm_info['kappa']:.4f} "
      f"[{time.time()-t0:.0f}s]", flush=True)
for r in cm_info["matrix"]:
    print("  ", r, flush=True)
# 测试点预测明细
pr = retry(lambda: pred.getInfo()["features"])
with open(os.path.join(DATA, "holdout_predictions.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["sid", "lon", "lat", "class", "pred"])
    for ft_ in pr:
        xy = ft_["geometry"]["coordinates"]
        p = ft_["properties"]
        w.writerow([p["sid"], round(xy[0], 6), round(xy[1], 6), p["class"], p["pred"]])

classified = feats.classify(clf, "lc").select("lc").toByte()
# 一致性核对：影像分类结果在测试点取样
img_pred = retry(lambda: classified.sampleRegions(test, ["sid"], scale=30, geometries=True).getInfo()["features"])
with open(os.path.join(DATA, "img_pred_at_test_points.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["sid", "lon", "lat", "lc"])
    for f_ in img_pred:
        xy = f_["geometry"]["coordinates"]
        w.writerow([f_["properties"]["sid"], round(xy[0], 6), round(xy[1], 6), f_["properties"]["lc"]])
img_pred = {f_["properties"]["sid"]: f_["properties"]["lc"] for f_ in img_pred}
feat_pred = {f_["properties"]["sid"]: f_["properties"]["pred"] for f_ in pr}
n_eq = sum(img_pred[s] == feat_pred[s] for s in img_pred)
print(f"consistency image-vs-feature classification at test points: {n_eq}/{len(img_pred)} equal", flush=True)

with open(os.path.join(DATA, "boundary_info.json"), encoding="utf-8") as f:
    bx0, by0, bx1, by1 = json.load(f)["bounds"]
jobs = []
for i in range(NT):
    for j in range(NT):
        bb = [bx0 + (bx1 - bx0) * i / NT, by0 + (by1 - by0) * j / NT,
              bx0 + (bx1 - bx0) * (i + 1) / NT, by0 + (by1 - by0) * (j + 1) / NT]
        path = os.path.join(TILES, f"lc2020_r{i}_c{j}.tif")
        if ONLY and f"{i},{j}" != ONLY:
            continue
        if os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        jobs.append((i, j, bb, path))


def download(job):
    i, j, bb, path = job
    tile = ee.Geometry.Rectangle(bb)
    img = classified.clip(reg.intersection(tile))

    def _d():
        url = img.getDownloadURL({"region": tile, "crs": "EPSG:4326", "scale": 30, "format": "GeoTIFF"})
        r = requests.get(url, timeout=1800)
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
        if len(r.content) < 1000:
            raise RuntimeError("content too small")
        with open(path, "wb") as f:
            f.write(r.content)
        return len(r.content)

    t = time.time()
    try:
        n = retry(_d, n=5, wait=30)
        return f"tile r{i} c{j}: {n/1048576:.1f} MB in {time.time()-t:.0f}s"
    except Exception as e:
        return f"tile r{i} c{j}: FAILED {str(e)[:200]}"


if os.environ.get("SKIP_TILES"):               # 仅做训练/留出测试/一致性核对（分类图由 s2b 批处理导出）
    jobs = []
print(f"{len(jobs)} tiles to download", flush=True)
t0 = time.time()
with ThreadPoolExecutor(WORKERS) as ex:
    for msg in ex.map(download, jobs):
        print(" ", msg, flush=True)
print(f"tiles done in {(time.time()-t0)/60:.1f} min", flush=True)

if ONLY and not os.environ.get("SKIP_TILES"):
    sys.exit(0)
# 留出混淆矩阵落盘
names = [CLASSES[c] for c in CLASS_IDS]
with open(os.path.join(DATA, "cm_holdout_worldcover.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["WC参考\\预测"] + names + ["行合计"])
    for k, r in enumerate(cm_info["matrix"]):
        w.writerow([names[k]] + r + [sum(r)])
pa = {CLASSES[k + 1]: cm_info["pa"][k][0] for k in range(6)}
ca = {CLASSES[k + 1]: cm_info["ca"][0][k] for k in range(6)}
params = {
    "classifier": "smileRandomForest", "n_trees": N_TREES, "seed": SEED, "features": FEATURES,
    "n_train": len(train_rows), "n_test": len(test_rows),
    "holdout_worldcover": {"OA": cm_info["acc"], "kappa": cm_info["kappa"],
                           "PA": pa, "UA": ca, "matrix": cm_info["matrix"], "order": names},
    "image_vs_feature_consistency": f"{n_eq}/{len(img_pred)}",
    "export": {"crs": "EPSG:4326", "scale_m": 30, "tiles": f"{NT}x{NT}", "dtype": "uint8",
               "class_values": CLASSES, "mask": "simplified(0.01deg)+buffer(0.03deg) boundary"},
}
with open(os.path.join(DATA, "run_params.json"), "w", encoding="utf-8") as f:
    json.dump(params, f, ensure_ascii=False, indent=1)
print("S2 DONE")
