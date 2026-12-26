# -*- coding: utf-8 -*-
"""Sentinel-2 真彩色图块（供目视判读）：合成、下载、拉伸、拼版。"""
import os
import io
import math
import json
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import requests
from PIL import Image, ImageDraw, ImageFont

from common import *  # noqa

WIN_M = 1000      # 图块边长 (m)
PX = 100          # 原始像元数 (10 m)
UP = 3            # 放大倍数 -> 300 px
SEASONS = {"grow": ("2020-05-01", "2020-11-01"), "dry": ("2020-11-01", "2021-04-01")}
STRETCH_MAX = 0.32
GAMMA = 0.7
FONT = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", 20)


def s2_composite(d0, d1):
    col = (ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED").filterDate(d0, d1)
           .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", 90)))
    cp = ee.ImageCollection("COPERNICUS/S2_CLOUD_PROBABILITY").filterDate(d0, d1)
    joined = ee.Join.saveFirst("cloud_prob").apply(
        primary=col, secondary=cp, condition=ee.Filter.equals(leftField="system:index", rightField="system:index"))

    def mask_cloud(img):
        prob = ee.Image(img.get("cloud_prob")).select("probability")
        scl = ee.Image(img).select("SCL")
        clear = prob.lt(40).And(scl.neq(3)).And(scl.neq(8)).And(scl.neq(9)).And(scl.neq(10))
        return ee.Image(img).updateMask(clear)

    return ee.ImageCollection(ee.ImageCollection(joined).map(mask_cloud)).median()


def window(lon, lat, half_m=WIN_M / 2):
    dlat = half_m / 111132.95
    dlon = half_m / (111319.49 * math.cos(math.radians(lat)))
    return [lon - dlon, lat - dlat, lon + dlon, lat + dlat]


def fetch_rgb(lon, lat, season="grow", tries=6, wait=15):
    d0, d1 = SEASONS[season]
    comp = s2_composite(d0, d1)
    rgb = comp.select(["B4", "B3", "B2"]).divide(10000).toFloat()
    for i in range(tries):
        try:
            url = rgb.getDownloadURL({"region": ee.Geometry.Rectangle(window(lon, lat)),
                                      "dimensions": f"{PX}x{PX}", "crs": "EPSG:4326", "format": "NPY"})
            r = requests.get(url, timeout=600)
            r.raise_for_status()
            arr = np.load(io.BytesIO(r.content))
            if arr.dtype.names:  # GEE NPY 为结构化数组（每波段一个字段）
                arr = np.stack([arr[n] for n in arr.dtype.names]).astype(np.float32)
            else:
                arr = arr.astype(np.float32)
            if arr.ndim == 4:
                arr = arr[0]
            return arr
        except Exception as e:
            print(f"    retry {i+1} ({lon:.4f},{lat:.4f} {season}): {str(e)[:120]}", flush=True)
            time.sleep(wait)
    return None


def stretch(arr, smax=STRETCH_MAX, gamma=GAMMA):
    v = np.clip(arr / smax, 0, 1) ** gamma
    return (np.transpose(v, (1, 2, 0)) * 255).round().astype(np.uint8)


def make_thumb(arr, box_px=None):
    """arr: (3,100,100) 反射率 -> 300x300 RGB；box_px: 中心 Landsat 30 m 像元框（左、上、右、下，300 px 坐标）"""
    rgb = stretch(arr)
    nan = ~np.isfinite(arr).all(axis=0)
    rgb[nan] = (255, 0, 255)
    im = Image.fromarray(rgb).resize((PX * UP, PX * UP), Image.BICUBIC)
    d = ImageDraw.Draw(im)
    if box_px is None:
        c = PX * UP / 2
        h = 3 * UP / 2  # 30 m = 3 像元 * 3
        box_px = (c - h, c - h, c + h, c + h)
    d.rectangle(box_px, outline=(255, 255, 0), width=2)
    return im


def sheet(thumbs, ids, path, cols=4):
    gap, lab = 8, 26
    rows = math.ceil(len(thumbs) / cols)
    W = cols * PX * UP + (cols + 1) * gap
    H = rows * (PX * UP + lab) + (rows + 1) * gap
    im = Image.new("RGB", (W, H), (40, 40, 40))
    d = ImageDraw.Draw(im)
    for k, (th, vid) in enumerate(zip(thumbs, ids)):
        r, c = divmod(k, cols)
        x = gap + c * (PX * UP + gap)
        y = gap + r * (PX * UP + lab + gap)
        d.text((x + 2, y), str(vid), fill=(255, 255, 255), font=FONT)
        im.paste(th, (x, y + lab))
    im.save(path)
    return im.size
