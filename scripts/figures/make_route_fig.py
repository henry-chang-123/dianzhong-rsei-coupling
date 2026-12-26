# -*- coding: utf-8 -*-
"""图2 技术路线图（16 × 11.9 cm）v2：左列加"监督分类"与"精度验证"分支。v1 备份在 rsei_clf\\figs_backup。"""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

for f in ("msyh.ttc", "msyhbd.ttc"):
    font_manager.fontManager.addfont(os.path.join(r"C:\Windows\Fonts", f))
plt.rcParams.update({"font.family": "Microsoft YaHei", "axes.unicode_minus": False, "pdf.fonttype": 42})

W, H = 16.0, 11.9
CM = 1 / 2.54
fig = plt.figure(figsize=(W * CM, H * CM), facecolor="white")
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")
INK = "#222222"


def box(x, y, w, h, text, fc="#eef3ec", ec="#86a286", fs=6.4, bold=False, lw=0.6):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=fc, ec=ec, lw=lw, zorder=2))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, color=INK,
            linespacing=1.35, fontweight="bold" if bold else "normal", zorder=3)


def arrow(x0, y0, x1, y1, ls="-", color="#444444"):
    ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=6, lw=0.7,
                                 color=color, linestyle=ls, shrinkA=0, shrinkB=0, zorder=1))


# ---------- 左列：RSEI + 监督分类 ----------
LX, LW = 0.35, 7.75
BH = 1.05
YA, YB, YC, YD, YV = 10.55, 8.75, 6.95, 5.15, 3.35
box(LX, YA, LW, BH, "数据：Landsat 5 TM / 8 OLI / 9 OLI\n2010、2015、2020、2024 年 5—10 月（80/136/119/254 景）", bold=True)
box(LX, YB, LW, BH, "影像预处理：辐射定标（C2 L2）→ 云掩膜（QA_PIXEL）\n→ 生长季中值合成 → 镶嵌与裁切；地形因子：SRTM 高程、坡度")
box(LX, YC, LW, BH, "生态指标提取：NDVI 绿度 · WET 湿度 · NDBSI 干度 · LST 热度\nFVC 像元二分模型（NDVI 5%/95% 分位端元）\n"
                    "监督分类特征（2020）：6 个反射率波段 + 5 个指数 + 高程、坡度", fs=6.0)
box(LX, YD, LW, BH, "指标归一化 → 中心化协方差 PCA → PC1（贡献率 66.5%—77.2%）\n→ RSEI → 五级分级（0.2 等间隔）\n"
                    "随机森林监督分类（训练样本取自 WorldCover 2020）→ 6 类土地覆被")
for y0, y1 in ((YA, YB + BH), (YB, YC + BH), (YC, YD + BH), (YD, YV + BH)):
    arrow(LX + LW / 2, y0, LX + LW / 2, y1)

# ---------- 精度验证（左列下方分支） ----------
box(LX, YV, LW, BH, "精度验证（2020）：按预测类分层随机布设 192 个检验点（层内最小间距 2 km）\n"
                    "→ Sentinel-2 10 m 真彩色影像目视判读\n→ 混淆矩阵（OA、Kappa、PA、UA，按层面积加权）",
    fc="#eaf0f7", ec="#7f99b8", fs=6.0)

# ---------- 右列：夜光与耦合 ----------
RX, RW = 8.45, 7.2
box(RX, YA, RW, BH, "VIIRS 夜间灯光\n2015、2020、2024 年年均（MONTHLY_V1）", fc="#f6efe6", ec="#b59a7a", bold=True)
box(RX, YB, RW, BH, "月合成 → 年均 → 按研究区裁切\n辅助数据：WorldPop 人口、SRTM DEM、42 县界", fc="#f6efe6", ec="#b59a7a")
box(RX, YC, RW, BH, "县区均值 → 城镇化指数 u\n（年内极差归一化，下限 0.01）", fc="#f6efe6", ec="#b59a7a")
box(RX, YD, RW, BH, "耦合协调度模型\nC = 2√(ue)/(u+e)，T = (u+e)/2，D = √(CT)\n类型：城市化滞后型 / 生态滞后型 / 同步协调型",
    fc="#eaf0f7", ec="#7f99b8")
for y0, y1 in ((YA, YB + BH), (YB, YC + BH), (YC, YD + BH)):
    arrow(RX + RW / 2, y0, RX + RW / 2, y1)
# RSEI → 耦合协调
arrow(LX + LW, YD + BH / 2, RX, YD + BH / 2)

# ---------- 底部两行 ----------
box(0.35, 1.75, 15.3, 1.0, "结果分析：RSEI 五级结构与转移矩阵 · FVC 交叉验证（r = 0.85—0.89）· 土地覆被分类与精度评价\n"
                           "· 各 RSEI 等级的土地覆被构成 · 夜光变化 · 耦合协调时空演变",
    fc="#f2f2f2", ec="#999999")
arrow(LX + LW / 2, YV, LX + LW / 2, 2.75)
arrow(RX + RW / 2, YD, RX + RW / 2, 2.75)
box(0.35, 0.25, 15.3, 0.95, "地学解释（自然因素 + 人类活动）→ 国土空间规划启示", fc="#f2f2f2", ec="#999999", bold=True)
arrow(8.0, 1.75, 8.0, 1.20)

out = r"E:\知识库\Notes\遥感作业\figs\图2_技术路线图.png"
fig.savefig(out, dpi=600)
print("saved", out)
