# -*- coding: utf-8 -*-
"""在原稿副本末尾追加附录（不改原 240904077-张子恒.docx）：
附录 A 42 县 RSEI 均值（4 期）；附录 B 42 县耦合协调度 D 与类型；附录 C 分类样本与 RSEI×覆被面积；
附录 D 主要处理参数与复现说明。输出：240904077-张子恒_含附录.docx"""
import csv
import hashlib
import json
import os
import shutil

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

KB = r"E:\知识库\Notes\遥感作业"
SRC = os.path.join(KB, "240904077-张子恒.docx")
DST = os.path.join(KB, "240904077-张子恒_含附录.docx")
CLF = r"D:\zcode task1\rsei_clf\data"

print("src md5 before:", hashlib.md5(open(SRC, "rb").read()).hexdigest()[:12])
shutil.copy2(SRC, DST)
doc = Document(DST)


def run_font(run, ea, size, bold=False, ascii_font=None):
    af = ascii_font or ("Times New Roman" if ea == "宋体" else ea)
    run.font.name = af
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    r = run._element.get_or_add_rPr()
    fonts = r.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        r.append(fonts)
    fonts.set(qn("w:ascii"), af)
    fonts.set(qn("w:hAnsi"), af)
    fonts.set(qn("w:eastAsia"), ea)


def para(text="", ea="宋体", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         indent=24.0, before=0, after=0, line=1.5):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Pt(indent) if indent else None
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    if text:
        run_font(p.add_run(text), ea, size, bold)
    return p


def APX1(text):
    return para(text, ea="黑体", size=14, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT,
                indent=0, before=0, after=6, line=1.5)


def APX2(text):
    return para(text, ea="黑体", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT,
                indent=0, before=10, after=4, line=1.5)


def cell_border(cell, side, sz):
    tcPr = cell._tc.get_or_add_tcPr()
    b = tcPr.find(qn("w:tcBorders"))
    if b is None:
        b = OxmlElement("w:tcBorders")
        tcPr.append(b)
    e = b.find(qn("w:" + side))
    if e is None:
        e = OxmlElement("w:" + side)
        b.append(e)
    e.set(qn("w:val"), "single")
    e.set(qn("w:sz"), str(sz))
    e.set(qn("w:space"), "0")
    e.set(qn("w:color"), "000000")


def TBL(cap, headers, rows, widths, note="", font_size=9):
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cpf = cp.paragraph_format
    cpf.first_line_indent = None
    cpf.space_before = Pt(8)
    cpf.space_after = Pt(3)
    cpf.line_spacing = 1.0
    run_font(cp.add_run(cap), "宋体", 10.5, bold=True)

    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    tblPr = t._tbl.tblPr
    for el in tblPr.findall(qn("w:tblBorders")):
        tblPr.remove(el)
    borders = OxmlElement("w:tblBorders")
    for side, val, sz in (("top", "single", 12), ("bottom", "single", 12),
                          ("left", "none", 0), ("right", "none", 0),
                          ("insideH", "none", 0), ("insideV", "none", 0)):
        e = OxmlElement("w:" + side)
        e.set(qn("w:val"), val)
        e.set(qn("w:sz"), str(sz))
        e.set(qn("w:space"), "0")
        e.set(qn("w:color"), "000000" if val == "single" else "auto")
        borders.append(e)
    tblPr.append(borders)
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)

    def set_cell(cell, text, bold=False):
        cell.text = ""
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = None
        p.paragraph_format.line_spacing = 1.0
        p.paragraph_format.space_before = Pt(1.2)
        p.paragraph_format.space_after = Pt(1.2)
        run_font(p.add_run(str(text)), "宋体", font_size, bold=bold)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for j, h in enumerate(headers):
        c = t.rows[0].cells[j]
        set_cell(c, h, bold=True)
        cell_border(c, "bottom", 6)
    for i, row in enumerate(rows):
        for j, v in enumerate(row):
            set_cell(t.rows[i + 1].cells[j], v)
    for j, w in enumerate(widths):
        t.columns[j].width = Cm(w)
        for row in t.rows:
            row.cells[j].width = Cm(w)
    # 行不跨页；首行设"标题行重复"
    for ri, row in enumerate(t.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))
        if ri == 0:
            trPr.append(OxmlElement("w:tblHeader"))
    if note:
        np_ = doc.add_paragraph()
        np_.alignment = WD_ALIGN_PARAGRAPH.LEFT
        npf = np_.paragraph_format
        npf.first_line_indent = None
        npf.space_before = Pt(2)
        npf.space_after = Pt(8)
        npf.line_spacing = 1.0
        run_font(np_.add_run(note), "宋体", 9)
    return t


# ---------------- 读数据 ----------------
rows_a = list(csv.DictReader(open(os.path.join(KB, "RSEI_县均值分级.csv"), encoding="utf-8-sig")))
rows_b = list(csv.DictReader(open(os.path.join(KB, "耦合协调度_分县汇总.csv"), encoding="utf-8-sig")))
rows_a.sort(key=lambda r: r["adcode"])
bname = {r["县名"]: r for r in rows_b}
assert set(bname) == {r["县名"] for r in rows_a}
samples = json.load(open(os.path.join(CLF, "samples_summary.json"), encoding="utf-8"))["per_class"]
cross = list(csv.DictReader(open(os.path.join(CLF, "rsei_lc_crosstab.csv"), encoding="utf-8-sig")))
CLS = ["林地", "灌草地", "耕地", "水体", "建设用地", "裸地"]

# ---------------- 附录 ----------------
# 原稿参考文献后已有用户自己加的分页符，这里不再加分页
APX1("附　录")
para("以下列出正文统计所依据的主要原始数据表与处理参数，供复核；正文表格中已有的内容不再重复（分类面积见正文表 5、混淆矩阵见正文表 6）。",
     before=2, after=4)

# 附录 A
APX2("附录 A　滇中城市群 42 个县级行政单元 RSEI 均值（2010—2024 年）")
_rows = []
for i, r in enumerate(rows_a, 1):
    _rows.append([str(i), r["县名"], r["州市"], r["RSEI_2010"], r["RSEI_2015"], r["RSEI_2020"],
                  r["RSEI_2024"], r["chg_10_24"]])
TBL("表 A1　42 个县级行政单元 RSEI 均值（像元级均值，0—1）",
    ["序号", "县（区、市）", "州市", "2010 年", "2015 年", "2020 年", "2024 年", "变化（2010—2024）"],
    _rows,
    widths=[0.8, 2.2, 1.5, 1.8, 1.8, 1.8, 1.8, 2.5],
    note="注：按行政区划代码排序；“变化”= 2024 年值 − 2010 年值，正值为升高。",
    font_size=8.5)

# 附录 B
APX2("附录 B　42 个县级行政单元耦合协调度 D 及协调类型（2015、2020、2024 年）")
_rows = []
for i, r in enumerate(rows_a, 1):
    b = bname[r["县名"]]
    _rows.append([str(i), r["县名"], r["州市"], b["D_2015"], b["D_2020"], b["D_2024"],
                  b["u_2024"], b["e_2024"], b["类型_2024"]])
TBL("表 B1　42 个县级行政单元耦合协调度 D、城镇化指数 u、生态指数 e（2024 年）及协调类型",
    ["序号", "县（区、市）", "州市", "D2015", "D2020", "D2024", "u2024", "e2024", "协调类型"],
    _rows,
    widths=[0.9, 2.4, 1.3, 1.3, 1.3, 1.3, 1.3, 1.3, 2.2],
    note="注：按行政区划代码排序；三期协调类型完全一致（无县发生变化）。u、e 为年内极差归一化值（下限 0.01）；D = √(C×T)，C = 2√(ue)/(u+e)，T = (u+e)/2。",
    font_size=8.5)

# 附录 C
APX2("附录 C　2020 年土地覆被监督分类的样本、面积与交叉统计")
_rows = []
tot = {"candidates": 0, "pure_30m": 0, "kept": 0, "train": 0, "test": 0}
for c in CLS:
    s = samples[c]
    for k in tot:
        tot[k] += s[k]
    _rows.append([c, str(s["candidates"]), str(s["pure_30m"]), str(s["kept"]), str(s["train"]), str(s["test"])])
_rows.append(["合计", str(tot["candidates"]), str(tot["pure_30m"]), str(tot["kept"]), str(tot["train"]), str(tot["test"])])
TBL("表 C1　各类训练/测试样本统计（ESA WorldCover 2020 标签）",
    ["地类", "候选点数", "30 m 窗纯样本", "保留样本", "训练集", "测试集"],
    _rows,
    widths=[2.0, 1.9, 2.6, 1.6, 1.4, 1.4],
    note="注：候选点按 60 m 格点分层随机抽取；纯样本 = 以候选点为中心的 30 m×30 m 窗口内 WorldCover 类别单一；每类保留上限 400 点（裸地纯样本仅 263 点，全部保留）；训练集与测试集按类以 70%/30% 划分。")

_rows = []
for r in cross:
    _rows.append([r["RSEI等级"] + "（" + r["RSEI范围"] + "）"] + [r[c + "_km2"] for c in CLS] + [r["合计_km2"]])
TBL("表 C2　2020 年各 RSEI 等级内各类土地覆被面积（km²）",
    ["RSEI 等级", "林地", "灌草地", "耕地", "水体", "建设用地", "裸地", "合计"],
    _rows,
    widths=[2.7, 1.8, 1.8, 1.8, 1.3, 1.8, 1.4, 1.6],
    note="注：按 30 m 分类像元与 300 m RSEI 像元（10×10 聚合）逐像元统计，面积经纬度余弦改正；各行合计占研究区各类面积之和因四舍五入存在 ±0.1 km² 误差。")

# 附录 D
doc.add_page_break()
APX2("附录 D　主要处理参数与复现说明")
_notes = [
    "（1）影像与预处理。Landsat Collection 2 Level-2 地表反射率与地表温度产品；2020 年生长季（5—10 月）共 119 景 Landsat 8；按 QA_PIXEL 剔除云（bit 3）、云影（bit 4）与膨胀云（bit 1）；5—10 月逐像元中值合成；SR = DN×2.75×10⁻⁵ − 0.2，LST = DN×0.00341802 + 149 − 273.15（℃），LST 限制在 −10—55 ℃；反射率不大于 0 或近红外反射率大于 1.6 的像元判为无效；按 2×2 分块 300 m 导出后在 ArcGIS Pro 中镶嵌裁切。",
    "（2）RSEI。四指标（NDVI、WET、NDBSI、LST）极差归一化后，对中心化协方差矩阵作特征分解，取第一主成分 PC1（四期方差贡献率 66.5%—77.2%，载荷见表 2），按 NDVI 载荷符号校正后极差归一化至 0—1；按 0.2 等间隔分 5 级。",
    "（3）FVC 像元二分模型。FVC = (NDVI − NDVI_soil)/(NDVI_veg − NDVI_soil)，端元取各期 NDVI 的 5% 与 95% 分位（2010 年 0.270/0.754，2024 年 0.426/0.848）。",
    "（4）城镇化指数与耦合协调度。VIIRS 月合成夜光（avg_rad）2015、2020、2024 年年均值按县统计均值，年内跨县极差归一化（下限 0.01）得 u；县 RSEI 均值同法归一化得 e；C = 2√(ue)/(u+e)，T = (u+e)/2，D = √(C×T)；|u−e|≤0.05 为同步协调型，u>e 为生态滞后型，否则为城市化滞后型。",
    "（5）监督分类。标签源 ESA WorldCover 2020（10 m，11 类）归并 6 类；特征 13 个：B2—B7 六波段、NDVI、NDWI、NDBI、NDBSI、LST、SRTM 高程与坡度；随机森林 100 棵树，随机种子 2020；70%/30% 划分训练（n=1584）/测试（n=679）；分类图 30 m，对反射率掩膜造成的内部空洞（占研究区 2.62%）以最近有效像元类别填补。",
    "（6）独立验证。按预测类别分层随机布设 192 个检验点（林地 42、灌草地 30、耕地 42、水体 25、建设用地 28、裸地 25；层内最小间距 2 km、距训练/测试样本 1 km 以上），以 Sentinel-2 10 m 生长季中值合成真彩色影像（检验点周围 1 km×1 km）盲判读为参考，按 Olofsson 等（2014）分层估计量计算总体精度、Kappa 与生产者/用户精度。",
    "（7）数据留痕。各步处理脚本、样本点表（samples_*.csv）、检验点表（val_points.csv）、目视判读结果（interpretation.csv）、混淆矩阵（cm_counts.csv、cm_area_pct.csv、accuracy.csv）、面积与交叉统计（lc_area_stats.json、rsei_lc_crosstab.csv）、运行参数（run_params.json）与全部运行日志均已留存，结果可复现。",
]
for s in _notes:
    para(s, before=0, after=0, line=1.3)

doc.save(DST)
print("saved", DST, os.path.getsize(DST))
print("src md5 after :", hashlib.md5(open(SRC, "rb").read()).hexdigest()[:12])
