# -*- coding: utf-8 -*-
"""步骤 2b：分类图以批处理任务导出到 Google Drive。
（交互式 getDownloadURL 在 30 m 下报 User memory limit exceeded；本项目资产根目录不可写，故走 Drive。）
分类器与 s2 完全一致（同一样本、同一随机种子）。导出完成后由 s2c 从 Drive 下载。"""
import os
import sys
import csv
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa

PREFIX = "lc2020_rf_30m"
init()
reg = region()
feats, col = build_features()
with open(os.path.join(DATA, "samples_train.csv"), encoding="utf-8-sig") as f:
    train_rows = list(csv.DictReader(f))
train = fc_from_rows(train_rows)
clf = ee.Classifier.smileRandomForest(N_TREES, seed=SEED).train(train, "class", FEATURES)
classified = feats.classify(clf, "lc").select("lc").toByte()

task = ee.batch.Export.image.toDrive(
    image=classified.clip(reg), description=PREFIX, fileNamePrefix=PREFIX, region=reg,
    scale=30, crs="EPSG:4326", maxPixels=1e10, fileFormat="GeoTIFF", formatOptions={"cloudOptimized": True})
task.start()
tid = task.id
print("task started:", tid, flush=True)
t0 = time.time()
last = ""
while True:
    st = task.status()
    state = st.get("state")
    tail = f"{state} {st.get('progress', '')}"
    if tail != last:
        print(f"[{(time.time()-t0)/60:.1f} min] {tail}", flush=True)
        last = tail
    if state in ("COMPLETED", "FAILED", "CANCELLED"):
        break
    time.sleep(20)
print("final status:", json.dumps(st, ensure_ascii=False)[:600], flush=True)
with open(os.path.join(DATA, "export_task.json"), "w", encoding="utf-8") as f:
    json.dump({"task_id": tid, "prefix": PREFIX, "status": st, "minutes": round((time.time() - t0) / 60, 1)},
              f, ensure_ascii=False, indent=1)
print("S2B DONE")
