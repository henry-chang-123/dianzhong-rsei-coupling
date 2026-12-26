# -*- coding: utf-8 -*-
"""遥感地学分析结课论文 · 草版 docx（按考核要求排版）"""
import os
import re
import json
import csv

from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_ALIGN_VERTICAL
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn

ROOT = r"E:\知识库\Notes\遥感作业"
FIGS = os.path.join(ROOT, "figs")
OUT = os.path.join(ROOT, "240904077-张子恒.docx")
BG = os.path.join(ROOT, "data", "封面底图.png")
LOGO = os.path.join(ROOT, "data", "封面logo.png")
# 监督分类与精度验证的数字一律取自 D:\zcode task1\rsei_clf\data（步骤留痕），不手抄
CLF = r"D:\zcode task1\rsei_clf\data"
SS = json.load(open(os.path.join(CLF, "samples_summary.json"), encoding="utf-8"))["per_class"]
ACC = json.load(open(os.path.join(CLF, "accuracy_summary.json"), encoding="utf-8"))
AREA = json.load(open(os.path.join(CLF, "lc_area_stats.json"), encoding="utf-8"))
RP = json.load(open(os.path.join(CLF, "run_params.json"), encoding="utf-8"))
CROSS = list(csv.DictReader(open(os.path.join(CLF, "rsei_lc_crosstab.csv"), encoding="utf-8-sig")))
CLS = ["林地", "灌草地", "耕地", "水体", "建设用地", "裸地"]

doc = Document()
doc.core_properties.title = "基于 Google Earth Engine 与多源遥感数据的滇中城市群城镇化—生态环境耦合协调时空分析（2010—2024）"
doc.core_properties.author = "张子恒"

# ---------- 页面 ----------
s1 = doc.sections[0]
s1.page_width, s1.page_height = Cm(21.0), Cm(29.7)
for attr in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
    setattr(s1, attr, Cm(0))

# 默认样式
normal = doc.styles["Normal"]
normal.font.name = "Times New Roman"
normal.font.size = Pt(12)
normal.font.color.rgb = RGBColor(0, 0, 0)
rpr = normal.element.get_or_add_rPr()
rf = rpr.find(qn("w:rFonts"))
if rf is None:
    rf = OxmlElement("w:rFonts")
    rpr.append(rf)
rf.set(qn("w:eastAsia"), "宋体")
normal.paragraph_format.space_before = Pt(0)
normal.paragraph_format.space_after = Pt(0)
normal.paragraph_format.line_spacing = 1.5


def run_font(run, ea, size, bold=False, sup=False, ascii_font=None):
    af = ascii_font or ("Times New Roman" if ea == "宋体" else ea)
    run.font.name = af
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor(0, 0, 0)
    if sup:
        run.font.superscript = True
    r = run._element.get_or_add_rPr()
    fonts = r.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        r.append(fonts)
    fonts.set(qn("w:ascii"), af)
    fonts.set(qn("w:hAnsi"), af)
    fonts.set(qn("w:eastAsia"), ea)


def para(text="", ea="宋体", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
         indent=24.0, before=0, after=0, line=1.5, keep=False, sup_cite=False, ascii_font=None):
    p = doc.add_paragraph()
    p.alignment = align
    pf = p.paragraph_format
    pf.first_line_indent = Pt(indent) if indent else None
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.line_spacing = line
    pf.keep_with_next = False          # 不设与下段同页，避免 Word 显示小黑方块
    if sup_cite:
        parts = re.split(r"(\[\d+(?:[-,，]\d+)*\])", text)
        for part in parts:
            if not part:
                continue
            r = p.add_run(part)
            is_c = bool(re.fullmatch(r"\[\d+(?:[-,，]\d+)*\]", part))
            run_font(r, ea, size, bold, sup=is_c, ascii_font=ascii_font)
    elif text:
        r = p.add_run(text)
        run_font(r, ea, size, bold, ascii_font=ascii_font)
    return p


def H1(text):
    return para(text, ea="黑体", size=14, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT,
                indent=0, before=14, after=6, line=1.5, keep=False)


def H2(text):
    return para(text, ea="黑体", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT,
                indent=0, before=8, after=4, line=1.5, keep=False)


def H3(text):
    return para(text, ea="宋体", size=12, bold=False, align=WD_ALIGN_PARAGRAPH.JUSTIFY,
                indent=24.0, before=3, after=0, line=1.5, keep=False)


def FIG(path, cap, note="", width=14.0):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.first_line_indent = None
    pf.space_before = Pt(6)
    pf.space_after = Pt(2)
    pf.line_spacing = 1.0
    pf.keep_with_next = False
    p.add_run().add_picture(path, width=Cm(width))
    cp = doc.add_paragraph()
    cp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cpf = cp.paragraph_format
    cpf.first_line_indent = None
    cpf.space_before = Pt(0)
    cpf.space_after = Pt(2)
    cpf.line_spacing = 1.0
    cpf.keep_with_next = False
    r = cp.add_run(cap)
    run_font(r, "宋体", 10.5, bold=True)
    if note:
        np_ = doc.add_paragraph()
        np_.alignment = WD_ALIGN_PARAGRAPH.CENTER
        npf = np_.paragraph_format
        npf.first_line_indent = None
        npf.space_before = Pt(0)
        npf.space_after = Pt(8)
        npf.line_spacing = 1.0
        r = np_.add_run(note)
        run_font(r, "宋体", 9)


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
    cpf.keep_with_next = False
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
        p.paragraph_format.space_before = Pt(1.5)
        p.paragraph_format.space_after = Pt(1.5)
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
    for ri, row in enumerate(t.rows):
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        if ri < len(t.rows) - 1:
            for c in row.cells:
                for pp in c.paragraphs:
                    pp.paragraph_format.keep_with_next = False
    if note:
        np_ = doc.add_paragraph()
        np_.alignment = WD_ALIGN_PARAGRAPH.LEFT
        npf = np_.paragraph_format
        npf.first_line_indent = None
        npf.space_before = Pt(2)
        npf.space_after = Pt(8)
        npf.line_spacing = 1.0
        run_font(np_.add_run(note), "宋体", 9)


def add_bg_picture(p, img, w_cm, h_cm):
    """把图片锚定为衬于文字下方的整页背景"""
    run = p.add_run()
    run.add_picture(img, width=Cm(w_cm), height=Cm(h_cm))
    drawing = run._r.find(qn("w:drawing"))
    inline = drawing.find(qn("wp:inline"))
    WP = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
    anchor = parse_xml(
        '<wp:anchor xmlns:wp="%s" distT="0" distB="0" distL="0" distR="0" simplePos="0" '
        'relativeHeight="1" behindDoc="1" locked="0" layoutInCell="1" allowOverlap="1">'
        '<wp:simplePos x="0" y="0"/>'
        '<wp:positionH relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionH>'
        '<wp:positionV relativeFrom="page"><wp:posOffset>0</wp:posOffset></wp:positionV>'
        '</wp:anchor>' % WP)
    for ch in list(inline):
        tag = ch.tag.split("}")[1]
        if tag == "docPr":
            anchor.append(parse_xml('<wp:wrapNone xmlns:wp="%s"/>' % WP))
        anchor.append(ch)
    drawing.replace(inline, anchor)


# ==================== 封面 ====================
p_bg = doc.add_paragraph()
p_bg.paragraph_format.line_spacing = Pt(1)
p_bg.paragraph_format.space_before = Pt(0)
p_bg.paragraph_format.space_after = Pt(0)
add_bg_picture(p_bg, BG, 21.0, 29.7)

p = doc.add_paragraph()
p.alignment = WD_ALIGN_PARAGRAPH.CENTER
p.paragraph_format.line_spacing = 1.0
p.paragraph_format.space_before = Cm(1.6)
p.add_run().add_picture(LOGO, width=Cm(15.5))

para("《遥感地学分析》课程论文", ea="黑体", size=24, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
     indent=0, before=48, after=0, line=1.2)
para("基于 Google Earth Engine 与多源遥感数据的", ea="黑体", size=18, bold=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, before=36, after=2, line=1.4)
para("滇中城市群城镇化—生态环境耦合协调时空分析", ea="黑体", size=18, bold=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, before=0, after=2, line=1.4)
para("（2010—2024）", ea="黑体", size=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER,
     indent=0, before=0, after=0, line=1.4)

for k, v in (("学　　院", "资源与环境科学学院"), ("专　　业", "地理科学"), ("学　　号", "240904077"),
             ("姓　　名", "张子恒"), ("指导教师", "＿＿＿＿＿＿＿＿＿"), ("日　　期", "2026 年 12 月")):
    _cp = para("%s：%s" % (k, v), ea="楷体", size=16, bold=True, align=WD_ALIGN_PARAGRAPH.LEFT,
               indent=0, before=(40 if k == "学　　院" else 2), after=2, line=1.5)
    _cp.paragraph_format.left_indent = Pt(185.6)   # 左对齐同栏；整块宽 14 em×16pt=224pt，居中缩进 (595.3-224)/2

# ==================== 正文分节 ====================
s2 = doc.add_section(WD_SECTION.NEW_PAGE)
s2.page_width, s2.page_height = Cm(21.0), Cm(29.7)
s2.left_margin = s2.right_margin = Cm(3.18)
s2.top_margin = s2.bottom_margin = Cm(2.54)
s2.header.is_linked_to_previous = False
s2.footer.is_linked_to_previous = False
_sectPr = s2._sectPr
_cols = _sectPr.find(qn("w:cols"))
if _cols is not None:
    _pg = OxmlElement("w:pgNumType")
    _pg.set(qn("w:start"), "1")
    _cols.addprevious(_pg)
fp = s2.footer.paragraphs[0]
fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
fld = OxmlElement("w:fldSimple")
fld.set(qn("w:instr"), " PAGE ")
fr = OxmlElement("w:r")
ft = OxmlElement("w:t")
ft.text = "1"
fr.append(ft)
fld.append(fr)
fp._p.append(fld)
for r in fp.runs:
    run_font(r, "宋体", 9)

# ---------- 题目与作者 ----------
para("基于 Google Earth Engine 与多源遥感数据的滇中城市群城镇化—生态环境耦合协调时空分析（2010—2024）",
     ea="黑体", size=18, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, before=0, after=0, line=1.25)
para("", indent=0, line=1.0)
para("资源与环境科学学院　地理科学专业　240904077　张子恒", ea="楷体", size=12, bold=True,
     align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, before=0, after=8, line=1.0)

ABSTRACT = (
    "滇中城市群是云南省城镇化与经济发展的核心区域，也是长江上游生态安全屏障的重要组成部分。本文以滇中城市群 42 个县级行政单元为研究区，"
    "基于 Google Earth Engine 平台，利用 2010、2015、2020、2024 年 5—10 月 Landsat 5/8/9 影像构建遥感生态指数（RSEI），"
    "结合植被覆盖度（FVC）像元二分模型、VIIRS 夜间灯光数据与 WorldPop 人口数据，采用耦合协调度模型分析城镇化与生态环境的耦合协调特征；"
    "并以 WorldCover 2020 为样本、结合光谱—指数—地形特征构建随机森林，开展 2020 年土地覆被监督分类，以 Sentinel-2 影像目视判读进行独立精度验证。"
    "结果表明：（1）四期 RSEI 均值介于 0.540—0.579，以中等和良等级为主，二者合计占 84.6%—93.1%；2010—2024 年良及以上等级面积占比由 36.1% 升至 46.3%，"
    "较差及以下由 9.0% 降至 6.5%，34 个县区 RSEI 均值上升。（2）FVC 四期均值为 0.570—0.636，与 RSEI 的像元相关系数为 0.847—0.889；"
    "夜间灯光 2015—2024 年持续增强，高值集中于昆明主城并向外围扩展。（3）42 个县区中城市化滞后型 39 个、生态滞后型 2 个（官渡区、呈贡区）、"
    "同步协调型 1 个（元谋县），三期类型结构保持不变；D 值中位数由 0.373 经 0.337 回升至 0.375，高值集中于昆明主城及安宁、红塔，低值位于元谋、永仁、东川等干热河谷与山区。"
    "（4）2020 年土地覆被以林地（47.3%）、耕地（22.9%）和灌草地（20.9%）为主，建设用地 3.6%、裸地 4.0%、水体 1.3%；随机森林分类的留出测试总体精度为 80.6%（Kappa 0.765），"
    "而以 Sentinel-2 目视判读为参考的独立验证总体精度为 48.1%（Kappa 0.273），差异主要来自 WorldCover 标签体系与目视判读在灌草地、林地、耕地与裸地界线上的语义差异；"
    "RSEI 优级中林地占 92.6%，差级中灌草地与耕地合计占 83.4%。"
    "自然本底与人类活动共同塑造了“核心高、外围低”的耦合格局。研究可为滇中城市群国土空间优化与生态安全屏障建设提供参考。"
)
p = para("", indent=0, before=2, after=2)
r = p.add_run("摘要：")
run_font(r, "宋体", 12, bold=True)
r = p.add_run(ABSTRACT)
run_font(r, "宋体", 12)
p = para("", indent=0, before=0, after=6)
r = p.add_run("关键词：遥感生态指数（RSEI）；夜间灯光；像元二分模型；耦合协调度；随机森林；滇中城市群")
run_font(r, "黑体", 12, bold=True)

# ==================== 1 引言 ====================
H1("1 引言")
para("生态环境质量是区域可持续发展与国土空间管控的基础。遥感技术具有覆盖范围广、重复观测周期短、信息客观等优势，能够在大尺度上快速获取地表植被、湿度、热环境与下垫面信息，已成为生态环境监测与评价的重要手段[1]。在诸多遥感生态指标中，徐涵秋提出的遥感生态指数（Remote Sensing Ecological Index，RSEI）利用主成分分析将绿度、湿度、干度与热度四类指标耦合为一个综合指数，各指标权重由数据本身决定，避免了人为赋权的主观性，已广泛应用于城市与区域生态质量评价[1]。植被覆盖度（Fractional Vegetation Cover，FVC）是衡量地表植被状况的常用参数，像元二分模型以归一化植被指数（NDVI）为主体，形式简洁、参数少，适用于区域尺度的植被覆盖度估算[2]。", sup_cite=True)
para("滇中城市群位于云南省中部，包括昆明市、曲靖市、玉溪市和楚雄彝族自治州，是全省人口最密集、经济最活跃、城镇化推进最快的区域。近年来，随着昆明主城扩张、滇中新区建设以及曲靖、玉溪等次中心城市的发展，区域建设用地持续增加，局部生态环境压力上升；同时滇中地处长江上游生态安全屏障的关键地带，分布着干热河谷、岩溶山地等生态脆弱区，生态保护与城镇化发展的协调关系值得关注。已有研究多从城镇体系、土地利用变化或单一生态要素角度分析滇中，基于多源遥感数据、县域尺度的长时序“生态环境—城镇化”耦合研究仍较缺少。夜间灯光数据能够较为客观地反映人类活动强度与城镇化水平，已被用于构建综合夜间灯光指数并同 RSEI 进行耦合分析[3]。", sup_cite=True)
para("有鉴于此，本文以滇中城市群 42 个县级行政单元为研究单元，基于 Google Earth Engine（GEE）云平台的影像处理能力[4]，利用 2010、2015、2020、2024 年生长季 Landsat 5/8/9 地表反射率影像构建 RSEI，并计算 FVC 进行交叉验证；以 VIIRS 夜间灯光年均值表征城镇化水平，采用耦合协调度模型分析二者耦合协调的时空演变，结合地形、气候与人类活动特征解释其成因，以期为滇中城市群国土空间规划与生态保护提供参考。", sup_cite=True)

# ==================== 2 数据与方法 ====================
doc.add_page_break()
H1("2 数据与方法")
H2("2.1 研究区概况")
para("滇中城市群地处 100.72°—104.82°E、23.31°—27.05°N，包括昆明市、曲靖市、玉溪市和楚雄彝族自治州 4 个州市，共 42 个县级行政单元，总面积约 9.4 万 km²（图 1）。2020 年第七次全国人口普查四州市常住人口约 1 889 万人，约占云南省的 40%；地区生产总值合计约 1.32 万亿元，是云南省经济总量最大、城镇化水平最高的区域。研究区属亚热带高原季风气候，冬春干旱、夏秋多雨，5—10 月降水约占全年的 80% 以上；地势由滇中高原向南北倾斜，山原、盆地（坝子）与河谷相间分布，昆明坝子、曲靖坝区、玉溪坝子与楚雄坝子集中了主要城镇与人口。区内自然本底差异显著：北部会泽、宣威一带山高林密，南部元江、新平以中山林地为主，而金沙江支流龙川江流域的元谋、东川一带为典型干热河谷，石林、陆良等地岩溶发育，生态环境较为脆弱。人类活动主要集中在昆明主城及滇中新区，磷矿、铜矿开采与服务业的快速扩张对局部生态质量产生压力。")
# 图1
FIG(os.path.join(FIGS, "研究区划图.jpg"), "图 1　滇中城市群研究区概况",
    "注：行政区划底图来自公开行政区划数据；研究区为昆明、曲靖、玉溪、楚雄四州市共 42 个县级行政单元。", width=13.0)

doc.add_page_break()
H2("2.2 数据与信息源评价")
para("（1）遥感影像。本文使用美国地质调查局（USGS）Landsat Collection 2 Level-2 地表反射率产品：2010 年为 Landsat 5 TM，2015、2020 年为 Landsat 8 OLI/TIRS，2024 年由 Landsat 8 与 Landsat 9 影像共同覆盖[5]。影像时相为每年 5—10 月（生长季），四期分别使用 80、136、119、254 景影像（表 1）。Landsat 系列多光谱波段空间分辨率为 30 m，热红外波段为 100 m（重采样为 30 m 产品），单星重访周期 16 d。其空间分辨率能够满足县域和坝区尺度的分析要求，但对小城镇、城乡边缘带的混合像元识别仍有限；与 30 m 多光谱相比，100 m 热红外的空间细节较弱，是 LST 指标不确定性的主要来源。光谱分辨率方面，TM 有 6 个反射波段（蓝、绿、红、近红外、短波红外 2 个）加 1 个热红外波段，OLI 有 7 个反射波段加 2 个热红外波段，传感器间的波段响应差异通过分传感器采用不同的缨帽变换系数加以削弱。时间分辨率方面，16 d 重访结合 5—10 月多景中值合成，可有效降低云、雨及物候差异的影响；四期间隔 5—10 年，可反映年代际尺度变化。辐射分辨率方面，C2 L2 产品已经过辐射定标与大气校正，地表反射率动态范围与信噪比满足植被、水体与建成区的区分需要。此外，精度验证采用 Sentinel-2 MSI Level-2A 地表反射率产品（10 m 多光谱，重访周期约 5 d）[6]：其空间分辨率高于 Landsat，可为检验点提供更高分辨率的地物参考；但单景覆盖范围小、云况差异大，且与 Landsat 时相不完全一致，本文仅将其用于分类精度验证的目视判读，不参与分类。", sup_cite=True)
para("（2）辅助数据。夜间灯光采用 NOAA/VIIRS/DNB 月合成产品（MONTHLY_V1，avg_rad），空间分辨率约 460 m，取 2015、2020、2024 年年均值，用于表征人类活动强度与城镇化水平[7]；人口数据采用 WorldPop 100 m 人口栅格（2010、2015、2020 年）[8]，作为城镇化背景的参考；地形数据采用 SRTM 30 m DEM，用于地形与地貌背景分析，并作为监督分类的高程、坡度特征；土地覆被参考数据采用 ESA WorldCover 2020 全球地表覆盖产品（10 m，11 类）[9]，用作监督分类的样本来源；行政边界为 42 个县级行政单元矢量边界。所用数据源及主要用途见表 1。", sup_cite=True)
doc.add_page_break()
TBL("表 1　本文使用的数据源及其基本特征",
    ["数据", "年份", "空间分辨率", "主要用途"],
    [["Landsat 5 TM", "2010", "30 m（热红外 100 m）", "RSEI、FVC 计算"],
     ["Landsat 8 OLI/TIRS", "2015/2020/2024", "30 m（热红外 100 m）", "RSEI、FVC、分类特征"],
     ["Landsat 9 OLI-2/TIRS-2", "2024", "30 m（热红外 100 m）", "补充 2024 年观测"],
     ["Sentinel-2 MSI", "2020", "10 m", "分类精度验证"],
     ["VIIRS 夜间灯光", "2015/2020/2024", "约 460 m", "城镇化指数"],
     ["WorldPop 人口", "2010/2015/2020", "100 m", "人口背景参考"],
     ["ESA WorldCover 2020", "2020", "10 m", "训练样本来源"],
     ["SRTM DEM", "2000", "30 m", "地形背景；高程、坡度特征"],
     ["县级行政边界", "—", "矢量", "42 个县级单元统计"]],
    widths=[4.0, 2.9, 3.5, 4.2],
    note="注：Landsat 数据均为 Collection 2 Level-2 地表反射率与地表温度产品，时相为每年 5—10 月；Sentinel-2 为 2020 年 5—10 月中值合成；VIIRS 为月合成夜间灯光年均值。")

H2("2.3 研究方法")
para("本文的技术路线如图 2 所示：首先对 Landsat 影像进行云掩膜、生长季中值合成与镶嵌裁切；其次提取 NDVI、WET、NDBSI、LST 四个生态指标并构建 RSEI，同时用像元二分模型估算 FVC；然后以 VIIRS 夜间灯光年均值构建城镇化指数，采用耦合协调度模型计算各县区城镇化与生态环境的协调水平；最后以 2020 年影像开展随机森林监督分类，并以 Sentinel-2 影像目视判读进行精度验证，结合自然与人文要素分析时空格局并给出规划启示。")
FIG(os.path.join(FIGS, "图2_技术路线图.png"), "图 2　本文技术路线", width=14.0)

H3("（1）影像预处理")
para("对每期影像按 QA_PIXEL 质量波段进行云掩膜：剔除云（bit 3）、云影（bit 4）与膨胀云（bit 1）像元；对掩膜后的影像集合在 5—10 月窗口内逐像元取中值，得到生长季中值合成影像。随后按 Collection 2 Level-2 的缩放系数将像元值转换为地表反射率与地表温度：地表反射率 SR = DN × 2.75×10⁻⁵ − 0.2；地表温度 LST = DN × 0.00341802 + 149 − 273.15（单位：℃），并将 LST 限制在 −10—55 ℃ 以剔除异常值。针对 C2 L2 产品中数字值约 7 272 处存在的过零噪声，将反射率不大于 0 或近红外反射率大于 1.6 的像元判为无效并掩膜。由于 GEE 单次下载上限为 32 MB，将研究区按 2×2 分块以 300 m 分辨率导出，再在 ArcGIS Pro 中镶嵌并按滇中城市群边界裁切，保证四期数据网格一致。图 3 以 2020 年为例给出了从原始单景影像到 RSEI 的完整处理过程。")
FIG(os.path.join(FIGS, "图_RSEI处理流程.png"), "图 3　基于 Landsat 8 的 RSEI 计算流程（以 2020 年为例）",
    "注：(a)(b) 为 2020-07-28 单景影像真彩色与云掩膜结果；(c)—(j) 为生长季中值合成后的处理结果。", width=14.5)

doc.add_page_break()
H3("（2）遥感生态指数（RSEI）")
para("RSEI 通过主成分分析将四个反映生态状况的指标综合为一个无量纲指数[1]。四个指标分别为：①绿度，采用归一化植被指数 NDVI = (NIR − Red)/(NIR + Red)；②湿度，采用缨帽变换的湿度分量 WET，其中 TM 影像采用 Crist 等提出的系数[10]，OLI 影像采用 Baig 等提出的系数[11]：WET(TM) = 0.1509B1 + 0.1973B2 + 0.3279B3 + 0.3406B4 − 0.7117B5 − 0.4573B7；WET(OLI) = 0.1511B2 + 0.1973B3 + 0.3283B4 + 0.3407B5 − 0.7117B6；③干度，采用建筑与裸土指数 NDBSI = (SI + IBI)/2，其中 SI = [(SWIR1 + Red) − (NIR + Blue)]/[(SWIR1 + Red) + (NIR + Blue)]，IBI = [1.5SWIR1 − (NIR + Green)/2]/[1.5SWIR1 + (NIR + Green)/2]；④热度，采用地表温度 LST。", sup_cite=True)
para("各指标量纲不同，先逐指标进行极差归一化：N_i = (I_i − I_min)/(I_max − I_min)。对归一化后的四指标计算相关系数矩阵并进行中心化协方差矩阵的特征分解，取特征值最大的第一主成分 PC1 作为综合指数；根据 NDVI 载荷符号对 PC1 进行符号校正（保证 NDVI 载荷为正），再对 PC1 作极差归一化得到 RSEI（0—1）。四期 PC1 方差贡献率分别为 66.5%、69.4%、77.2% 与 73.9%（表 2），PC1 载荷符号四期一致——NDVI 与 WET 为正、NDBSI 与 LST 为负，说明绿度与湿度对生态质量起正向作用，干度与热度起负向作用，各期 RSEI 具有较好的可比性。")
para("参照已有研究[1]，按 0.2 等间隔将 RSEI 分为 5 级：差（<0.2）、较差（0.2—0.4）、中等（0.4—0.6）、良（0.6—0.8）、优（>0.8），用于统计各等级面积占比与转移矩阵。", sup_cite=True)
TBL("表 2　2010—2024 年 RSEI 主成分分析结果",
    ["年份", "影像景数", "PC1 贡献率/%", "NDVI 载荷", "WET 载荷", "NDBSI 载荷", "LST 载荷"],
    [["2010", "80", "66.5", "0.623", "0.170", "−0.534", "−0.546"],
     ["2015", "136", "69.4", "0.454", "0.378", "−0.586", "−0.554"],
     ["2020", "119", "77.2", "0.432", "0.275", "−0.560", "−0.651"],
     ["2024", "254", "73.9", "0.489", "0.217", "−0.643", "−0.548"]],
    widths=[1.6, 1.9, 2.6, 2.2, 2.1, 2.2, 2.0],
    note="注：载荷为 PC1 特征向量经 NDVI 载荷符号校正后的权重；影像为每年 5—10 月参与中值合成的 Landsat 景数。")

H3("（3）植被覆盖度（FVC）像元二分模型")
para("像元二分模型假设一个像元的地表由植被与裸土两部分组成，其植被覆盖度为 FVC = (NDVI − NDVI_soil)/(NDVI_veg − NDVI_soil)[2]。式中 NDVI_soil 为完全裸土像元的 NDVI，NDVI_veg 为完全植被覆盖像元的 NDVI，通常分别取区域内 NDVI 的 5% 与 95% 分位数近似[2]。本文逐期计算 NDVI 的 5%/95% 分位数作为端元（2010 年为 0.270/0.754，2024 年抬升至 0.426/0.848），得到 2010、2015、2020、2024 年四期 FVC（0—1），并与同期 RSEI 作像元相关分析以检验 RSEI 的可靠性。", sup_cite=True)

H3("（4）夜间灯光与城镇化指数")
para("利用 GEE 将 VIIRS 月合成夜间灯光（avg_rad）按年平均得到 2015、2020、2024 年年均灯光影像，按滇中城市群边界裁切。以 42 个县级单元统计夜光平均值并作年内极差归一化（下限取 0.01），得到城镇化指数 u；以县级 RSEI 均值作同样归一化，得到生态指数 e。需要说明的是，县级夜光均值同时受城区亮度与辖区面积影响，其反映的是县级单元整体的城镇化相对水平。")

H3("（5）耦合协调度模型")
para("借鉴环境—经济耦合协调度模型[12]，构建城镇化与生态环境的耦合协调度：", sup_cite=True)
para("C = 2√(ue) / (u + e)　　T = (u + e) / 2　　D = √(C × T)", align=WD_ALIGN_PARAGRAPH.CENTER, indent=0, before=2, after=2)
para("式中 C 为耦合度，T 为综合发展指数，D 为耦合协调度，取值 0—1。结合常用等级标准[12]，按固定断点 0.2、0.3、0.4、0.5、0.6 将 D 分为 6 级：严重失调及以下（<0.2）、中度失调（0.2—0.3）、轻度失调（0.3—0.4）、濒临失调（0.4—0.5）、勉强协调（0.5—0.6）、初级协调及以上（≥0.6）。同时按 u 与 e 的差值判别协调类型：|u−e|≤0.05 为同步协调型，u>e 为生态滞后型，u<e 为城市化滞后型。", sup_cite=True)

H3("（6）分区统计与分析")
para("以 42 个县级行政区为分区单元，采用分区统计（Zonal Statistics）计算各县 RSEI、FVC 与夜光均值；用 Python 与 NumPy 进行像元级 RSEI 等级面积统计与 2010—2024 年转移矩阵计算；用 Pearson 相关分析检验 RSEI 与 FVC 的一致性。ArcGIS Pro 与 Python（Matplotlib）用于专题制图。")

H3("（7）监督分类与精度验证")
_pure = "、".join(f"{c} {SS[c]['pure_30m']}" for c in CLS)
para("为检验基于 Landsat 影像提取地表覆被信息的能力，并为 RSEI 的地学解释提供土地覆被背景，以 2020 年为例开展监督分类与精度验证，完整流程见图 4。①分类系统：参照 WorldCover 2020 的 11 类体系[9]，结合滇中实际归并为林地、灌草地（灌丛与草地）、耕地、水体、建设用地、裸地（含稀疏植被）6 类。②训练样本：以 WorldCover 2020 产品为标签源，在研究区内按类分层随机抽取候选点（每类 1200 个，60 m 格点，随机种子固定），以候选点为中心的 30 m×30 m 窗口内类别单一为条件剔除类别边界上的混合像元，再逐点提取 2020 年生长季中值合成影像的特征值并剔除无效像元；过滤后各类纯样本点为 " + _pure + " 个，每类保留 400 个（不足则全部保留），按类以 70%／30% 划分训练集（n=" + str(RP["n_train"]) + "）与测试集（n=" + str(RP["n_test"]) + "）。③分类特征：6 个地表反射率波段（蓝、绿、红、近红外、短波红外 1、2）、5 个指数（NDVI、NDWI[13]、NDBI[14]、NDBSI、LST）与高程、坡度（SRTM 30 m DEM）共 13 个特征，其中光谱与指数特征取自与 RSEI 相同的合成影像，地形因子用于区分坝区耕地与山坡林地、灌草地。④分类器：随机森林[15]是通过自助抽样与随机特征子空间构建多棵决策树并投票的集成分类器，对特征的量纲与噪声不敏感，本文取 100 棵树并固定随机种子，在 GEE 上逐像元分类。⑤精度验证：若检验样本同样取自 WorldCover 标签，会因样本同源且空间相关而高估精度；为此按分类结果的预测类别分层随机布设 192 个独立检验点（林地 42、灌草地 30、耕地 42、水体 25、建设用地 28、裸地 25，层内最小间距 2 km），以 Sentinel-2 2020 年生长季中值合成真彩色影像[6]（检验点周围 1 km×1 km）进行盲判读（判读时不知道预测类别），以判读类别为参考类别、分类结果为预测类别构建混淆矩阵。由于各层抽样数与面积不成比例，总体精度（OA）、Kappa 系数、生产者精度（PA）与用户精度（UA）均按分层随机抽样的面积加权估计量计算[16]。", sup_cite=True)
FIG(os.path.join(FIGS, "图_监督分类与精度验证流程.png"), "图 4　2020 年土地覆被监督分类与精度验证流程",
    "注：(a) WorldCover 2020 与训练样本点；(b) Landsat 8 真彩色；(c) 特征影像（NDVI）；(d) 分类结果（局部）；(e) 分类结果（全区）；(f) Sentinel-2 真彩色（局部）；(g) 分类结果（同范围）；(h) 检验点 Sentinel-2 图块；(i) 混淆矩阵（面积加权，%）。",
    width=14.5)

# ==================== 3 结果与讨论 ====================
H1("3 结果与讨论")
H2("3.1 RSEI 时空格局与地学解释")
para("四期 RSEI 均值分别为 0.554、0.540、0.564 与 0.579，整体较为稳定。全区以中等和良两个等级为主，二者合计占 84.6%—93.1%；优级仅占 0.2%—3.0%，差级不足 0.3%（表 3）。从时间变化看，良及以上等级面积占比由 2010 年的 36.1% 波动上升至 2024 年的 46.3%，较差及以下等级由 9.0% 降至 6.5%；其中 2015 年较差等级占比最高（12.9%），2020 年优级占比最高（3.0%）。由于各期 RSEI 均在本期研究区内作归一化，其数值与等级占比属于相对水平，期际比较应结合转移矩阵与空间格局理解。")
para("2010—2024 年 RSEI 等级转移矩阵（表 4）显示，等级变化以相邻等级之间的渐进转换为主：2010 年为中等的像元中有 61.5% 保持中等、31.8% 升至良；良等级有 75.0% 保持稳定，23.2% 降至中等；较差等级有 61.9% 升至中等、9.1% 升至良。全区未出现大范围跨级退化，总体呈“稳中向好”态势。")
TBL("表 3　2010—2024 年滇中城市群 RSEI 各等级面积占比（%）",
    ["等级（RSEI）", "2010 年", "2015 年", "2020 年", "2024 年"],
    [["差（<0.2）", "0.1", "0.3", "0.2", "0.1"],
     ["较差（0.2—0.4）", "8.9", "12.9", "12.1", "6.4"],
     ["中等（0.4—0.6）", "55.0", "53.3", "46.0", "47.3"],
     ["良（0.6—0.8）", "35.9", "33.0", "38.6", "45.8"],
     ["优（>0.8）", "0.2", "0.4", "3.0", "0.5"]],
    widths=[4.4, 2.5, 2.5, 2.5, 2.5],
    note="注：像元级统计，各期有效像元为 112.2 万—114.7 万个；等级按 0.2 等间隔划分。")
TBL("表 4　2010—2024 年滇中城市群 RSEI 等级转移矩阵（%）",
    ["2010 年 \\ 2024 年", "差", "较差", "中等", "良", "优"],
    [["差", "0.2", "21.7", "70.7", "7.3", "0.0"],
     ["较差", "0.4", "28.6", "61.9", "9.1", "0.0"],
     ["中等", "0.0", "6.6", "61.5", "31.8", "0.1"],
     ["良", "0.0", "0.9", "23.2", "75.0", "0.9"],
     ["优", "0.0", "0.7", "3.7", "81.2", "14.5"]],
    widths=[3.2, 1.9, 1.9, 1.9, 1.9, 1.9],
    note="注：表中数值为 2010 年各等级像元在 2024 年各等级中的行百分比（%）；共同有效像元 1 103 283 个。")
para("图 5 给出了四期 RSEI 县均值的分级结果。总体呈“南高北低、山区高坝区低”的格局：高值区集中在曲靖南部的富源、罗平、师宗，会泽、宣威一带的乌蒙山山区，以及大姚、元江、新平、峨山等林地覆盖较高的山区县；低值区长期位于元谋、石林、陆良、东川、官渡、呈贡等河谷、岩溶与城镇集中区。县均值最低值稳定出现在元谋县（四期分别为 0.457、0.394、0.413、0.426），最高值在 2015 年以来稳定出现在富源县（2015、2020 年分别为 0.593、0.673）及宣威市（2024 年 0.630）。2010—2024 年有 34 个县区 RSEI 均值上升、8 个下降；升幅最大的是元江（+0.086）、易门（+0.071）和峨山（+0.071），降幅最大的是东川（−0.052）、牟定（−0.049）和元谋（−0.031）。")
doc.add_page_break()
FIG(os.path.join(FIGS, "resi四期联合图.jpg"), "图 5　2010—2024 年滇中城市群 RSEI 县均值分级",
    "注：各县均值为该县 RSEI 平均值，按自然断点法分为低、较低、中等、较高、高 5 级。", width=14.4)
para("自然本底是 RSEI 空间分异的根本控制因素。元谋、东川地处金沙江支流干热河谷，受焚风效应影响，热量高、降水少、蒸发强，植被以稀树灌草为主，NDVI 与 WET 偏低、LST 偏高，RSEI 长期处于最低水平；石林、陆良等地碳酸盐岩广布，土层薄、保水性差，岩溶石漠化使植被恢复困难，RSEI 亦偏低。相反，富源、罗平、师宗及会泽、宣威地处滇东高原降水较丰富区域，山地林地与草山发育，绿度与湿度高、干度低，RSEI 显著较高。大姚、元江、新平等县的中山地带森林覆盖度较高，同样表现为高值。")
para("人类活动叠加于自然本底之上。昆明主城的官渡、呈贡、五华、西山等区建设用地集中，地表温度高、湿度和绿度低，2024 年官渡、呈贡 RSEI 仅为 0.487、0.491，为全区仅高于元谋的两个最低单元；东川区历史上铜矿开采与水土流失影响较大，2010—2024 年 RSEI 降幅居首。另一方面，元江、易门、峨山等县 RSEI 的上升可能与退耕还林还草、天然林保护等生态工程以及植被自然恢复有关，元谋的下降则与河谷热区开发、坝区农业扩张相关（尚需更高分辨率数据验证）。总体而言，滇中 RSEI 的“河谷—岩溶低、山地林区高、主城建成区低”格局，是地形气候本底与城镇化、资源开发共同作用的结果。")

H2("3.2 植被覆盖度变化及其与 RSEI 的交叉验证")
para("四期 FVC 均值分别为 0.602、0.586、0.570 与 0.636，2010—2024 年上升 0.034，2015—2020 年略有下降（图 6）。空间上，FVC 高值区与 RSEI 高值区基本重合，集中在滇东北、滇中南部与西部的中山山区；低值区分布在元谋—东川干热河谷、昆明主城及石林等岩溶区。四期 FVC 与 RSEI 的像元相关系数分别为 0.878、0.860、0.847 与 0.889，均达到 0.84 以上，说明基于四指标主成分的 RSEI 与独立的像元二分模型结果高度一致，能够较好地反映地表植被覆盖与生态质量状况。二者相关系数不为 1，是因为 RSEI 还整合了湿度、干度与热度信息，特别是在建成区与河谷地区，植被覆盖度并非生态质量的唯一决定因素。")
FIG(os.path.join(FIGS, "图5_FVC四期.png"), "图 6　2010—2024 年滇中城市群植被覆盖度（FVC）空间分布",
    "注：FVC 由像元二分模型计算，端元取各期 NDVI 的 5% 与 95% 分位。", width=14.4)

H2("3.3 土地覆被分类与精度评价")
_ar = AREA["classes"]
para(f"2020 年土地覆被分类结果见图 7 与表 5。全区以林地、耕地和灌草地为主：林地 {_ar['林地']['km2']:,.1f} km²，占 {_ar['林地']['pct']:.1f}%，集中分布于曲靖南部（富源、罗平、师宗）、会泽—宣威山地以及大姚、元江、新平等中山林区；耕地 {_ar['耕地']['km2']:,.1f} km²，占 {_ar['耕地']['pct']:.1f}%，连片分布于昆明坝、曲靖坝、玉溪坝、楚雄坝等坝子与河谷缓坡；灌草地 {_ar['灌草地']['km2']:,.1f} km²，占 {_ar['灌草地']['pct']:.1f}%，多见于林地与耕地之间的过渡坡地；水体 {_ar['水体']['km2']:,.1f} km²（{_ar['水体']['pct']:.1f}%），以滇池、抚仙湖、阳宗海等湖泊及水库为主；建设用地 {_ar['建设用地']['km2']:,.1f} km²（{_ar['建设用地']['pct']:.1f}%），集中于昆明主城并沿安宁—曲靖、玉溪等交通走廊向外扩展；裸地 {_ar['裸地']['km2']:,.1f} km²（{_ar['裸地']['pct']:.1f}%），主要位于元谋、东川等干热河谷及石林等岩溶区。图 7(b)(c) 的局部对比显示，昆明主城—滇池一带的分类结果与 Landsat 真彩色影像吻合较好：滇池水面完整成片，主城建成区连片分布，坝区耕地与周边山地林草的界线清楚。")
FIG(os.path.join(FIGS, "图_土地利用分类图.png"), "图 7　2020 年滇中城市群土地覆被分类结果",
    "注：(a) 全区分类结果，图例百分比为各类面积占比；(b) Landsat 8 生长季中值合成真彩色影像；(c) 同范围分类结果。分类采用随机森林（13 个特征、100 棵树）。",
    width=14.6)
TBL("表 5　2020 年滇中城市群土地覆被分类面积统计",
    ["地类", "像元数", "面积/km²", "占比/%"],
    [[k, f"{_ar[k]['pixels']:,}", f"{_ar[k]['km2']:,.1f}", f"{_ar[k]['pct']:.2f}"] for k in CLS] +
    [["合计", f"{sum(_ar[k]['pixels'] for k in CLS):,}", f"{sum(_ar[k]['km2'] for k in CLS):,.1f}", "100.00"]],
    widths=[3.2, 3.6, 3.4, 2.6],
    note="注：像元大小 30 m；面积按纬度余弦改正（像元面积 900cosφ m²）；研究区内受反射率掩膜影响的内部空洞（占 2.62%）已用最近有效像元类别填补。")
_hw = RP["holdout_worldcover"]
para(f"精度评价分两部分。其一是留出测试：将 WorldCover 标签样本的 30%（n={RP['n_test']}）留出，总体精度 {100 * _hw['OA']:.1f}%，Kappa {_hw['kappa']:.3f}；林地、水体的分类效果最好，灌草地与耕地、裸地与耕地之间存在一定混淆。由于留出样本与训练样本同源（同一产品、同一像元纯化标准，且空间上距离较近），这一结果主要反映分类器对 WorldCover 标签的拟合能力，会高估实际精度。为此，按分类结果的预测类别分层随机布设 192 个独立检验点，以 Sentinel-2 10 m 真彩色影像目视判读为参考构建混淆矩阵（表 6）。")
_cm = ACC["cm_counts"]
_pa = ACC["PA_raw_pct"]
_ua = ACC["UA_raw_pct"]
_rows7 = [[c] + [str(x) for x in _cm[i]] + [str(sum(_cm[i])), f"{_pa[c]:.1f}"] for i, c in enumerate(CLS)]
_tot = [sum(_cm[i][j] for i in range(6)) for j in range(6)]
_rows7.append(["合计"] + [str(x) for x in _tot] + [str(sum(_tot)), "—"])
_rows7.append(["用户精度/%"] + [f"{_ua[c]:.1f}" for c in CLS] + ["—", "—"])
TBL("表 6　2020 年土地覆被分类混淆矩阵（Sentinel-2 目视判读，n=192）",
    ["参考类别＼预测类别", "林地", "灌草地", "耕地", "水体", "建设用地", "裸地", "合计", "生产者精度/%"],
    _rows7,
    widths=[2.5, 1.15, 1.2, 1.15, 1.15, 1.3, 1.15, 1.2, 1.7],
    note="注：表中为检验点样本数（行 = 目视判读参考类别，列 = 分类预测类别）；生产者精度 = 对角线 / 行合计，用户精度 = 对角线 / 列合计；样本等权总体精度 46.9%、Kappa 0.357，按分层随机抽样面积加权估计总体精度 48.1%（95% 置信区间 ±8.6%）、Kappa 0.273。检验点按预测类别分层随机布设：林地 42、灌草地 30、耕地 42、水体 25、建设用地 28、裸地 25。")
para("目视判读与分类结果的一致率为 46.9%（等权），按分层抽样面积加权后的总体精度为 48.1%（95% 置信区间 ±8.6%），Kappa 0.273。分地类看，水体、林地和建设用地的精度相对较高（生产者精度分别为 88.2%、54.2% 和 63.0%，用户精度分别为 60.0%、61.9% 和 60.7%），灌草地（28.9%、43.3%）、耕地（34.5%、23.8%）和裸地（34.6%、36.0%）较低。主要错分有：目视判读为灌草地的点中有 13 个被分为林地、12 个被分为耕地；目视为裸地的点中有 10 个被分为耕地；目视为耕地的点中被分为灌草地、裸地、建设用地的分别有 6、5、4 个；目视为建设用地的点中有 6 个被分为裸地。进一步比较发现，WorldCover 标签与目视判读的一致率（49.0%）与分类器同目视判读的一致率（46.9%）相当，而分类器与 WorldCover 标签的一致率为 56.8%，说明分类器基本再现了 WorldCover 的类别体系，独立验证所反映的差异在很大程度上来自参考产品与目视判读在灌草地—林地—耕地—裸地界线上的语义差异——WorldCover 的 Tree cover 中约三分之一在目视判读中被视为灌草地，其 Cropland 中分别约有四分之一被视为灌草地、四分之一被视为裸地；其次是 30 m 混合像元（城乡边缘、田块边界）与 10 m 影像目视判读本身的主观性。因此，本文分类结果宜作为 RSEI 地学解释的辅助背景，其类别面积不宜作为独立的土地覆被统计依据。")
_gname = {"差": "差（<0.2）", "较差": "较差（0.2—0.4）", "中等": "中等（0.4—0.6）", "良": "良（0.6—0.8）", "优": "优（>0.8）"}
_rows8 = [[_gname[r["RSEI等级"]]] + [f"{float(r[c + '_pct']):.1f}" for c in CLS] for r in CROSS]
doc.add_page_break()
TBL("表 7　2020 年各 RSEI 等级的土地覆被构成（%）",
    ["RSEI 等级"] + CLS, _rows8,
    widths=[3.2, 1.8, 1.8, 1.8, 1.5, 1.8, 1.5],
    note="注：表中为各 RSEI 等级内各类土地覆被的面积占比（行合计 100%）；按 30 m 分类像元与 300 m RSEI 像元（10×10 聚合）逐像元统计。")
para("各 RSEI 等级的土地覆被构成差异明显（表 7）。RSEI 优级中林地占 92.6%，灌草地和耕地合计仅 6.0%；良级中林地占 75.7%；中等以林地（31.1%）、耕地（31.7%）和灌草地（26.4%）为主，结构较为混合；较差级中灌草地（37.7%）、耕地（32.7%）、建设用地（11.1%）和裸地（11.5%）合计约 93%；差级中灌草地占 54.4%、耕地占 29.0%、裸地占 12.0%。这一对应关系表明 RSEI 的等级高低与地表覆被类型及其植被覆盖状况密切相关，也从土地覆被的角度支持了 RSEI 的生态含义：RSEI 高值对应林地为主的山地，中低值对应以灌草地、耕地或裸地为主、受人类活动影响较强的河谷、岩溶与城镇区域。")

H2("3.4 夜间灯光时空变化")
para("2015、2020、2024 年三期夜光年均值分别为 0.57、0.86 与 0.95 nW·cm⁻²·sr⁻¹，县级夜光均值的中位数由 0.386 升至 0.561 和 0.648，夜间灯光强度总体持续增强（图 8）。空间上呈明显的“核心—外围”结构：昆明主城（官渡、呈贡、五华、西山、盘龙）连片高值，2024 年县级均值分别达 12.56、10.13、6.33、4.44 与 3.61；曲靖麒麟区、玉溪红塔区、楚雄城区等次中心城市形成次级亮斑，县域乡镇仅有分散细小的亮点。从变化看，2015—2024 年昆明主城亮区向外围蔓延，呈贡、晋宁、安宁方向扩展明显，曲靖、玉溪等城区亮斑扩大，乡镇夜间灯光亮点增多，反映出滇中城市群城镇化进程的加快。需要指出，昆明主城核心像元夜光值超过 150，VIIRS 在强光区存在饱和现象，主城内部的强度差异可能被压缩。")
doc.add_page_break()
FIG(os.path.join(FIGS, "夜光_三期联图_完整版.jpg"), "图 8　2015—2024 年滇中城市群夜间灯光时空分布",
    "注：数据为 VIIRS 月合成夜间灯光（avg_rad）年均值，单位 nW·cm⁻²·sr⁻¹；各期图例为拉伸显示的最小值与最大值。", width=14.4)

H2("3.5 耦合协调度时空演变与类型分异")
para("三期耦合协调度 D 均值分别为 0.424、0.393 与 0.420，中位数为 0.373、0.337 与 0.375，波动较小（表 8）。2015—2024 年，D 值上升与下降的县各 21 个，变化幅度在 −0.093（澄江市）至 +0.067（南华县）之间，整体保持稳定。2024 年 42 个县中，轻度失调 22 个、濒临失调 6 个、中度失调 4 个、中级协调 4 个、初级协调 3 个、勉强协调 2 个、严重失调 1 个；与 2015 年相比，中度失调县由 5 个减至 4 个，轻度失调县由 19 个增至 22 个，等级结构略有改善但总体仍以失调为主。")
TBL("表 8　2015—2024 年滇中城市群耦合协调度 D 统计与协调类型构成",
    ["年份", "D 均值", "D 中位数", "D 范围", "城市化滞后型", "生态滞后型", "同步协调型"],
    [["2015", "0.424", "0.373", "0.100—0.811", "39", "2", "1"],
     ["2020", "0.393", "0.337", "0.108—0.753", "39", "2", "1"],
     ["2024", "0.420", "0.375", "0.121—0.758", "39", "2", "1"]],
    widths=[1.4, 1.8, 2.0, 2.9, 2.3, 2.0, 2.2],
    note="注：类型按 u−e 判别，|u−e|≤0.05 为同步协调型，u>e 为生态滞后型，否则为城市化滞后型；u 为城镇化指数，e 为生态指数。")
para("D 值呈“单中心—外围递减”格局（图 9）。高值区集中于昆明主城五区（2024 年五华 0.758、官渡 0.741、西山 0.724、呈贡 0.712、盘龙 0.681）以及安宁（0.625）、红塔（0.617）、麒麟（0.595）等次中心城市；低值区位于元谋（0.121）、永仁（0.273）、东川（0.286）、双柏（0.292）、武定（0.297）等滇中边缘的干热河谷与山区县。")
FIG(os.path.join(FIGS, "耦合协调度三期联图完整版.jpg"), "图 9　2015—2024 年滇中城市群耦合协调度（D）空间分布",
    "注：D 值按 0.2、0.3、0.4、0.5、0.6 固定断点分为 6 级，三期采用同一分级标准。", width=14.4)
para("三期 42 个县的协调类型完全一致：城市化滞后型 39 个，生态滞后型 2 个（官渡区、呈贡区），同步协调型 1 个（元谋县），2015—2024 年无一县发生类型转换（图 10）。城市化滞后型占绝大多数，表明在县域尺度上生态指数 e 普遍高于城镇化指数 u，即生态环境相对本底较好而夜间灯光反映的城镇化水平偏低；这类县多为农业县，县城规模小、二三产业弱。官渡区与呈贡区属于生态滞后型，其夜光均值居全区前两位（2024 年 u 分别为 1.000、0.801），而 RSEI 相对偏低（e 为 0.301、0.320），二者 D 值却最高，说明“生态滞后”并不等于协调度低，而是两系统都处于较高水平下的相对失衡。元谋县的同步协调型则是 u、e 同时处于下限（0.021 与 0.010）造成的低水平同步，其 D 值全区最低（0.121，严重失调），不能将其理解为协调良好。")
FIG(os.path.join(FIGS, "耦合协调度三联类型图.jpg"), "图 10　2015—2024 年滇中城市群耦合协调类型空间分布",
    "注：协调类型按 u 与 e 的差值判别；u 为城镇化指数，e 为生态指数。", width=14.4)
para("图 11 进一步以箱线图展示了三期 D 值的分布特征。三期 D 值均以 0.3—0.4 区间最为集中，箱体（四分位间距）整体位于 0.30—0.50 之间，官渡区、五华区、呈贡区等主城单元为高值离群点，元谋县为持续的低值离群点；2020 年箱体与中位数略低于 2015 年和 2024 年，但期际差异较小，表明县域尺度的耦合协调水平总体稳定。")
FIG(os.path.join(FIGS, "图9_D值箱线图.png"), "图 11　2015—2024 年滇中城市群耦合协调度 D 值分布",
    "注：箱线显示中位数与四分位间距，散点为 42 个县级单元，红色线为中位数。", width=11.5)

H2("3.6 对生态安全与国土空间规划的启示")
para("滇中城市群是云南省城镇化的主战场，也是长江上游生态安全屏障的重要组成部分[17]。本文结果表明，生态质量与城镇化的协调格局具有明显的空间分异，应实施差异化管控。昆明主城尤其是官渡、呈贡等生态滞后区，应控制建设用地无序蔓延，增加城市绿地与生态廊道，推进滇池流域生态修复，提高单位建设用地的生态效率；元谋、东川、永仁等干热河谷与山区县生态本底脆弱、协调度低，不宜进行高强度城镇开发，应以水土保持、退耕还林还草和干热河谷植被恢复为主；曲靖南部、会泽、宣威等 RSEI 高值区应作为区域生态屏障加以保护，限制高耗能、高污染产业布局；安宁、红塔、麒麟等次中心城市在推进工业化和城镇化的同时，应加强产业绿色化改造与生态基础设施配套。总体上，应将耦合协调度与 RSEI 等级纳入国土空间规划“三区三线”划定与生态安全格局评估，推动滇中城市群从“核心集聚”走向“生态—城镇协同”。", sup_cite=True)

doc.add_page_break()
H2("3.7 不足与展望")
para("（1）数据源方面。Landsat 多光谱 30 m、热红外 100 m 的空间分辨率在城乡边缘带仍存在混合像元；TM 与 OLI 传感器光谱响应差异、2024 年 L8 与 L9 并轨以及各期影像云量、物候的差异（时相差异）会带来一定不确定性；VIIRS 夜光 460 m 分辨率较低，且在昆明主城存在饱和效应。从四类分辨率对本题任务的适用性看，30 m 多光谱可满足县域和坝区尺度的分析，光谱波段能够支撑四指标构建，16 d 重访结合生长季中值合成在时间上可行，C2 L2 产品辐射质量可区分主要地类；主要短板在于热红外 100 m 的空间细节与夜光 460 m 的尺度。")
para("（2）尺度方面。本文以县级单元作分区统计，会掩盖县域内部坝区—山区的差异；30 m 原始指标重采样至 300 m 也会带来尺度效应。")
para("（3）算法与验证方面。RSEI 基于线性主成分分析，四期权重由数据决定且各期分别归一化，跨期比较更多反映相对格局；监督分类的训练样本取自 WorldCover 2020 产品而非实地调查，该产品在滇中部分区域的类别边界以及“裸地—耕地”的划分存在噪声，分类结果会继承这一误差；精度验证基于 Sentinel-2 真彩色影像的目视判读，判读由一人完成、未做重复判读，灌草地与裸地、林地之间的界线带有一定主观性；分类与验证仅覆盖 2020 年一期，尚未开展多期分类与变化检测，也缺少实地样点验证。")
para("（4）误差来源还包括：同物异谱（如干热河谷稀疏植被与裸土易混淆）、异物同谱（裸岩与建设用地、水田与湿地光谱相似）、混合像元（城乡边缘带、河谷边缘）以及时相差异（不同年份影像获取时间与物候不一致）。")
para("（5）改进方向：以 Sentinel-2 10 m 影像与高分影像直接开展多期分类与变化检测，结合地面样点和更高精度的参考数据完善训练样本，引入纹理、物候等多时相特征以提高耕地、灌草地与裸地之间的区分能力；结合气象、社会经济数据；采用乡镇或流域等更精细单元，并探索非线性耦合模型。")

# ==================== 4 结论 ====================
H1("4 结论")
para("（1）基于 GEE 与 Landsat 5/8/9 生长季影像构建的滇中城市群四期 RSEI 均值为 0.540—0.579，以中等和良等级为主；2010—2024 年良及以上等级面积占比由 36.1% 升至 46.3%，34 个县区 RSEI 均值上升，整体呈稳中向好、局部退化的态势。")
para("（2）RSEI 空间格局表现为“河谷岩溶低、山地林区高、主城建成区低”；FVC 四期均值 0.570—0.636，与 RSEI 的相关系数为 0.847—0.889，验证了 RSEI 的可靠性。")
para("（3）夜间灯光 2015—2024 年持续增强，昆明主城连片高值区明显向外扩展，曲靖、玉溪、楚雄等次中心城区亮度提升。")
para("（4）耦合协调度 D 中位数由 0.373 经 0.337 回升至 0.375，类型结构三期保持不变：城市化滞后型 39 个、生态滞后型 2 个、同步协调型 1 个；高值集中于昆明主城及安宁、红塔，低值位于元谋、永仁、东川等干热河谷与山区。应因地制宜实施差异化国土空间管控与生态修复。")
para("（5）2020 年土地覆被以林地（47.3%）、耕地（22.9%）和灌草地（20.9%）为主，建设用地 3.6%、裸地 4.0%、水体 1.3%。随机森林分类的留出测试总体精度 80.6%（Kappa 0.765）；以 Sentinel-2 目视判读为独立参考时总体精度为 48.1%（Kappa 0.273），误差集中于灌草地—林地—耕地—裸地界线的语义差异。RSEI 等级与覆被类型对应明显：优级中林地占 92.6%，差级中灌草地和耕地合计占 83.4%，从土地覆被角度印证了 RSEI 的生态含义。")

# ==================== 参考文献 ====================
doc.add_page_break()
_h = H1("参考文献")
REFS = [
    "[1]徐涵秋.城市遥感生态指数的创建及其应用[J].生态学报,2013,33(24):7853-7862.",
    "[2]李苗苗,吴炳方,颜长珍,等.密云水库上游植被覆盖度的遥感估算[J].资源科学,2004,26(4):153-159.",
    "[3]姚国慧,李海东,吴京,等.基于遥感生态指数和综合夜间灯光指数的生态文明示范区生态环境与城市化耦合协调度研究：以长江三角洲为例[J].生态与农村环境学报,2023,39(11):1386-1398.",
    "[4]Gorelick N, Hancher M, Dixon M, et al. Google Earth Engine: Planetary-scale geospatial analysis for everyone[J]. Remote Sensing of Environment, 2017, 202: 18-27.",
    "[5]Roy D P, Wulder M A, Loveland T R, et al. Landsat-8: Science and product vision for terrestrial global change research[J]. Remote Sensing of Environment, 2014, 145: 154-172.",
    "[6]Drusch M, Del Bello U, Carlier S, et al. Sentinel-2: ESA's optical high-resolution mission for GMES operational services[J]. Remote Sensing of Environment, 2012, 120: 25-36.",
    "[7]Elvidge C D, Zhizhin M, Ghosh T, et al. Annual time series of global VIIRS nighttime lights derived from monthly averages: 2012 to 2019[J]. Remote Sensing, 2021, 13(5): 922.",
    "[8]Tatem A J. WorldPop, open data for spatial demography[J]. Scientific Data, 2017, 4: 170004.",
    "[9]Zanaga D, Van De Kerchove R, De Keersmaecker W, et al. ESA WorldCover 10 m 2020 v100[DS/OL]. Zenodo, 2021. DOI: 10.5281/zenodo.5571936.",
    "[10]Crist E P, Cicone R C. A physically-based transformation of thematic mapper data—The TM tasseled cap[J]. IEEE Transactions on Geoscience and Remote Sensing, 1984, GE-22(3): 256-263.",
    "[11]Baig M H A, Zhang L, Shuai T, et al. Derivation of a tasselled cap transformation based on Landsat 8 at-satellite reflectance[J]. Remote Sensing Letters, 2014, 5(5): 423-431.",
    "[12]廖重斌.环境与经济协调发展的定量评判及其分类体系——以珠江三角洲城市群为例[J].热带地理,1999,19(2):171-177.",
    "[13]McFeeters S K. The use of the Normalized Difference Water Index (NDWI) in the delineation of open water features[J]. International Journal of Remote Sensing, 1996, 17(7): 1425-1432.",
    "[14]Zha Y, Gao J, Ni S. Use of normalized difference built-up index in automatically mapping urban areas from TM imagery[J]. International Journal of Remote Sensing, 2003, 24(3): 583-594.",
    "[15]Breiman L. Random forests[J]. Machine Learning, 2001, 45(1): 5-32.",
    "[16]Olofsson P, Foody G M, Herold M, et al. Good practices for estimating area and assessing accuracy of land change[J]. Remote Sensing of Environment, 2014, 148: 42-57.",
    "[17]国家发展和改革委员会.关于滇中城市群发展规划的复函：发改规划〔2020〕71号[Z].2020.",
]
for ref in REFS:
    p = para(ref, ea="宋体", size=10.5, indent=0, before=0, after=2, line=1.25, align=WD_ALIGN_PARAGRAPH.JUSTIFY)

doc.save(OUT)
print("saved:", OUT)

# 统计正文中文字数（不含参考文献）
body_chars = len(re.findall(r"[\u4e00-\u9fff]", ABSTRACT))
print("abstract chinese chars:", body_chars)
print("DONE")
