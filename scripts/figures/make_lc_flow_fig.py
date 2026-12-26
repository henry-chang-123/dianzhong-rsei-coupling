# -*- coding: utf-8 -*-
"""论文图：监督分类与精度验证处理流程组图（三行九幅，样式同图 3）。
运行环境：ArcGIS Pro Python。
行 1 样本与特征：(a) WorldCover 2020 + 训练样本点 (b) Landsat 8 真彩色 (c) 特征影像 NDVI
行 2 随机森林分类：(d) 分类结果局部 (e) 全区分类结果 (f) Sentinel-2 真彩色局部
行 3 精度验证：(g) 同范围分类结果 (h) 检验点图块 (i) 混淆矩阵"""
import os
import csv
import json

import numpy as np
from osgeo import gdal
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker as mticker
from matplotlib import font_manager
from matplotlib.colors import ListedColormap, BoundaryNorm
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle

BASE = r"D:\zcode task1\rsei_clf"
DATA = os.path.join(BASE, "data")
BN = r"E:\知识库\Notes\遥感作业\data\边界_wgs84.json"
OUT = os.path.join(BASE, "figs", "图_监督分类与精度验证流程")
CLASSES = {1: "林地", 2: "灌草地", 3: "耕地", 4: "水体", 5: "建设用地", 6: "裸地"}
COL = [(58, 143, 58), (201, 221, 138), (243, 212, 107), (91, 155, 213), (232, 96, 90), (191, 168, 143)]
WC_MAP = {10: 1, 20: 2, 30: 2, 40: 3, 50: 5, 60: 6, 70: 6, 80: 4, 90: 4, 95: 1, 100: 6}
EXAMPLES = os.environ.get("EXAMPLES", "")        # 面板 (h) 的 4 个检验点，如 "V012,V101,V150,V180"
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

ss = json.load(open(os.path.join(DATA, "samples_summary.json"), encoding="utf-8"))["per_class"]
acc = json.load(open(os.path.join(DATA, "accuracy_summary.json"), encoding="utf-8"))
rp = json.load(open(os.path.join(DATA, "run_params.json"), encoding="utf-8"))
fw = json.load(open(os.path.join(DATA, "fig_win.json")))
W30, W12 = fw["w30"], fw["w12"]

cmap6 = ListedColormap(np.array(COL) / 255.0)
norm6 = BoundaryNorm([0.5, 1.5, 2.5, 3.5, 4.5, 5.5, 6.5], 6)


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


def to8(a, smax=0.32, gamma=0.7):
    ok = np.all(np.isfinite(a), axis=0)
    v = np.moveaxis(np.clip(np.nan_to_num(a) / smax, 0, 1) ** gamma, 0, -1)
    v[~ok] = 1.0
    return v


ds = gdal.Open(os.path.join(DATA, "lc2020_rf_filled.tif"))   # 空洞填补后的分类栅格
A = ds.ReadAsArray()
gt = ds.GetGeoTransform()


def cut(box):
    c0, r0 = int(round((box[0] - gt[0]) / S30)), int(round((gt[3] - box[3]) / S30))
    c1, r1 = int(round((box[2] - gt[0]) / S30)), int(round((gt[3] - box[1]) / S30))
    return np.ma.masked_equal(A[r0:r1, c0:c1], 0)


wc = np.load(os.path.join(DATA, "fig_win", "wc30km.npy"))[0]
lut = np.zeros(256, dtype=np.uint8)
for k, v in WC_MAP.items():
    lut[k] = v
wc6 = np.ma.masked_equal(lut[wc], 0)
l8 = to8(np.load(os.path.join(DATA, "fig_win", "l8_rgb30km.npy")))
nd = np.load(os.path.join(DATA, "fig_win", "l8_ndvi_lst30km.npy"))
ndvi = nd[0].astype("float64")
ndvi[~np.isfinite(ndvi)] = np.nan
s2 = to8(np.load(os.path.join(DATA, "fig_win", "s2_rgb12km.npy")))
tr = [(float(r["lon"]), float(r["lat"]), int(r["class"])) for r in csv.DictReader(
    open(os.path.join(DATA, "samples_train.csv"), encoding="utf-8-sig"))]
tr = [(x, y, c) for x, y, c in tr if W30[0] <= x <= W30[2] and W30[1] <= y <= W30[3]]
whole = np.ma.masked_equal(block_mode(A, 6), 0)
whole_ext = [gt[0], gt[0] + whole.shape[1] * 6 * S30, gt[3] - whole.shape[0] * 6 * S30, gt[3]]
print("train pts in window:", len(tr), "| whole:", whole.shape)

# ---------------- 版式（cm） ----------------
CM = 1 / 2.54
Wc = 16.0
LEFT, GAP, PW = 2.5, 0.42, 3.0
CBZ, TZ, RG, M0, MB, LEG = 0.5, 0.6, 0.24, 0.25, 0.12, 0.46
cols = [LEFT + i * (PW + GAP) for i in range(4)]
ROWH = PW + CBZ + TZ
Hc = M0 + 3 * ROWH + 2 * RG + LEG + MB


def row_bottom(i):
    return Hc - M0 - (i + 1) * ROWH + CBZ + TZ + i * RG


def rect(x, y, w, h):
    return [x / Wc, y / Hc, w / Wc, h / Hc]


fig = plt.figure(figsize=(Wc * CM, Hc * CM), facecolor="white")
ov = fig.add_axes([0, 0, 1, 1], zorder=5)
ov.set_xlim(0, Wc)
ov.set_ylim(0, Hc)
ov.axis("off")


def frame(ax, xlim, ylim, rings=True):
    ax.set_xlim(*xlim)
    ax.set_ylim(*ylim)
    ax.set_aspect(K)
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_linewidth(0.5)
        s.set_color("#333333")
    if rings:
        for r in city_rings:
            ax.plot(r[:, 0], r[:, 1], color="#555555", lw=0.22, alpha=0.8)
        for r in study_rings:
            ax.plot(r[:, 0], r[:, 1], color=INK, lw=0.4)


def new_ax(col, row):
    yb = row_bottom(row)
    return fig.add_axes(rect(cols[col], yb, PW, PW)), yb


def title(col, row, text, yb=None):
    yb = row_bottom(row) if yb is None else yb
    ov.text(cols[col] + PW / 2, yb - 0.42, text, ha="center", va="top", fontsize=6.0, linespacing=1.25, color=INK)


def arrow(x0, y0, x1, y1):
    ov.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=6,
                                 lw=0.7, color="#444444", shrinkA=0, shrinkB=0))


def band_box(row, head, sub):
    yb, yt = row_bottom(row), row_bottom(row) + PW
    x0, x1 = 0.12, LEFT - 0.16
    ov.add_patch(FancyBboxPatch((x0, yb - 0.05), x1 - x0, yt - yb + 0.1,
                                boxstyle="round,pad=0,rounding_size=0.12", fc="#EEF3EC", ec="#9DB59B", lw=0.6))
    xm = (x0 + x1) / 2
    ov.text(xm, (yb + yt) / 2 + 0.28, head, ha="center", va="center", fontsize=7.2, fontweight="bold", color=INK)
    ov.text(xm, (yb + yt) / 2 - 0.3, sub, ha="center", va="center", fontsize=5.6, color="#444444", linespacing=1.3)


def note_box(row, lines):
    yb, yt = row_bottom(row), row_bottom(row) + PW
    x = cols[3]
    ov.add_patch(FancyBboxPatch((x, yb), PW, yt - yb, boxstyle="round,pad=0,rounding_size=0.12",
                                fc="#F6F6F6", ec="#BBBBBB", lw=0.5))
    ov.text(x + 0.13, yt - 0.12, "\n".join(lines), ha="left", va="top", fontsize=4.9, color=INK, linespacing=1.22)


def band_arrow(row):
    arrow(1.13, row_bottom(row) - 0.05, 1.13, row_bottom(row + 1) + PW + 0.1)


def row_arrows(row):
    ym = row_bottom(row) + PW / 2
    for i in range(2):
        arrow(cols[i] + PW + 0.06, ym, cols[i + 1] - 0.06, ym)


# ---------------- 行 1 ----------------
ax, yb = new_ax(0, 0)
frame(ax, (W30[0], W30[2]), (W30[1], W30[3]), rings=False)
ax.imshow(wc6, extent=[W30[0], W30[2], W30[1], W30[3]], origin="upper", cmap=cmap6, norm=norm6, interpolation="nearest")
xs, ys, cs = zip(*tr)
ax.scatter(xs, ys, s=2.6, facecolors="white", edgecolors="black", linewidths=0.35, zorder=5)
title(0, 0, "(a) WorldCover 2020\n与训练样本点（白点）", yb)

ax, yb = new_ax(1, 0)
frame(ax, (W30[0], W30[2]), (W30[1], W30[3]), rings=False)
ax.imshow(l8, extent=[W30[0], W30[2], W30[1], W30[3]], origin="upper", interpolation="nearest")
title(1, 0, "(b) Landsat 8 真彩色\n（2020 年生长季中值合成）", yb)

ax, yb = new_ax(2, 0)
frame(ax, (W30[0], W30[2]), (W30[1], W30[3]), rings=False)
im = ax.imshow(ndvi, extent=[W30[0], W30[2], W30[1], W30[3]], origin="upper", cmap="YlGn", vmin=0, vmax=0.8,
               interpolation="nearest")
cax = fig.add_axes(rect(cols[2] + 0.06, yb - 0.17, PW - 0.12, 0.12))
cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[0, 0.2, 0.4, 0.6, 0.8])
cb.ax.tick_params(labelsize=5.0, length=1.5, width=0.4, pad=1.0)
cb.ax.xaxis.set_major_formatter(mticker.FormatStrFormatter("%.1f"))
cb.outline.set_linewidth(0.35)
title(2, 0, "(c) 特征影像\n（以 NDVI 为例）", yb)
row_arrows(0)
band_box(0, "训练样本", "WorldCover 2020\n分层随机抽样")
note_box(0, [
    "样本：ESA WorldCover 2020",
    "（10 m）归并为 6 类",
    "① 每类随机抽候选点",
    "   1200 个（60 m 格点）",
    "② 30 m 窗纯度过滤",
    "③ 提取 13 个特征值",
    "   （11 光谱指数 + 高程坡度）",
    "④ 每类留 263—400 点",
    f"   70% 训练（n={rp['n_train']}）",
    f"   30% 测试（n={rp['n_test']}）",
])

# ---------------- 行 2 ----------------
ax, yb = new_ax(0, 1)
frame(ax, (W30[0], W30[2]), (W30[1], W30[3]), rings=False)
ax.imshow(cut(W30), extent=[W30[0], W30[2], W30[1], W30[3]], origin="upper", cmap=cmap6, norm=norm6, interpolation="nearest")
title(0, 1, "(d) 随机森林分类结果（局部）", yb)

ax, yb = new_ax(1, 1)
frame(ax, (SX0, SX1), (SY0, SY1))
ax.imshow(whole, extent=whole_ext, origin="upper", cmap=cmap6, norm=norm6, interpolation="nearest")
ax.add_patch(Rectangle((W30[0], W30[1]), W30[2] - W30[0], W30[3] - W30[1], fill=False, ec="black", lw=0.6))
ax.add_patch(Rectangle((W12[0], W12[1]), W12[2] - W12[0], W12[3] - W12[1], fill=False, ec="#B03A2E", lw=0.6, ls=(0, (2.5, 1.8))))
title(1, 1, "(e) 分类结果（全区）\n黑框/红框为 (d)/(f)(g) 范围", yb)

ax, yb = new_ax(2, 1)
frame(ax, (W12[0], W12[2]), (W12[1], W12[3]), rings=False)
ax.imshow(s2, extent=[W12[0], W12[2], W12[1], W12[3]], origin="upper", interpolation="nearest")
title(2, 1, "(f) Sentinel-2 真彩色\n（局部，10 m）", yb)
row_arrows(1)
band_box(1, "随机森林分类", "13 个特征\n逐像元分类")
note_box(1, [
    "特征 13 个：",
    "B2—B7 六波段 + NDVI、",
    "NDWI、NDBI、NDBSI、LST、",
    "高程 ELEV、坡度 SLOPE",
    f"随机森林 {rp['n_trees']} 棵树",
    f"种子 {rp['seed']}（可复现）",
    "逐像元分类 → 6 类",
    "留出测试（WC 标签）：",
    f"OA = {100 * rp['holdout_worldcover']['OA']:.1f}%",
    f"Kappa = {rp['holdout_worldcover']['kappa']:.3f}",
    "（仅反映拟合，非独立验证）",
    "4×4 分块导出 → 镶嵌",
    "→ 裁切、入库核对",
])

# ---------------- 行 3 ----------------
ax, yb = new_ax(0, 2)
frame(ax, (W12[0], W12[2]), (W12[1], W12[3]), rings=False)
ax.imshow(cut(W12), extent=[W12[0], W12[2], W12[1], W12[3]], origin="upper", cmap=cmap6, norm=norm6, interpolation="nearest")
title(0, 2, "(g) 分类结果（同范围）", yb)

# (h) 检验点图块 2×2
axh, yb = new_ax(1, 2)
frame(axh, (0, 1), (0, 1), rings=False)
axh.set_aspect("auto")
ids = EXAMPLES.split(",") if EXAMPLES else []
val = {r["vid"]: r for r in csv.DictReader(open(os.path.join(DATA, "val_points.csv"), encoding="utf-8-sig"))}
interp = {r["vid"]: r for r in csv.DictReader(open(os.path.join(DATA, "interpretation.csv"), encoding="utf-8-sig"))}
sub = (PW - 0.12) / 2
XMin, YMin, XMax, YMax = json.load(open(os.path.join(DATA, "ingest_check.json"), encoding="utf-8"))["gdb_extent"]
for k, vid in enumerate(ids[:4]):
    r_, c_ = divmod(k, 2)
    x = cols[1] + 0.04 + c_ * (sub + 0.04)
    y = yb + 0.04 + (1 - r_) * (sub + 0.04)
    th = np.load(os.path.join(DATA, "thumbs_raw", f"{vid}_grow.npy"))
    sax = fig.add_axes(rect(x, y, sub, sub))
    c = float(val[vid]["lon"])
    lat = float(val[vid]["lat"])
    dlat = 500 / 111132.95
    dlon = 500 / (111319.49 * np.cos(np.radians(lat)))
    sax.imshow(to8(th), extent=[c - dlon, c + dlon, lat - dlat, lat + dlat], origin="upper",
               interpolation="nearest")
    sax.set_xticks([])
    sax.set_yticks([])
    for s in sax.spines.values():
        s.set_linewidth(0.4)
        s.set_color("#333333")
    # 中心 30 m 像元框（Landsat 网格）
    cw = ch = S30
    left = XMin + int(val[vid]["col"]) * cw
    top = YMax - int(val[vid]["row"]) * ch
    sax.add_patch(Rectangle((left, top - ch), cw, ch, fill=False, ec="yellow", lw=0.9))
    sax.set_xlim(c - dlon, c + dlon)
    sax.set_ylim(lat - dlat, lat + dlat)
    ov.text(x + sub / 2, y - 0.02, vid, ha="center", va="top", fontsize=4.6, color=INK)
title(1, 2, "(h) 检验点的 Sentinel-2 真彩色图块\n（黄框为被判读的 30 m 像元）", yb)

# (i) 混淆矩阵
axi, yb = new_ax(2, 2)
P = np.array(acc["cm_area_pct"])
im = axi.imshow(P, cmap="Blues", vmin=0, vmax=max(P.max(), 50))
for i in range(6):
    for j in range(6):
        axi.text(j, i, "%.1f" % P[i, j] if P[i, j] >= 0.05 else "—", ha="center", va="center", fontsize=4.3,
                 color="white" if P[i, j] > 0.6 * P.max() else INK)
ab = ["林", "草", "耕", "水", "建", "裸"]
axi.set_xticks(range(6))
axi.set_yticks(range(6))
axi.set_xticklabels(ab, fontsize=5.2)
axi.set_yticklabels(ab, fontsize=5.2)
axi.tick_params(length=0, pad=1.5)
axi.set_xlabel("预测类别", fontsize=5.4, labelpad=1)
axi.set_ylabel("参考类别", fontsize=5.4, labelpad=1)
for s in axi.spines.values():
    s.set_linewidth(0.4)
cax = fig.add_axes(rect(cols[2] + 0.06, yb - 0.17, PW - 0.12, 0.12))
cb = fig.colorbar(im, cax=cax, orientation="horizontal", ticks=[0, 20, 40])
cb.ax.tick_params(labelsize=4.8, length=1.5, width=0.4, pad=1.0)
cb.outline.set_linewidth(0.35)
title(2, 2, "(i) 混淆矩阵（面积加权，%）", yb)
row_arrows(2)
band_box(2, "精度验证", "Sentinel-2 目视判读\n混淆矩阵")
ua = acc["UA_raw_pct"]
pa = acc["PA_raw_pct"]
note_box(2, [
    f"按预测类分层随机布设 {acc['n_val_points']} 点",
    "（层内最小间距 2 km）",
    "S2 10 m 真彩色盲判：",
    "判读时不知道预测类别",
    f"可判读 {acc['n_interpreted']} 点，"
    f"无法判读 {acc['n_excluded_uncertain']} 点",
    "分层估计（Olofsson 2014）：",
    f"OA = {acc['OA_pct']:.1f}%（CI ±{acc['OA_CI95_pct']:.1f}）",
    f"Kappa = {acc['Kappa']:.3f}",
    "PA%：林54 草29 耕34",
    "        水88 建63 裸35",
    "UA%：林62 草43 耕24",
    "        水60 建61 裸36",
])
band_arrow(0)
band_arrow(1)

# 图例
lx0 = Wc / 2 - (6 * 2.05) / 2
for k in range(6):
    x = lx0 + k * 2.05
    ov.add_patch(Rectangle((x, MB + 0.04), 0.26, 0.15, fc=np.array(COL[k]) / 255.0, ec="#555555", lw=0.35))
    ov.text(x + 0.33, MB + 0.115, CLASSES[k + 1], ha="left", va="center", fontsize=5.8, color=INK)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
fig.savefig(OUT + ".png", dpi=600)
fig.savefig(OUT + ".pdf")
print("saved", OUT + ".png | cm: %.1f x %.1f" % (Wc, Hc))
