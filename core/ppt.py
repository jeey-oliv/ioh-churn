"""Ekspor PPT (bahasa Inggris) dari template IOH. Slide 1 template dipertahankan apa adanya, hanya bulannya yang berubah."""
from __future__ import annotations

import io
import os
import re

import pandas as pd
from pptx import Presentation
from pptx.chart.data import CategoryChartData, XyChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE as CT, XL_LABEL_POSITION as LP, XL_LEGEND_POSITION as LG, XL_TICK_LABEL_POSITION as TL
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches as I, Pt

from . import narasi as N_
from .fmt import kab, op
from .strategy import aksi_en, nama_en

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YEL, RED, INK, PANEL, GRAY, BLUE = "FCB813", "E60012", "1A1A1A", "F7F7F7", "595959", "2F6DA8"
FONT = "Indosat Regular"
OPC = {"IOH": YEL, "TELKOMSEL": RED, "XLSF": BLUE}
OPN = {"IOH": "IOH", "TELKOMSEL": "Telkomsel", "XLSF": "XLSmart"}


def rgb(h):
    return RGBColor.from_string(h.lstrip("#"))


def text(s, x, y, w, h, paras, size=12, color=INK, bold=False, align=None, anchor=MSO_ANCHOR.TOP, name=None, gap=0):
    """paras: str atau list; tiap item str atau list of (teks, {bold,color,size})."""
    b = s.shapes.add_textbox(I(x), I(y), I(w), I(h))
    if name: b.name = name
    t = b.text_frame
    t.word_wrap = True
    t.margin_left = t.margin_right = t.margin_top = t.margin_bottom = 0
    t.vertical_anchor = anchor
    for i, p in enumerate(paras if isinstance(paras, list) else [paras]):
        q = t.paragraphs[0] if i == 0 else t.add_paragraph()
        if align: q.alignment = align
        if gap and i: q.space_before = Pt(gap)
        for r in ([(p, {})] if isinstance(p, str) else p):
            u = q.add_run(); u.text = r[0]
            f = u.font
            f.name, f.size, f.bold = FONT, Pt(r[1].get("size", size)), r[1].get("bold", bold)
            f.color.rgb = rgb(r[1].get("color", color))
    return b


def rect(s, x, y, w, h, c, name=None):
    r = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, I(x), I(y), I(w), I(h))
    r.fill.solid(); r.fill.fore_color.rgb = rgb(c); r.line.fill.background(); r.shadow.inherit = False
    if name: r.name = name
    return r


MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
SRC = "Source: normalized Facebook market share data. For direction and priorities, not official sales targets."


def mon(t, y=True): return MON[t.month - 1] + (f" {t.year}" if y else "")
def span(m): return f"{mon(m[0], m[0].year != m[-1].year)}–{mon(m[-1])}"
def pct(x, d=1): return f"{x * 100:.{d}f}%"
def pp(x, d=2): return f"{'+' if x > 0 else '−' if x < 0 else ''}{abs(x):.{d}f} pp"
def num(x): return f"{x:,.0f}"


def kota(k):
    k = kab(k)
    return k[5:] + " City" if k.startswith("Kota ") else k


def short(x):
    a = abs(x)
    if a >= 999_500: return f"{x / 1e6:.2f}M"
    if a >= 1e4: return f"{x / 1e3:.0f}K"
    return f"{x:,.0f}"


class Deck:
    def __init__(self, B):
        self.B, self.p = B, Presentation(os.path.join(HERE, "template", "ioh_template.pptx"))
        self.lay = next((l for l in self.p.slide_layouts if l.name == "DEFAULT"), self.p.slide_layouts[0])
        self.n = 1

    def slide(self, label, title, notes="", foot=SRC):
        s = self.p.slides.add_slide(self.lay)
        self.n += 1
        rect(s, 0, 0, .08, 5.625, YEL, "Accent bar")
        text(s, .43, .2, 8.6, .2, label, 10, RED, True, name="Label")
        text(s, .43, .41, 9.1, .72, title, 21, INK, True, name="Title")
        text(s, .43, 5.36, 8.4, .17, foot, 8, GRAY, name="Source")
        text(s, 9.05, 5.36, .5, .17, str(self.n), 8, GRAY, align=PP_ALIGN.RIGHT, name="Page")
        if notes: self.catat(s, notes)
        return s

    @staticmethod
    def catat(s, isi):
        """Catatan pembicara. Master catatan di template tidak punya kotak teks, jadi dibuat bila perlu."""
        ns = s.notes_slide
        tf = ns.notes_text_frame
        if tf is None:
            from pptx.oxml import parse_xml
            ns.shapes._spTree.append(parse_xml(
                '<p:sp xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main">'
                '<p:nvSpPr><p:cNvPr id="3" name="Catatan"/><p:cNvSpPr><a:spLocks noGrp="1"/></p:cNvSpPr><p:nvPr><p:ph type="body" idx="1"/></p:nvPr></p:nvSpPr>'
                '<p:spPr><a:xfrm><a:off x="685800" y="4400550"/><a:ext cx="5486400" cy="3600450"/></a:xfrm><a:prstGeom prst="rect"><a:avLst/></a:prstGeom></p:spPr>'
                '<p:txBody><a:bodyPr/><a:lstStyle/><a:p/></p:txBody></p:sp>'))
            tf = ns.notes_text_frame
        tf.text = isi

    # ---------- grafik
    def _font(self, o, size=10, color=GRAY, bold=False):
        o.font.size, o.font.name, o.font.bold = Pt(size), FONT, bold
        o.font.color.rgb = rgb(color)

    def _axes(self, c, fmt=None, val=True, grid=True, lo=None, hi=None):
        v, k = c.value_axis, c.category_axis
        v.has_major_gridlines = grid and val
        if v.has_major_gridlines: v.major_gridlines.format.line.color.rgb = rgb("E6E6E6")
        v.format.line.fill.background(); v.visible = val
        if val: self._font(v.tick_labels, 9)
        if fmt and val: v.tick_labels.number_format, v.tick_labels.number_format_is_linked = fmt, False
        if lo is not None: v.minimum_scale = lo
        if hi is not None: v.maximum_scale = hi
        k.has_major_gridlines = False; k.format.line.color.rgb = rgb("BFBFBF"); self._font(k.tick_labels, 9)
        k.tick_label_position = TL.LOW

    def line(self, s, x, y, w, h, cats, series, fmt='0"%"', size=9, legend=True, lo=None, hi=None, alt=""):
        d = CategoryChartData(number_format="0.00"); d.categories = cats
        for n, v, *_ in series: d.add_series(n, v)
        g = s.shapes.add_chart(CT.LINE, I(x), I(y), I(w), I(h), d)
        c = g.chart
        self._style(g, c, legend, alt)
        self._axes(c, fmt, lo=lo, hi=hi)
        for q, (n, v, col, wd, *dash) in zip(c.plots[0].series, series):
            q.smooth = False; q.format.line.color.rgb = rgb(col); q.format.line.width = Pt(wd)
            q.marker.style = None
            from pptx.enum.chart import XL_MARKER_STYLE as MS
            q.marker.style = MS.NONE
            if dash:
                from pptx.enum.dml import MSO_LINE
                q.format.line.dash_style = MSO_LINE.DASH
        return c

    def _style(self, g, c, legend, alt):
        g._element.nvGraphicFramePr.cNvPr.set("descr", alt)
        c.font.name, c.font.size = FONT, Pt(9)
        c.has_title = False; c.has_legend = legend
        if legend:
            c.legend.position, c.legend.include_in_layout = LG.TOP, False
            self._font(c.legend, 10, INK)

    def table(self, s, x, y, widths, rows, head, rh=.3, size=10, right=(), colors=None):
        t = s.shapes.add_table(len(rows) + 1, len(head), I(x), I(y), I(sum(widths)), I(rh * (len(rows) + 1)))
        t.name = "Tabel"
        tb = t.table
        pr = t._element.graphic.graphicData.tbl.tblPr
        for a in ("bandRow", "firstRow"): pr.set(a, "0")
        sid = pr.find("{http://schemas.openxmlformats.org/drawingml/2006/main}tableStyleId")
        if sid is not None: sid.text = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"      # tanpa gaya
        for j, w in enumerate(widths): tb.columns[j].width = I(w)
        for i, r in enumerate([head] + rows):
            tb.rows[i].height = I(rh)
            for j, v in enumerate(r):
                c = tb.cell(i, j)
                c.margin_left = c.margin_right = I(.07); c.margin_top = c.margin_bottom = I(.02); c.vertical_anchor = MSO_ANCHOR.MIDDLE
                c.fill.solid(); c.fill.fore_color.rgb = rgb(YEL if i == 0 else PANEL if i % 2 == 0 else "FFFFFF")
                q = c.text_frame.paragraphs[0]; q.alignment = PP_ALIGN.RIGHT if j in right else PP_ALIGN.LEFT
                u = q.add_run(); u.text = str(v)
                u.font.size, u.font.name, u.font.bold = Pt(size), FONT, i == 0 or j == 0
                u.font.color.rgb = rgb(INK)
        return tb

    def last(self, c, series, fmt="{:.1f}%"):
        """Nilai terakhir ditulis langsung di ujung garis."""
        for q, (n, v, col, *_ ) in zip(c.plots[0].series, series):
            i = max(k for k, z in enumerate(v) if z is not None)
            L = q.points[i].data_label
            L.position = LP.ABOVE
            L.text_frame.text = fmt.format(v[i])
            f = L.text_frame.paragraphs[0].runs[0].font
            f.size, f.bold, f.name = Pt(10), True, FONT
            f.color.rgb = rgb("9A6B00" if col == YEL else col)

    def ticks(self, s, c, x, y, w, labels):
        """Ganti label sumbu yang berdesakan dengan beberapa penanda waktu saja. labels: [(posisi 0..1, teks)]"""
        c.category_axis.tick_label_position = TL.NONE
        for p, t in labels:
            al = PP_ALIGN.LEFT if p < .05 else PP_ALIGN.RIGHT if p > .95 else PP_ALIGN.CENTER
            X = x if p < .05 else x + w - 1 if p > .95 else x + w * p - .5
            text(s, X, y, 1, .17, t, 9, GRAY, align=al)

    def key(self, s, x, y, items):
        for n, c in items:
            rect(s, x, y + .045, .2, .07, c)
            text(s, x + .27, y, 1.1, .17, n, 10, INK)
            x += .42 + len(n) * .085


def cover(D: Deck):
    """Slide 1 template tidak disentuh, kecuali bulan data."""
    t = D.B.last_raw
    for h in D.p.slides[0].shapes:
        if h.has_text_frame:
            for q in h.text_frame.paragraphs:
                for r in q.runs:
                    r.text = re.sub(r"\b(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC) 20\d{2}\b", f"{mon(t).upper()}", r.text) if re.search(r"[A-Z]{3} 20\d{2}", r.text) else r.text


def headline(p):
    a = "is up" if p["d_ms"] > .05 else "is down" if p["d_ms"] < -.05 else "is holding"
    if p["d_soga"] < -.5 and p["d_ms"] >= -.05:
        return f"Share {a}, but IOH is winning fewer new customers"
    if p["d_churn"] > .5 and p["d_ms"] < 0:
        return "IOH's market share is slipping as its churn share rises"
    return f"IOH's market share {a} at {pct(p['now'].base_sh)}"


def since(p): return "vs " + mon(p["ref"])


def s_summary(D):
    B, T, p = D.B, D.B.T, N_.pasar(D.B)
    ok = T["ekstra"] <= 0
    s = D.slide("Executive summary", f"IOH is on pace to reach a {pct(T['share_target'])} share" if ok else f"A {pct(T['share_target'])} share takes {T['total'] / T['laju'] - 1:.0%} more gross adds than today's pace",
                "Extra gross adds = gross adds required minus the current pace (average of the last 8 weeks). " + SRC)
    rect(s, .43, 1.32, 3.35, 3.85, INK, "Hero panel")
    text(s, .68, 1.52, 2.9, .25, "Extra gross adds needed", 12, "FFFFFF", True)
    text(s, .68, 1.78, 2.95, .8, short(max(T["ekstra"], 0)), 46, YEL, True)
    text(s, .68, 2.62, 2.9, .45, f"{span(B.hz)}, likely range {short(T['ekstra_lo'])}–{short(T['ekstra_hi'])}", 10.5, "D9D9D9")
    W = 2.85
    for i, (n, v, c) in enumerate([("Required", T["total"], YEL), ("Current pace", T["laju"], "8C8C8C")]):
        y = 3.35 + i * .82
        text(s, .68, y, W, .22, [[(n + "  ", {"color": "D9D9D9"}), (short(v), {"bold": True, "color": "FFFFFF"})]], 12)
        rect(s, .68, y + .28, W * v / max(T["total"], T["laju"]), .2, c)
    F = [(pp(p["d_ms"]), "Market share " + since(p), f"Now {pct(p['now'].base_sh, 2)}. Without a change in pace, it drifts to {pct(T['share_tanpa_aksi'])} by {mon(B.hz[-1])}.", p["d_ms"] >= 0),
         (pp(p["d_soga"]), "Share of gross adds (SOGA) " + since(p), f"IOH now captures {pct(p['now'].ga_sh)} of new customers in the market.", p["d_soga"] >= 0)]
    if B.R is not None:
        d = B.R.sort_values("ms_delta").iloc[0]
        if d.ms_delta < 0:
            F.append((pp(d.ms_delta), f"{nama_en(d.nama)}, last {B.W} weeks", f"{int(d.n_kab)} cities and regencies. {op(d.naik)} gained the most there ({pp(d.naik_pp)}).", False))
    r = B.q.get("rgu_stat", {}).get(("RGU90D", "Circle Java"))
    F.append((f"{r['from_peak'] * 100:.0f}%".replace("-", "−"), f"RGU90D from its {mon(r['peak_month'])} peak", f"Active customers now {short(r['now'])}, down from {short(r['peak'])}.", False) if r and r["from_peak"] < -.005
             else (pct(T["churn"] / T["total"], 0), "of required gross adds only replace churn", f"About {short(T['churn'])} customers are expected to leave.", False))
    h = 3.85 / len(F)
    for i, (n, a, b, good) in enumerate(F):
        y = 1.32 + i * h
        if i: rect(s, 4.1, y, 5.42, .01, "D0D0D0")
        text(s, 4.1, y, 1.75, h, n, 21, "2E7D5B" if good else RED, True, anchor=MSO_ANCHOR.MIDDLE)
        text(s, 5.95, y, 3.57, h, [[(a, {"bold": True, "size": 12})], [(b, {"size": 10.5, "color": "404040"})]], anchor=MSO_ANCHOR.MIDDLE, gap=2)


def s_market(D):
    B = D.B; p = N_.pasar(B)
    s = D.slide("Market position", headline(p), "XLSmart combines XL, AXIS and Smartfren. " + SRC)
    M = B.months; ms = sorted(M.month.unique())[-13:]
    cats = [f"{mon(pd.Timestamp(m), False)} {pd.Timestamp(m):%y}" for m in ms]
    D.key(s, .43, 1.24, [("IOH", YEL), ("Telkomsel", RED), ("XLSmart", BLUE)])
    for i, (t, sub, c, dl, up) in enumerate([("Market share", "Share of customers", "base_sh", p["d_ms"], 1), ("SOGA", "Share of new customers", "ga_sh", p["d_soga"], 1), ("Churn share", "Share of lost customers, lower is better", "churn_sh", p["d_churn"], -1)]):
        x = .43 + i * 3.11; good = dl * up >= 0
        rect(s, x, 1.55, 2.87, 3.62, PANEL)
        text(s, x + .15, 1.66, 2.6, .22, t, 13, INK, True)
        text(s, x + .15, 1.89, 2.6, .18, sub, 9, GRAY)
        X = M[M.month.isin(ms)].pivot(index="month", columns="grp", values=c) * 100
        ser = [(OPN[g], [round(float(v), 2) for v in X[g]], OPC[g], 3.5 if g == "IOH" else 1.75) for g in ("TELKOMSEL", "XLSF", "IOH") if g in X]
        a = [v for q in ser for v in q[1]]
        ch = D.line(s, x + .02, 2.08, 2.83, 2.1, cats, ser, legend=False, lo=int(min(a)) - 1, hi=int(max(a)) + 2, alt=f"{t} by operator, monthly")
        ch.value_axis.major_unit = max(2, round((max(a) - min(a) + 3) / 4))
        D.ticks(s, ch, x + .42, 4.16, 2.3, [(0, cats[0]), (1, cats[-1])])
        text(s, x + .15, 4.36, 1.35, .4, pct(p["now"][c]), 23, INK, True)
        text(s, x + 1.45, 4.42, 1.35, .3, pp(dl), 14, "2E7D5B" if good else RED, True, align=PP_ALIGN.RIGHT)
        text(s, x + .15, 4.82, 1.3, .2, f"IOH, {mon(p['month'])}", 9, GRAY); text(s, x + 1.45, 4.82, 1.35, .2, since(p), 9, GRAY, align=PP_ALIGN.RIGHT)


def s_forecast(D):
    B, X, T = D.B, D.B.fc, D.B.T
    a = X.mean.mean() / X.hist.tail(8).mean() - 1
    s = D.slide("Churn forecast", f"Churn {'stays flat' if abs(a) < .02 else 'rises' if a > 0 else 'eases'}, costing IOH {short(T['churn'])} customers in {T['n']} weeks",
                f"Method selected from {X.n_test} historical tests. Holiday effects (Lebaran, year-end) are not modelled. " + SRC)
    h, f = X.hist.tail(26) * 100, X.mean * 100
    idx = list(h.index) + list(f.index); nh, nf = len(h), len(f)
    cats = [f"{d.day} {mon(d, False)}" for d in idx]
    ser = [("Upper", [None] * nh + [round(float(v) * (1 + X.err80), 3) for v in f], "B0B0B0", 1.25, 1), ("Lower", [None] * nh + [round(float(v) * (1 - X.err80), 3) for v in f], "B0B0B0", 1.25, 1),
           ("Actual", [round(float(v), 3) for v in h] + [None] * nf, INK, 2.5), ("Forecast", [None] * (nh - 1) + [round(float(h.iloc[-1]), 3)] + [round(float(v), 3) for v in f], YEL, 4)]
    text(s, .43, 1.3, 3, .22, "IOH weekly churn rate", 12, INK, True)
    D.key(s, 3.0, 1.32, [("Actual", INK), ("Forecast", YEL), ("80% range", "B0B0B0")])
    v = list(h) + list(f)
    lo, hi = int(min(v) * 9) / 10, int(max(v) * 11 + 1) / 10
    ch = D.line(s, .33, 1.55, 6.15, 3.5, cats, ser, fmt='0.0"%"', legend=False, lo=lo, hi=hi, alt="Weekly churn rate of IOH, actual and forecast")
    ch.value_axis.major_unit = .2 if hi - lo > .5 else .1
    D.ticks(s, ch, .85, 5.0, 5.5, [(0, cats[0]), ((nh - .5) / (nh + nf), "Forecast starts"), (1, cats[-1])])
    rect(s, 6.7, 1.32, 2.82, 3.85, PANEL)
    for y, n, t, c in ((1.47, pct(X.mean.mean(), 2), "expected churn per week", INK), (2.42, short(T["churn"]), f"customers lost, {span(B.hz)}", RED), (3.37, f"±{X.err80 * 100:.0f}%", "margin on the period total", INK)):
        text(s, 6.9, y, 2.45, .45, n, 25, c, True); text(s, 6.9, y + .47, 2.45, .2, t, 10.5, "404040")
    text(s, 6.9, 4.4, 2.45, .65, (f"In past tests, the actual figure fell inside this range {X.coverage:.0%} of the time. " if X.coverage is not None else "") + "Holiday effects are not included.", 9, GRAY)


def s_target(D):
    B, T = D.B, D.B.T
    r = T["churn"] / T["total"] if T["total"] else 0
    s = D.slide("Target", f"{r:.0%} of the gross adds IOH needs will only replace churn", "Closing base = opening base + gross adds − churn, applied equally to IOH and competitors. " + SRC)
    v = [T["churn"], T["jaga"], T["naik"], T["total"], T["laju"], T["ekstra"]]
    base, c = [0] * 6, 0
    for i in range(3): base[i] = min(c, c + v[i]); c += v[i]
    base[4] = max(T["ekstra"], 0)
    d = CategoryChartData(number_format="0.00")
    d.categories = ["Replace churn", "Hold share", f"Gain {(T['share_target'] - T['share']) * 100:.1f} pp", "Required", "Current pace", "Extra needed"]
    d.add_series("Base", [x / 1e6 for x in base]); d.add_series("Gross adds (M)", [round(abs(x) / 1e6, 3) for x in v])
    text(s, .43, 1.26, 9, .22, f"Gross adds, {span(B.hz)}", 12, INK, True)
    g = s.shapes.add_chart(CT.COLUMN_STACKED, I(.33), I(1.42), I(9.3), I(2.3), d); ch = g.chart
    D._style(g, ch, False, "Bridge from churn replacement to extra gross adds needed")
    D._axes(ch, val=False, lo=0, hi=T["total"] / 1e6 * 1.15); D._font(ch.category_axis.tick_labels, 11, INK, True)
    pl = ch.plots[0]; pl.gap_width, pl.overlap = 35, 100; pl.series[0].format.fill.background()
    for i, col in enumerate([YEL, YEL, YEL, INK, "BFBFBF", RED]):
        pt = pl.series[1].points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(col)
        L = pt.data_label; small = abs(v[i]) < .09 * T["total"]
        L.position = LP.INSIDE_BASE if small else LP.CENTER
        L.text_frame.text = ("−" if v[i] < 0 else "") + short(abs(v[i])); q = L.text_frame.paragraphs[0].runs[0].font
        q.size, q.bold, q.name = Pt(13), True, FONT; q.color.rgb = rgb("FFFFFF" if col in (INK, RED) and not small else INK)
    M = B.M; n = len(M); w = (9.09 - .15 * (n - 1)) / n
    for i, (m, x) in enumerate(M.iterrows()):
        X = .43 + i * (w + .15)
        rect(s, X, 3.85, w, 1.35, PANEL)
        text(s, X + .15, 3.95, w - .3, .22, [[(mon(m), {"bold": True}), (f"   {int(x.minggu)} weeks", {"color": GRAY, "size": 9.5})]], 12)
        text(s, X + .15, 4.2, w - .3, .42, [[(short(x.total), {"bold": True, "size": 22}), ("  gross adds", {"size": 10, "color": GRAY})]])
        text(s, X + .15, 4.66, w - .3, .45, [[("+" + short(max(x.ekstra, 0)), {"bold": True, "color": RED}), (" vs current pace", {"color": "404040"})], [("Share target ", {"color": "404040"}), (pct(x.share_target, 2), {"bold": True})]], 10)


def s_city(D):
    B = D.B; K = B.K[B.K.ekstra > 0].head(10)
    if not len(K): return
    cov = K.ekstra.sum() / B.K.ekstra.clip(lower=0).sum()
    s = D.slide("Priority areas", f"{len(K)} areas hold {cov:.0%} of the extra gross adds needed", "Areas marked * need a data check: the base of every operator there moved abnormally in the last 3 months. " + SRC,
                SRC.split(". For")[0] + "." + (" * Check data: all operators' base moved abnormally here." if K.cek_data.any() else ""))
    X = [.43, 2.35, 5.55, 7.0]
    for x, t in zip(X, ["City / regency", "Extra gross adds", "Share now → target", "Fastest-growing rival"]):
        text(s, x, 1.25, 2.6, .2, t, 9.5, GRAY, True)
    rh = 3.72 / len(K); mx = K.ekstra.max()
    for i, (k, r) in enumerate(K.iterrows()):
        y = 1.48 + i * rh
        if i % 2 == 0: rect(s, .33, y, 9.19, rh, PANEL)
        t = lambda x, w, v, **a: text(s, x, y, w, rh, v, a.pop("size", 11), anchor=MSO_ANCHOR.MIDDLE, **a)
        t(X[0], 1.9, kota(k) + (" *" if r.cek_data else ""), bold=True)
        w = 2.3 * r.ekstra / mx
        rect(s, X[1], y + rh * .2, w, rh * .6, RED if i < 3 else YEL)
        t(X[1] + w + .08, .8, num(r.ekstra), bold=True)
        t(X[2], 1.4, f"{pct(r.share)} → {pct(r.share_target)}")
        t(X[3], 2.5, [[(op(r.naik), {"bold": True}), (f"  {pp(r.naik_pp, 1)}", {"color": RED})]] if r.naik_pp >= .2 else [[("None standing out", {"color": GRAY})]])


def s_cluster(D):
    B, R = D.B, D.B.R; w = R.sort_values("ms_delta").iloc[0]; n = len(R)
    s = D.slide("Clusters", f"{op(w.naik)} is gaining where IOH is losing the most" if w.ms_delta < -.3 and w.naik_pp >= .2 else f"Java splits into {n} types of market",
                "K-Means on base size, share, share change, churn, churn trend and net add rate. A rival's gain does not prove that IOH customers moved to that rival. " + SRC)
    cs = [c for c in ("TELKOMSEL", "XL", "SMARTFREN") if "d_" + c in R]; col = {"TELKOMSEL": RED, "XL": BLUE, "SMARTFREN": "8A5BA6"}
    text(s, .43, 1.26, 4, .22, f"Change in share over {B.W} weeks (pp)", 12, INK, True)
    D.key(s, 4.5, 1.28, [("IOH", YEL)] + [(op(c), col[c]) for c in cs])
    d = CategoryChartData(number_format="0.0"); d.categories = [nama_en(x) for x in R.nama]
    d.add_series("IOH", [round(float(x), 2) for x in R.ms_delta])
    for c in cs: d.add_series(op(c), [round(float(x), 2) for x in R["d_" + c]])
    g = s.shapes.add_chart(CT.COLUMN_CLUSTERED, I(.33), I(1.5), I(9.29), I(1.75), d); c = g.chart
    D._style(g, c, False, "Share change by operator in each cluster"); D._axes(c, val=False)
    c.category_axis.tick_label_position = TL.NONE
    pl = c.plots[0]; pl.gap_width, pl.overlap = 45, 0; pl.has_data_labels = True
    pl.data_labels.number_format, pl.data_labels.number_format_is_linked, pl.data_labels.position = "+0.0;−0.0;0.0", False, LP.OUTSIDE_END
    D._font(pl.data_labels, 8.5, INK)
    for q, cc in zip(pl.series, [YEL] + [col[x] for x in cs]):
        q.format.fill.solid(); q.format.fill.fore_color.rgb = rgb(cc); q.invert_if_negative = False
    W = 9.09 / n; g_ = .1
    for i, (_, r) in enumerate(R.iterrows()):
        x = .43 + i * W; cw = W - g_
        rect(s, x, 3.35, cw, 1.85, PANEL); rect(s, x, 3.35, cw, .06, r.warna)
        text(s, x + .1, 3.48, cw - .16, .4, nama_en(r.nama), 11.5 if n <= 5 else 9.5, INK, True)
        text(s, x + .1, 3.9, cw - .16, 1.25, [[("Share  ", {"color": GRAY}), (pct(r.ms), {"bold": True})], [("Churn  ", {"color": GRAY}), (pct(r.churn, 2) + "/wk", {"bold": True})],
             [("Areas  ", {"color": GRAY}), (str(int(r.n_kab)), {"bold": True})], [("Base  ", {"color": GRAY}), (f"{r.share_base:.0%} of IOH", {"bold": True})], [("Extra  ", {"color": GRAY}), (short(r.ekstra) if r.ekstra > 0 else "On pace", {"bold": True, "color": RED if r.ekstra > 0 else "2E7D5B"})]], 10, gap=1.5)


def s_strategy(D):
    B, R = D.B, D.B.R
    why = {}
    for _, r in R.iterrows():
        z = [f"Share {pp(r.ms_delta)}"] if abs(r.ms_delta) >= .3 else [f"Share stable at {pct(r.ms)}"]
        if r.churn >= B.info["circle"]["churn"] * 1.15: z.append(f"Churn {r.churn / B.info['circle']['churn']:.1f}x circle average")
        elif r.soga < r.ms - .005: z.append(f"SOGA {pct(r.soga)} below share {pct(r.ms)}")
        if len(z) < 2 or r.naik_pp >= .5: z.append(f"{op(r.naik)} {pp(r.naik_pp)}")
        why[r.nama] = z[:3]
    s = D.slide("Strategy", "Each market type needs its own play, most urgent first", "\n\n".join(f"{nama_en(k)}: " + "; ".join(why[k]) + "\n" + "\n".join("- {0} ({2}). KPI: {1}.".format(*aksi_en(a)) for a in v) for k, v in B.aksi.items()) + "\n\nThese are starting points. Pilot them against control areas first.")
    R = R.assign(u=[min(a["prio"] for a in B.aksi[k]) for k in R.nama]).sort_values(["u", "ms_delta"]).head(6)
    X = [.43, 2.38, 4.6, 7.95]
    for x, t in zip(X, ["Cluster", "What is happening", "What to do", "How to measure"]): text(s, x, 1.25, 2.5, .2, t, 9.5, GRAY, True)
    h = 3.72 / len(R)
    for i, (_, r) in enumerate(R.iterrows()):
        y = 1.48 + i * h; hh = h - .07; dark = r.warna not in ("#FCB813", "#F0803C")
        rect(s, X[0], y, 9.09, hh, PANEL); rect(s, X[0], y, 1.8, hh, r.warna)
        m = dict(anchor=MSO_ANCHOR.MIDDLE)
        text(s, X[0] + .12, y, 1.6, hh, nama_en(r.nama), 12, "FFFFFF" if dark else INK, True, **m)
        text(s, X[1], y, 2.1, hh, why[r.nama][:2], 10, "404040", gap=2, **m)
        A = [aksi_en(a) for a in B.aksi[r.nama][:2]]
        text(s, X[2], y, 3.25, hh, [f"{j + 1}. {a[0]}" for j, a in enumerate(A)], 10, INK, True, gap=2, **m)
        text(s, X[3], y, 1.52, hh, A[0][1], 9.5, "404040", **m)


def s_quality(D):
    B, q = D.B, D.B.q
    r, n = q.get("rgu_stat", {}).get(("RGU90D", "Circle Java")), q.get("baru")
    if not r and not n: return
    if r and r["from_peak"] < -.005: j = f"Active customers are down {-r['from_peak']:.0%}" + (", new ones buy fewer packs" if q.get("pasif") else " from their peak")
    elif r: j = "Active customers are at their highest level"
    else: j = "New customers are buying fewer packs" if n["from_peak"] < -.05 else "Pack purchases by new customers are holding up"
    s = D.slide("Customer quality", j, "RGU90D and pack purchases come from Power BI. Definitions differ from market share data, so compare direction only.", "Source: Power BI (RGU, data pack purchase). Definitions differ from market share data, so figures are not added together.")
    two = bool(r and n); W = 4.45 if two else 9.09; x = .43
    if r:
        z = q["rgu"]; z = z[(z.metric == "RGU90D") & (z.area == "Circle Java")].set_index("month").value.sort_index().tail(24)
        v = [round(a / 1e6, 2) for a in z]
        rect(s, x, 1.32, W, 3.85, PANEL)
        text(s, x + .18, 1.43, 2.4, .22, "RGU90D, Circle Java", 12, INK, True); text(s, x + .18, 1.66, 2.6, .18, "Million customers", 9, GRAY)
        text(s, x + W - 1.65, 1.38, 1.5, .5, f"−{-r['from_peak'] * 100:.0f}%" if r["from_peak"] < 0 else "Peak", 27, RED if r["from_peak"] < 0 else INK, True, align=PP_ALIGN.RIGHT)
        ch = D.line(s, x + .05, 1.92, W - .1, 2.55, [f"{mon(i, False)} {i:%y}" for i in z.index], [("RGU90D", v, YEL, 4)], fmt="0", legend=False, lo=int(min(v)) - 1, hi=int(max(v)) + 2, alt="RGU90D, Circle Java")
        ch.value_axis.major_unit = 2; D.ticks(s, ch, x + .45, 4.42, W - .65, [(0, f"{mon(z.index[0])}"), (1, f"{mon(z.index[-1])}")])
        text(s, x + .18, 4.68, W - .3, .4, f"From {short(r['peak'])} in {mon(r['peak_month'])} to {short(r['now'])} in {mon(r['month'])}.", 11, INK)
        x += 4.64
    if n:
        t = q["tenure"]; z = t[t.label.str.upper().str.replace(" ", "") == "0-1M"].groupby("month").value.sum().tail(12)
        rect(s, x, 1.32, W, 3.85, PANEL)
        text(s, x + .18, 1.43, 2.8, .22, "New-customer pack purchases", 12, INK, True); text(s, x + .18, 1.66, 2.6, .18, "Tenure 0–1 month, thousands", 9, GRAY)
        text(s, x + W - 1.65, 1.38, 1.5, .5, f"−{-n['from_peak'] * 100:.0f}%" if n["from_peak"] < 0 else "Peak", 27, RED if n["from_peak"] < 0 else INK, True, align=PP_ALIGN.RIGHT)
        d = CategoryChartData(number_format="#,##0"); d.categories = [mon(i, False) for i in z.index]; d.add_series("Pack purchases", [round(a / 1e3) for a in z])
        g = s.shapes.add_chart(CT.COLUMN_CLUSTERED, I(x + .05), I(1.92), I(W - .1), I(2.65), d); c = g.chart
        D._style(g, c, False, "Pack purchases by new customers"); D._axes(c, val=False, lo=0)
        p = c.plots[0]; p.gap_width = 40; p.has_data_labels = True; p.data_labels.position = LP.OUTSIDE_END
        p.data_labels.number_format, p.data_labels.number_format_is_linked = "#,##0", False; D._font(p.data_labels, 10, INK, True)
        p.series[0].format.fill.solid(); p.series[0].format.fill.fore_color.rgb = rgb(YEL)
        pt = p.series[0].points[len(z) - 1]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = rgb(RED)
        text(s, x + .18, 4.68, W - .3, .4, f"Longer-tenure customers fell only {-q['lama']['from_peak']:.0%} from peak." if q["lama"]["from_peak"] > n["from_peak"] else f"Longer-tenure customers are {-q['lama']['from_peak']:.0%} below peak.", 11, INK)


def build(B) -> bytes:
    D = Deck(B)
    cover(D); s_summary(D); s_market(D); s_forecast(D); s_target(D); s_city(D)
    if B.R is not None:
        s_cluster(D); s_strategy(D)
    s_quality(D)
    b = io.BytesIO(); D.p.save(b)
    return b.getvalue()
