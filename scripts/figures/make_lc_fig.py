# -*- coding: utf-8 -*-
"""论文图 10：2020 年土地覆被分类图（a 全区；b Landsat 8 真彩色局部；c 同范围分类结果）。
运行环境：ArcGIS Pro Python。输入：data/lc2020_rf_mosaic.tif、data/fig_win/*.npy、data/lc_area_stats.json、边界 JSON。"""
import os
import json
import math

import numpy as np
from osgeo import gdal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import Rectangle

BASE = r"D:\zcode task1\rsei_clf"
DATA = os.path.join(BASE, "data")
BN = r"E:\知识库\Notes\遥感作业\data\边界_wgs84.json"
OUT = os.path.join(BASE, "figs", "图10_土地利用分类图")
CLASSES = {1: "林地", 2: "灌草地", 3: "耕地", 4: "水体", 5: "建设用地", 6: "裸地"}
COL = [(58, 143, 58), (201, 221, 138), (243, 212, 107), (91, 155, 213), (232, 96, 90), (191, 168, 143)]
SX0, SX1, SY0, SY1 = 100.718, 104.820, 23.314, 27.052
K = 1 / np.cos(np.deg2rad((SY0 + SY1) / 2))
S30 = 30.0 / 111319.49079327358

for f in ("msyh.ttc", "msyhbd.ttc"):
    font_manager.fontManager.addfont(os.path.join(r"C:\Windows\Fonts", f))
plt.rcParams.update({"font.family": "Microsoft YaHei", "axes.unicode_minus": False,
                     "pdf.fonttype": 42, "ps.fonttype": 42})
INK = "#222222"
bj = json.load(open(BN, encoding="utf-8"))
study_rings = [np.array(r) for rings in bj["滇中城市群"]["features"] for r in rings]
city_rings = [np.array(r) for rings in bj["市行政边界"]["features"] for r in rings]

ds = gdal.Open(os.path.join(DATA, "lc2020_rf_filled.tif"))   # 空洞填补后的分类栅格
A = ds.ReadAsArray()
gt = ds.GetGeoTransform()
stats = json.load(open(os.path.join(DATA, "lc_area_stats.json"), encoding="utf-8"))["classes"]
pct = {k: v["pct"] for k, v in stats.items()}
fw = json.load(open(os.path.join(DATA, "fig_win.json")))
W30 = fw["w30"]


def block_mode(a, b):
    R, C = a.shape
    R2, C2 = R // b, C // b
    a = a[:R2 * b, :C2 * b].reshape(R2, b, C2, b)
    best, bestn = np.zeros((R2, C2), np.uint8), np.zeros((R2, C2), np.int32)
    for c in range(1, 7):
        n = (a == c).sum(axis=(1, 3))
        upd = n > bestn
        best[upd], bestn[upd] = c, n[upd]
    return best


B = 6
S = block_mode(A, B)                      # 15,436/6 ≈ 2572 px 宽，出图 7.6 cm@600dpi = 1795 px
ext_s = [gt[0], gt[0] + S.shape[1] * B * S30, gt[3] - S.shape[0] * B * S30, gt[3]]
S = np.ma.masked_equal(S, 0)
cmap = ListedColormap(np.array(COL) / 255.0)
norm = BoundaryNorm([0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5], 6)

# 局部窗口：Landsat 真彩色与同范围分类结果
l8 = np.load(os.path.join(DATA, "fig_win", "l8_rgb30km.npy"))
l8v = np.all(np.isfinite(l8), axis=0)
l8r = (np.clip(l8 / 0.32, 0, 1) ** 0.7)
l8r = np.moveaxis(l8r, 0, -1)
l8r[~l8v] = 1.0
c0 = int(round((W30[0] - gt[0]) / S30))
r0 = int(round((gt[3] - W30[3]) / S30))
c1 = int(round((W30[2] - gt[0]) / S30))
r1 = int(round((gt[3] - W30[1]) / S30))
win = np.ma.masked_equal(A[r0:r1, c0:c1], 0)
print("window px:", win.shape, "| l8:", l8.shape)

# ---------------- 版式（cm） ----------------
CM = 1 / 2.54
Wc = 16.0
ratio = (SY1 - SY0) * K / (SX1 - SX0)
WA = 7.55
HA = WA * ratio
PW = 3.62
PH = PW * (W30[3] - W30[1]) * K / (W30[2] - W30[0])
YB = 1.62
Hc = YB + HA + 0.75
fig = plt.figure(figsize=(Wc * CM, Hc * CM), facecolor="white")
ov = fig.add_axes([0, 0, 1, 1], zorder=5)
ov.set_xlim(0, Wc)
ov.set_ylim(0, Hc)
ov.axis("off")


def rect(x, y, w, h):
    return [x / Wc, y / Hc, w / Wc, h / Hc]


def frame(ax, xlim, ylim):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect(K)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(0.5)
        s.set_color("#333333")
    for r in city_rings:
        ax.plot(r[:, 0], r[:, 1], color="#555555", lw=0.22, alpha=0.8)
    for r in study_rings:
        ax.plot(r[:, 0], r[:, 1], color=INK, lw=0.45)


XA = 0.18
XB = XA + WA + 0.42
XC = XB + PW + 0.26
# (a) 全区
ax = fig.add_axes(rect(XA, YB, WA, HA))
frame(ax, (SX0, SX1), (SY0, SY1))
ax.imshow(S, extent=ext_s, origin="upper", cmap=cmap, norm=norm, interpolation="nearest")
ax.annotate("", xy=(101.15, 26.88), xytext=(101.15, 26.48),
            arrowprops=dict(arrowstyle="-|>", lw=0.8, color=INK, mutation_scale=7), zorder=5)
ax.text(101.15, 26.92, "N", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color=INK, zorder=5)
km50 = 50 / 111.32
yb, x0b = 23.47, 100.90
ax.add_patch(Rectangle((x0b - 0.12, yb - 0.17), km50 + 0.62, 0.42, fc="white", ec="none", alpha=0.85, zorder=4))
ax.plot([x0b, x0b + km50], [yb, yb], color=INK, lw=1.2, zorder=5)
for xx in (x0b, x0b + km50 / 2, x0b + km50):
    ax.plot([xx, xx], [yb, yb + 0.07], color=INK, lw=0.8, zorder=5)
ax.text(x0b, yb - 0.05, "0", ha="center", va="top", fontsize=4.8, zorder=5)
ax.text(x0b + km50 / 2, yb - 0.05, "25", ha="center", va="top", fontsize=4.8, zorder=5)
ax.text(x0b + km50, yb - 0.05, "50 km", ha="center", va="top", fontsize=4.8, zorder=5)
ov.text(XA + WA / 2, YB + HA + 0.12, "(a) 2020 年土地覆被分类（全区）", ha="center", va="bottom", fontsize=6.2, color=INK)

# 图例（(a) 下方，3 列 × 2 行，含面积占比）
lx, ly, dx, dy = XA + 0.35, YB - 0.30, 2.38, 0.36
for k in range(6):
    r_, c_ = divmod(k, 3)
    x = lx + c_ * dx
    y = ly - r_ * dy
    ov.add_patch(Rectangle((x, y), 0.30, 0.17, fc=np.array(COL[k]) / 255.0, ec="#555555", lw=0.35))
    ov.text(x + 0.40, y + 0.085, "%s  %.1f%%" % (CLASSES[k + 1], pct[CLASSES[k + 1]]), ha="left", va="center",
            fontsize=5.8, color=INK)

# (b) Landsat 真彩色局部
ax = fig.add_axes(rect(XB, YB + HA - PH, PW, PH))
frame(ax, (W30[0], W30[2]), (W30[1], W30[3]))
ax.imshow(l8r, extent=[W30[0], W30[2], W30[1], W30[3]], origin="upper", interpolation="nearest")
ov.text(XB + PW / 2, YB + HA + 0.12, "(b) Landsat 8 真彩色", ha="center", va="bottom", fontsize=6.2, color=INK)
ov.text(XB + PW / 2, YB + HA - PH - 0.12, "2020 年生长季中值合成", ha="center", va="top", fontsize=5.2, color="#555555")

# (c) 分类结果局部
ax = fig.add_axes(rect(XC, YB + HA - PH, PW, PH))
frame(ax, (W30[0], W30[2]), (W30[1], W30[3]))
ax.imshow(win, extent=[W30[0], W30[2], W30[1], W30[3]], origin="upper", cmap=cmap, norm=norm, interpolation="nearest")
ov.text(XC + PW / 2, YB + HA + 0.12, "(c) 分类结果（同范围）", ha="center", va="bottom", fontsize=6.2, color=INK)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
fig.savefig(OUT + ".png", dpi=600)
fig.savefig(OUT + ".pdf")
print("saved", OUT + ".png | cm: %.1f x %.1f" % (Wc, Hc))
