# -*- coding: utf-8 -*-
"""论文补充图：图5 FVC 四期、图9 耦合协调度 D 箱线图"""
import csv
import json
import os

import numpy as np
import rasterio
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import font_manager
from matplotlib.colors import Normalize
from matplotlib.path import Path

STEPS = r"D:\zcode task1\滇中专题图\data\steps"
BN = r"E:\知识库\Notes\遥感作业\data\边界_wgs84.json"
FIGDIR = r"E:\知识库\Notes\遥感作业\figs"
CSV = r"E:\知识库\Notes\遥感作业\耦合协调度_分区统计.csv"
YEARS4 = (2010, 2015, 2020, 2024)
YEARS3 = (2015, 2020, 2024)
EXT = (100.718, 104.820, 23.314, 27.052)
K = 1 / np.cos(np.deg2rad((EXT[2] + EXT[3]) / 2))
CM = 1 / 2.54

for f in ("msyh.ttc", "msyhbd.ttc"):
    font_manager.fontManager.addfont(os.path.join(r"C:\Windows\Fonts", f))
plt.rcParams.update({"font.family": "Microsoft YaHei", "axes.unicode_minus": False,
                     "pdf.fonttype": 42, "ps.fonttype": 42})

bj = json.load(open(BN, encoding="utf-8"))
study_rings = [np.array(r) for rings in bj["滇中城市群"]["features"] for r in rings]
city_rings = [np.array(r) for rings in bj["市行政边界"]["features"] for r in rings]


# ==================== 图5 FVC 四期 ====================
def read_fvc(y):
    with rasterio.open(os.path.join(STEPS, f"FVC_{y}_gdb.tif")) as src:
        a = src.read(1).astype("float64")
        T = src.transform
    a[~np.isfinite(a) | (np.abs(a) > 1e10)] = np.nan
    h, w = a.shape
    ext = [T.c, T.c + w * T.a, T.f + h * T.e, T.f]
    return a, ext


W, H = 16.0, 5.35
fig = plt.figure(figsize=(W * CM, H * CM), facecolor="white")
pw = 3.42
ph = pw * (EXT[3] - EXT[2]) / (EXT[1] - EXT[0]) * K
y0 = 1.32
xs = [0.22 + i * (pw + 0.36) for i in range(4)]
im = None
for i, y in enumerate(YEARS4):
    a, ext = read_fvc(y)
    ax = fig.add_axes([xs[i] / W, y0 / H, pw / W, ph / H])
    im = ax.imshow(a, extent=ext, origin="upper", cmap="YlGn", vmin=0, vmax=1, interpolation="nearest")
    for r in city_rings:
        ax.plot(r[:, 0], r[:, 1], color="#7a7a7a", lw=0.25)
    for r in study_rings:
        ax.plot(r[:, 0], r[:, 1], color="#222222", lw=0.5)
    ax.set_xlim(EXT[0], EXT[1])
    ax.set_ylim(EXT[2], EXT[3])
    ax.set_aspect(K)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(0.5)
        s.set_color("#333333")
    ax.set_title(f"({'abcd'[i]}) {y} 年", fontsize=6.2, pad=2.5)
    if i == 0:
        # 指北针（左上角空白处）
        ax.annotate("", xy=(101.15, 26.88), xytext=(101.15, 26.48),
                    arrowprops=dict(arrowstyle="-|>", lw=0.8, color="#222222", mutation_scale=7), zorder=5)
        ax.text(101.15, 26.92, "N", ha="center", va="bottom", fontsize=6.2, fontweight="bold", color="#222222", zorder=5)
        # 比例尺 0—50 km（左下角空白处，按纬度换算：1° ≈ 111.3 km）
        km50 = 50 / 111.32
        yb = 23.48
        x0b = 100.92
        ax.add_patch(plt.matplotlib.patches.Rectangle((x0b - 0.10, yb - 0.30), km50 + 0.55, 0.52,
                                                     fc="white", ec="none", alpha=0.85, zorder=4))
        ax.plot([x0b, x0b + km50], [yb, yb], color="#222222", lw=1.2, zorder=5)
        for xx in (x0b, x0b + km50 / 2, x0b + km50):
            ax.plot([xx, xx], [yb, yb + 0.08], color="#222222", lw=0.8, zorder=5)
        ax.text(x0b, yb - 0.06, "0", ha="center", va="top", fontsize=4.8, zorder=5)
        ax.text(x0b + km50, yb - 0.06, "50 km", ha="center", va="top", fontsize=4.8, zorder=5)
# 色带
cw, cx = 7.0, 4.5
cax = fig.add_axes([cx / W, 0.42 / H, cw / W, 0.16 / H])
cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[0, 0.2, 0.4, 0.6, 0.8, 1.0])
cb.ax.tick_params(labelsize=5.5, length=1.5, width=0.4, pad=1.0)
cb.outline.set_linewidth(0.35)
cb.ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
cax.set_title("植被覆盖度 FVC", fontsize=5.8, pad=2)
out5 = os.path.join(FIGDIR, "图5_FVC四期.png")
fig.savefig(out5, dpi=600)
plt.close(fig)
print("saved", out5)

# ==================== 图9 D 值箱线图 ====================
rows = list(csv.DictReader(open(CSV, encoding="utf-8-sig")))
vals = {y: np.array([float(r["D"]) for r in rows if r["year"] == str(y)]) for y in YEARS3}

W, H = 12.0, 7.6
fig = plt.figure(figsize=(W * CM, H * CM), facecolor="white")
ax = fig.add_axes([1.35 / W, 1.15 / H, (W - 1.85) / W, (H - 1.65) / H])
colors = ["#c7d9ec", "#9ec9a6", "#f2c4a0"]
bp = ax.boxplot([vals[y] for y in YEARS3], positions=[1, 2, 3], widths=0.5, patch_artist=True,
                showfliers=False, medianprops=dict(color="#c0392b", lw=1.4),
                whiskerprops=dict(lw=0.8, color="#444444"), capprops=dict(lw=0.8, color="#444444"),
                boxprops=dict(lw=0.7, edgecolor="#444444"))
for patch, c in zip(bp["boxes"], colors):
    patch.set_facecolor(c)
rng = np.random.default_rng(7)
for i, y in enumerate(YEARS3):
    x = 1 + i + rng.uniform(-0.16, 0.16, size=len(vals[y]))
    ax.scatter(x, vals[y], s=8, color="#333333", alpha=0.55, lw=0, zorder=3)
    med = float(np.median(vals[y]))
    ax.text(1 + i, med + 0.022, "中位 %.3f" % med, ha="center", va="bottom", fontsize=5.6, color="#c0392b")
ax.set_xticks([1, 2, 3])
ax.set_xticklabels(["2015 年", "2020 年", "2024 年"], fontsize=6.5)
ax.set_ylabel("耦合协调度 D", fontsize=6.8)
ax.tick_params(axis="y", labelsize=6)
ax.set_ylim(0, 0.9)
ax.set_xlim(0.45, 3.55)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.grid(axis="y", ls=":", lw=0.4, color="#bbbbbb", alpha=0.7)
ax.set_axisbelow(True)
# 标注最高/最低县
for i, y in enumerate(YEARS3):
    imax = int(vals[y].argmax()); imin = int(vals[y].argmin())
    cname = [r["county"] for r in rows if r["year"] == str(y)]
    ax.annotate(cname[imax], (1 + i, vals[y][imax]), xytext=(8, 0), textcoords="offset points", fontsize=5, va="center")
    ax.annotate(cname[imin], (1 + i, vals[y][imin]), xytext=(8, -2), textcoords="offset points", fontsize=5, va="center")
out9 = os.path.join(FIGDIR, "图9_D值箱线图.png")
fig.savefig(out9, dpi=600)
plt.close(fig)
print("saved", out9)
