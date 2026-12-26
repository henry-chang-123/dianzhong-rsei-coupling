# -*- coding: utf-8 -*-
"""步骤 5：混淆矩阵与精度评价。
输入：val_points.csv（预测类 = 分层依据）、interpretation.csv（盲判结果 ref：1-6，0=无法判读）、
      lc_area_stats.json（各预测类面积 = 层面积）
方法：
  ① 样本混淆矩阵（参考 × 预测 的点数）
  ② 分层估计量（Olofsson et al., 2014）：层 = 预测类，权重 w = A_j / n_j，
     p_ij = Σ w_ij / A_tot（参考 i 预测 j 的面积比例），据此计算 OA、Kappa、PA、UA
  ③ OA 的 95% 置信区间（分层随机抽样方差）
输出：cm_counts.csv、cm_area_pct.csv、accuracy.csv、accuracy_summary.json"""
import os
import csv
import json

import numpy as np

BASE = r"D:\zcode task1\rsei_clf"
DATA = os.path.join(BASE, "data")
CLASSES = {1: "林地", 2: "灌草地", 3: "耕地", 4: "水体", 5: "建设用地", 6: "裸地"}
IDS = [1, 2, 3, 4, 5, 6]

val = {r["vid"]: r for r in csv.DictReader(open(os.path.join(DATA, "val_points.csv"), encoding="utf-8-sig"))}
interp = {r["vid"]: r for r in csv.DictReader(open(os.path.join(DATA, "interpretation.csv"), encoding="utf-8-sig"))}
area = json.load(open(os.path.join(DATA, "lc_area_stats.json"), encoding="utf-8"))["classes"]
A = np.array([area[CLASSES[c]]["km2"] for c in IDS])
A_tot = A.sum()

n = np.zeros((6, 6), dtype=int)       # n[i, j] 参考i 预测j
n_stratum = np.zeros(6, dtype=int)
n_excl, n_missing = 0, 0
for vid, v in val.items():
    j = int(v["pred"]) - 1
    if vid not in interp:
        n_missing += 1
        continue
    i = int(interp[vid]["ref"])
    if i == 0:
        n_excl += 1
        continue
    n[i - 1, j] += 1
    n_stratum[j] += 1
assert n_missing == 0, f"有 {n_missing} 个验证点未判读"

# ① 样本混淆矩阵
row = n.sum(axis=1)
col = n.sum(axis=0)
N = n.sum()
oa_raw = np.trace(n) / N
pe_raw = (row * col).sum() / N ** 2
k_raw = (oa_raw - pe_raw) / (1 - pe_raw)
pa_raw = np.diag(n) / np.where(row > 0, row, np.nan)
ua_raw = np.diag(n) / np.where(col > 0, col, np.nan)

# ② 面积加权（分层估计量）
W = np.diag(A / np.where(n_stratum > 0, n_stratum, np.nan))      # w_j
p = (n * W[:, None].T if False else n * (A / np.where(n_stratum > 0, n_stratum, np.nan))[None, :]) / A_tot
prow, pcol = p.sum(axis=1), p.sum(axis=0)
oa = np.trace(p)
pe = (prow * pcol).sum()
kappa = (oa - pe) / (1 - pe)
pa = np.diag(p) / prow
ua = np.diag(p) / pcol
# 校正后的各地类面积估计（参考类）
area_adj = prow * A_tot

# ③ OA 置信区间（分层随机抽样，层内 SRS；忽略有限总体校正）
var_oa = 0.0
for j in range(6):
    nj = n_stratum[j]
    if nj < 2:
        continue
    phat = n[j, j] / nj
    s2 = nj / (nj - 1) * phat * (1 - phat)
    var_oa += (A[j] ** 2) * s2 / nj
var_oa /= A_tot ** 2
ci95 = 1.96 * np.sqrt(var_oa)
# 各层 UA 的 95% CI（层内二项）
ua_ci = np.array([1.96 * np.sqrt(max(u * (1 - u), 0) / nj) if nj > 0 else np.nan for u, nj in zip(ua, n_stratum)])

names = [CLASSES[c] for c in IDS]
with open(os.path.join(DATA, "cm_counts.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["参考\\预测"] + names + ["行合计"])
    for i in range(6):
        w.writerow([names[i]] + n[i].tolist() + [int(row[i])])
    w.writerow(["列合计"] + col.tolist() + [int(N)])
with open(os.path.join(DATA, "cm_area_pct.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["参考\\预测（占研究区面积 %）"] + names + ["行合计"])
    for i in range(6):
        w.writerow([names[i]] + [round(100 * x, 2) for x in p[i]] + [round(100 * prow[i], 2)])
    w.writerow(["列合计"] + [round(100 * x, 2) for x in pcol] + [round(100 * p.sum(), 2)])
with open(os.path.join(DATA, "accuracy.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["地类", "样本数(层)", "PA_等权%", "UA_等权%", "PA_面积加权%", "UA_面积加权%", "UA_95%CI±%",
                "制图面积_km2", "校正面积_km2"])
    for i in range(6):
        w.writerow([names[i], int(n_stratum[i]), round(100 * pa_raw[i], 1), round(100 * ua_raw[i], 1),
                    round(100 * pa[i], 1), round(100 * ua[i], 1), round(100 * ua_ci[i], 1),
                    round(A[i], 1), round(area_adj[i], 1)])
summary = {
    "n_val_points": len(val), "n_interpreted": int(N), "n_excluded_uncertain": int(n_excl),
    "n_per_stratum": {names[j]: int(n_stratum[j]) for j in range(6)},
    "OA_raw_pct": round(100 * oa_raw, 2), "Kappa_raw": round(float(k_raw), 4),
    "OA_pct": round(100 * oa, 2), "OA_CI95_pct": round(100 * ci95, 2), "Kappa": round(float(kappa), 4),
    "PA_pct": {names[i]: round(100 * pa[i], 1) for i in range(6)},
    "UA_pct": {names[i]: round(100 * ua[i], 1) for i in range(6)},
    "PA_raw_pct": {names[i]: round(100 * pa_raw[i], 1) for i in range(6)},
    "UA_raw_pct": {names[i]: round(100 * ua_raw[i], 1) for i in range(6)},
    "area_km2_mapped": {names[j]: round(A[j], 1) for j in range(6)},
    "area_km2_adjusted": {names[i]: round(area_adj[i], 1) for i in range(6)},
    "cm_counts": n.tolist(), "cm_area_pct": (100 * p).round(3).tolist(),
    "major_errors": [],
}
# 主要错分（面积比例最大的非对角）
for i in range(6):
    for j in range(6):
        if i != j and p[i, j] >= 0.002:
            summary["major_errors"].append({"ref": names[i], "pred": names[j], "area_pct": round(100 * p[i, j], 2),
                                            "of_ref_pct": round(100 * p[i, j] / prow[i], 1)})
summary["major_errors"].sort(key=lambda d: -d["area_pct"])
json.dump(summary, open(os.path.join(DATA, "accuracy_summary.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: summary[k] for k in summary if k not in ("cm_counts", "cm_area_pct")}, ensure_ascii=False, indent=1))
print("counts:\n", n)
print("area %:\n", (100 * p).round(2))
print("S5 DONE")
