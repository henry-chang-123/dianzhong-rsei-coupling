# -*- coding: utf-8 -*-
"""放大底片：每点 = 中心 300 m 放大（270 px，≈1.1 m/像素）+ 左上角 1 km 全景小图。
顺序与 data/sheets/sheet_##_grow.png 完全一致（同一 layout），仅用于判读。输出 data/sheets_zoom/zoom_##_grow.png"""
import os
import csv
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

DATA = r"D:\zcode task1\rsei_clf\data"
RAW = os.path.join(DATA, "thumbs_raw")
OUT = os.path.join(DATA, "sheets_zoom")
os.makedirs(OUT, exist_ok=True)
FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 20)
SMALL = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 13)
PX, Z, UP, SMALL_PX = 100, 30, 9, 78
ZP = Z * UP  # 270
GAP, LAB = 8, 26

layout = list(csv.DictReader(open(os.path.join(DATA, "sheet_layout_grow.csv"), encoding="utf-8-sig")))
sheets = {}
for r in layout:
    sheets.setdefault(int(r["sheet"]), []).append(r["vid"])


def stretch(arr, smax=0.32, gamma=0.7):
    ok = np.all(np.isfinite(arr), axis=0)
    v = np.moveaxis(np.clip(np.nan_to_num(arr) / smax, 0, 1) ** gamma, 0, -1)
    rgb = (v * 255).round().astype(np.uint8)
    rgb[~ok] = (255, 0, 255)
    return rgb, ok


for sh in sorted(sheets):
    vids = sheets[sh]
    cols, rows = 4, 2
    cw = ZP + 10
    chh = ZP + LAB + 10
    W = cols * cw + GAP
    H = rows * chh + GAP
    im = Image.new("RGB", (W, H), (40, 40, 40))
    d = ImageDraw.Draw(im)
    for k, vid in enumerate(vids):
        r, c = divmod(k, cols)
        x = GAP // 2 + c * cw
        y = GAP // 2 + r * chh
        d.text((x + 2, y + 2), vid, fill=(255, 255, 255), font=FONT)
        a = np.load(os.path.join(RAW, f"{vid}_grow.npy"))
        rgb, ok = stretch(a)
        full = Image.fromarray(rgb).resize((ZP, ZP), Image.BICUBIC)   # 1 km 全景（270 px）
        # 中心 300 m：中心 30x30 px
        c0 = PX // 2 - Z // 2
        z = rgb[c0:c0 + Z, c0:c0 + Z]
        zoom = Image.fromarray(z).resize((ZP, ZP), Image.NEAREST)
        dx = ImageDraw.Draw(zoom)
        b0 = int((Z // 2 - 1.5) * UP)
        b1 = int((Z // 2 + 1.5) * UP)
        dx.rectangle((b0, b0, b1, b1), outline=(255, 255, 0), width=2)
        im.paste(zoom, (x, y + LAB))
        # 全景小图放右上角
        sm = full.resize((SMALL_PX, SMALL_PX), Image.BICUBIC)
        ds = ImageDraw.Draw(sm)
        # 全景里标出 300 m 范围
        f0 = int((c0 / PX) * SMALL_PX)
        f1 = int(((c0 + Z) / PX) * SMALL_PX)
        ds.rectangle((f0, f0, f1, f1), outline=(255, 255, 0), width=1)
        im.paste(sm, (x + ZP - SMALL_PX - 2, y + LAB + 2))
    p = os.path.join(OUT, f"zoom_{sh:02d}_grow.png")
    im.save(p)
    print("saved", p, (W, H))
print("ZOOM SHEETS DONE")
