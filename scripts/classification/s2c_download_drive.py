# -*- coding: utf-8 -*-
"""步骤 2c：从 Google Drive 下载 s2b 导出的分类图（GEE 会按 10000 像元上限自动切成多个 GeoTIFF）。
用 requests 直接调 Drive REST API（httplib2 不走环境变量代理，故不用 googleapiclient）。
输出：data/tiles_drive/<文件名>；清单 data/drive_files.json"""
import os
import sys
import json
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa
import requests  # noqa
from google.auth.transport.requests import Request  # noqa

PREFIX = "lc2020_rf_30m"
OUTD = os.path.join(DATA, "tiles_drive")
os.makedirs(OUTD, exist_ok=True)
init()
creds = ee.data.get_persistent_credentials()
sess = requests.Session()
sess.proxies = {"http": "http://127.0.0.1:12450", "https": "http://127.0.0.1:12450"}
creds.refresh(Request(session=sess))

# 若凭据没有 drive 作用域，则用 earthengine 服务账号/OAuth 的 refresh token 单独取 token：此处沿用已存的 persistent credentials
headers = {"Authorization": f"Bearer {creds.token}"}
r = sess.get("https://www.googleapis.com/drive/v3/files",
             params={"q": f"name contains '{PREFIX}' and trashed = false",
                     "fields": "files(id,name,size,mimeType,modifiedTime)", "pageSize": 50},
             headers=headers, timeout=60)
print("list status:", r.status_code, flush=True)
if r.status_code != 200:
    print(r.text[:500], flush=True)
    raise SystemExit(1)
files = r.json().get("files", [])
print("drive files:", [(f["name"], int(f.get("size", 0)) // 1048576) for f in files], flush=True)
got = []
for f in files:
    if not f["name"].lower().endswith((".tif", ".tiff")):
        continue
    path = os.path.join(OUTD, f["name"])
    if os.path.exists(path) and os.path.getsize(path) == int(f.get("size", -1)):
        print("exists:", f["name"], flush=True)
        got.append(path)
        continue
    t = time.time()
    rr = sess.get(f"https://www.googleapis.com/drive/v3/files/{f['id']}",
                  params={"alt": "media"}, headers=headers, stream=True, timeout=(30, 1200))
    if rr.status_code != 200:
        print("download failed:", f["name"], rr.status_code, rr.text[:200], flush=True)
        continue
    n = 0
    with open(path + ".part", "wb") as fh:
        for chunk in rr.iter_content(chunk_size=8 * 1024 * 1024):
            if chunk:
                fh.write(chunk)
                n += len(chunk)
    os.replace(path + ".part", path)
    print(f"downloaded {f['name']} {n/1048576:.1f} MB in {time.time()-t:.0f}s", flush=True)
    got.append(path)
json.dump(sorted(os.path.basename(p) for p in got), open(os.path.join(DATA, "drive_files.json"), "w"), indent=1)
print("S2C DONE", flush=True)
