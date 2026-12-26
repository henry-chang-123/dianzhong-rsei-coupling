# -*- coding: utf-8 -*-
"""监督分类共用模块：常量、GEE 初始化、特征影像构建（与 RSEI 流程逐行一致）。"""
import os
import json
import time

os.environ["HTTP_PROXY"] = "http://127.0.0.1:12450"
os.environ["HTTPS_PROXY"] = "http://127.0.0.1:12450"
import ee  # noqa: E402

BASE = r"D:\zcode task1\rsei_clf"
DATA = os.path.join(BASE, "data")
PROJECT = "genial-aviary-510403-d0"
RECT = [100.5, 23.1, 105.0, 27.25]          # 与 RSEI 计算一致
CID = "LANDSAT/LC08/C02/T1_L2"
D0, D1 = "2020-05-01", "2020-10-31"          # 生长季窗口（与 RSEI 一致）
FEATURES = ["B2", "B3", "B4", "B5", "B6", "B7", "NDVI", "NDWI", "NDBI", "NDBSI", "LST", "ELEV", "SLOPE"]
CLASS_IDS = [1, 2, 3, 4, 5, 6]
CLASSES = {1: "林地", 2: "灌草地", 3: "耕地", 4: "水体", 5: "建设用地", 6: "裸地"}
WC_MAP = {10: 1, 20: 2, 30: 2, 40: 3, 50: 5, 60: 6, 70: 6, 80: 4, 90: 4, 95: 1, 100: 6}
WC_PX = 8.333333333333333e-05                 # WorldCover 原始像元 10 m = 1/12000°
SEED = 2020
N_TREES = 100


def retry(fn, n=8, wait=10):
    for i in range(n):
        try:
            return fn()
        except Exception as e:
            print(f"retry {i+1}: {str(e)[:200]}", flush=True)
            time.sleep(wait)
    raise RuntimeError("多次重试失败")


def init():
    retry(lambda: ee.Initialize(project=PROJECT))


def region():
    with open(os.path.join(DATA, "boundary_geo.json"), encoding="utf-8") as f:
        return ee.Geometry(json.load(f))


def mask_clouds(img):
    qa = img.select("QA_PIXEL")
    mask = (qa.bitwiseAnd(1 << 3).eq(0)
            .And(qa.bitwiseAnd(1 << 4).eq(0))
            .And(qa.bitwiseAnd(1 << 1).eq(0)))
    return img.updateMask(mask)


def topo():
    """地形因子：SRTM 30 m 高程与坡度（坡度在请求尺度上计算，双线性重采样到 30 m）"""
    dem = ee.Image("USGS/SRTMGL1_003")
    return ee.Image.cat(dem.rename("ELEV"), ee.Terrain.slope(dem).rename("SLOPE")).resample("bilinear")


def build_features():
    """返回 (特征影像 13 波段, 影像集合)。云掩膜、中值合成、缩放、四指数与 RSEI 流程一致；
    另加 NDWI(McFeeters 1996)、NDBI(Zha et al. 2003) 与地形因子 ELEV/SLOPE。"""
    col = ee.ImageCollection(CID).filterBounds(ee.Geometry.Rectangle(RECT)).filterDate(D0, D1)
    comp = col.map(mask_clouds).median()
    sr = comp.select(["SR_B2", "SR_B3", "SR_B4", "SR_B5", "SR_B6", "SR_B7"]) \
        .multiply(0.0000275).add(-0.2)
    blue, green, red = sr.select("SR_B2"), sr.select("SR_B3"), sr.select("SR_B4")
    nir, swir1 = sr.select("SR_B5"), sr.select("SR_B6")
    lst = comp.select("ST_B10").multiply(0.00341802).add(149.0) \
        .subtract(273.15).clamp(-10.0, 55.0).rename("LST")
    valid = (blue.gt(0).And(green.gt(0)).And(red.gt(0)).And(nir.gt(0))
             .And(swir1.gt(0)).And(sr.select("SR_B7").gt(0)).And(nir.lt(1.6)))
    ndvi = nir.subtract(red).divide(nir.add(red)).rename("NDVI")
    ndwi = green.subtract(nir).divide(green.add(nir)).rename("NDWI")
    ndbi = swir1.subtract(nir).divide(swir1.add(nir)).rename("NDBI")
    si = swir1.add(red).subtract(nir).subtract(blue) \
        .divide(swir1.add(red).add(nir).add(blue))
    ibi = swir1.multiply(1.5).subtract(nir.add(green).divide(2)) \
        .divide(swir1.multiply(1.5).add(nir.add(green).divide(2)))
    ndbsi = si.add(ibi).divide(2).rename("NDBSI")
    feats = (sr.rename(["B2", "B3", "B4", "B5", "B6", "B7"])
             .addBands(ndvi).addBands(ndwi).addBands(ndbi).addBands(ndbsi).addBands(lst)
             .addBands(topo())
             .updateMask(valid).select(FEATURES).toFloat())
    return feats, col


def fc_from_rows(rows):
    """rows: iterable of dict(lon, lat, class[, sid][, 11 个特征值]) -> FeatureCollection"""
    feats = []
    for r in rows:
        props = {"class": int(r["class"]), "sid": str(r.get("sid", ""))}
        for b in FEATURES:                      # 训练/测试集带特征值，随要素一并上传
            if b in r and r[b] not in (None, ""):
                props[b] = float(r[b])
        feats.append(ee.Feature(ee.Geometry.Point([float(r["lon"]), float(r["lat"])]), props))
    return ee.FeatureCollection(feats)
