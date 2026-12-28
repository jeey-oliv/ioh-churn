"""Gaya visual: hitam, kuning, dan merah dari template presentasi IOH. Halaman abu muda, isi dalam kartu putih."""
import os

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

from .fmt import judul as T

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YEL, RED, INK, PANEL, GRAY, LINE = "#FCB813", "#E60012", "#1A1A1A", "#F4F4F4", "#666666", "#E2E2E2"
BLUE, ORANGE, GREEN = "#2F6DA8", "#F0803C", "#2E7D5B"
OPC = {"IOH": YEL, "TELKOMSEL": RED, "XLSF": BLUE, "XL": BLUE, "SMARTFREN": "#8A5BA6", "INDOSAT": YEL, "HUTCHISON": ORANGE}
OPN = {"IOH": "IOH", "TELKOMSEL": "Telkomsel", "XLSF": "XLSmart"}
STATUS = {"Kritis": RED, "Waspada": YEL, "Aman": GREEN}

CSS = f"""<style>
html, body, .stApp, .stMarkdown, button, input {{font-family:'Indosat','Segoe UI','Helvetica Neue',Arial,sans-serif;}}
.stApp {{background:{PANEL};}}
header[data-testid="stHeader"] {{background:transparent;}}
.block-container {{padding:1.4rem 2.2rem 4rem; max-width:1320px;}}
section[data-testid="stSidebar"] {{background:#fff; border-right:1px solid {LINE};}}
section[data-testid="stSidebar"] [role="radiogroup"] {{gap:.1rem;}}
section[data-testid="stSidebar"] [role="radiogroup"] label {{padding:.42rem .7rem; width:100%; border-left:4px solid transparent; margin:0;}}
section[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child:not(:only-child) {{display:none;}}
section[data-testid="stSidebar"] [role="radiogroup"] label:hover {{background:{PANEL};}}
section[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked) {{background:#FFF4D6; border-left-color:{YEL}; font-weight:700;}}
div[data-testid="stVerticalBlock"] > div[data-testid="stLayoutWrapper"] > div[data-testid="stVerticalBlock"][class*="st-key-k_"], .st-key-kartu {{background:#fff;}}
[class*="st-key-k_"] {{background:#fff; border:1px solid {LINE}; padding:1.1rem 1.25rem 1.15rem; height:100%;}}
.kepala {{background:{INK}; color:#fff; padding:1.35rem 1.7rem 1.45rem; border-left:10px solid {YEL}; margin-bottom:.35rem;}}
.kepala .l {{color:{YEL}; font-weight:700; font-size:.9rem;}}
.kepala .j {{font-size:1.75rem; font-weight:700; line-height:1.22; margin:.15rem 0 0; max-width:34em;}}
.kepala .s {{color:#CFCFCF; font-size:.98rem; margin-top:.4rem; max-width:60em;}}
.bag {{font-size:1.08rem; font-weight:700; color:{INK}; margin:0;}}
.bagsub {{color:{GRAY}; font-size:.88rem; margin-top:.1rem;}}
.kpi {{background:#fff; border:1px solid {LINE}; border-top:4px solid {INK}; padding:.85rem 1.05rem .9rem; height:100%;}}
.kpi .t {{font-size:.88rem; color:{GRAY}; font-weight:600;}}
.kpi .n {{font-size:1.85rem; font-weight:700; line-height:1.2; font-variant-numeric:tabular-nums;}}
.kpi .d {{font-size:.86rem; color:{GRAY};}} .kpi .d.r {{color:{RED}; font-weight:600;}} .kpi .d.g {{color:{GREEN}; font-weight:600;}}
.temuan {{display:grid; grid-template-columns:7.2rem 1fr; gap:.2rem 1rem; align-items:center; padding:.72rem 0; border-top:1px solid {LINE};}}
.temuan:first-child {{border-top:0;}} .temuan .n {{font-size:1.35rem; font-weight:700;}} .temuan b {{font-size:.98rem;}}
.temuan .k {{font-size:.88rem; color:{GRAY};}}
.bar {{margin:.55rem 0;}} .bar .a {{display:flex; justify-content:space-between; font-size:.95rem; margin-bottom:.22rem;}} .bar .a b {{font-size:1.05rem;}}
.bar .b {{height:30px; background:#EDEDED; display:flex;}} .bar .b > div {{height:100%; display:flex; align-items:center; justify-content:center; font-weight:700; font-size:.9rem; overflow:hidden; white-space:nowrap;}}
.aksi {{display:grid; grid-template-columns:2.2rem 1fr 7rem; gap:.1rem .9rem; padding:.8rem 0; border-top:1px solid {LINE};}}
.aksi:first-child {{border-top:0;}} .aksi .no {{background:{INK}; color:{YEL}; font-weight:700; width:2rem; height:2rem; display:flex; align-items:center; justify-content:center;}}
.aksi b {{font-size:1rem;}} .aksi .a {{font-size:.9rem; color:#444;}} .aksi .w {{font-size:.86rem; color:{GRAY}; text-align:right;}}
.chip {{display:inline-block; padding:.12rem .6rem; font-size:.82rem; font-weight:700; color:#fff; background:{GRAY};}}
.catatan {{background:#fff; border:1px solid {LINE}; padding:.65rem 1rem; font-size:.9rem; color:#444;}}
.catatan.yel {{background:#FFF4D6; border-color:#F3DFA5;}} .catatan.awas {{background:#FDECEC; border-color:#F5C6C9;}}
.langkah {{background:#fff; border:1px solid {LINE}; padding:1.1rem 1.2rem; height:100%;}}
.langkah .n {{background:{YEL}; font-weight:700; width:2.1rem; height:2.1rem; display:flex; align-items:center; justify-content:center; margin-bottom:.6rem;}}
.langkah b {{font-size:1.05rem;}} .langkah div.k {{font-size:.92rem; color:#444; margin-top:.2rem;}}
.gerak {{border-left:5px solid {GRAY}; padding:.1rem 0 .1rem .8rem; margin:.1rem 0 .3rem;}} .gerak b {{font-size:.97rem;}} .gerak .k {{font-size:.85rem; color:{GRAY};}}
.cek {{font-size:.86rem; padding:.18rem 0; line-height:1.35;}} .cek .no {{color:{GRAY};}}
@media (max-width:700px) {{.block-container {{padding:3rem 1rem 3rem;}} .kepala .j {{font-size:1.3rem;}} .temuan {{grid-template-columns:5.6rem 1fr;}} .aksi {{grid-template-columns:2.2rem 1fr;}} .aksi .w {{grid-column:2; text-align:left;}}}}
</style>"""


def setup():
    st.set_page_config("IOH Growth Studio", "📶", layout="wide")
    t = go.layout.Template()
    ax = dict(gridcolor="#EDEDED", linecolor="#BDBDBD", zeroline=False, tickfont=dict(color=GRAY), title=dict(font=dict(color=GRAY, size=12)))
    t.layout = go.Layout(font=dict(family="Indosat, Segoe UI, Arial, sans-serif", size=13, color=INK), separators=",.",
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=[YEL, RED, BLUE, ORANGE, "#8A5BA6", GREEN],
                         xaxis={**ax, "showgrid": False}, yaxis=ax, margin=dict(l=8, r=8, t=30, b=8),
                         legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title_text=""), hoverlabel=dict(bgcolor="white"))
    pio.templates["ioh"] = t
    pio.templates.default = "ioh"
    st.markdown(CSS, unsafe_allow_html=True)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def head(label, jdl, sub=""):
    html(f'<div class="kepala"><div class="l">{T(label)}</div><div class="j">{T(jdl)}</div>' + (f'<div class="s">{sub}</div>' if sub else "") + "</div>")


def bagian(t, sub=""):
    html(f'<div class="bag">{T(t)}</div>' + (f'<div class="bagsub">{sub}</div>' if sub else ""))


_n = {"i": 0}


def kartu(key):
    """Kartu putih. key harus unik di satu halaman."""
    return st.container(key="k_" + key)


def kpi(col, t, n, d="", arah="", warna=INK):
    """arah: 'r' buruk, 'g' baik, '' netral."""
    col.markdown(f'<div class="kpi" style="border-top-color:{warna}"><div class="t">{T(t)}</div><div class="n">{n}</div><div class="d {arah}">{d}</div></div>', unsafe_allow_html=True)


def catatan(s, c=""):
    html(f'<div class="catatan {c}">{s}</div>')


def didapat():
    return st.expander("Bagaimana Angka Ini Didapat?", icon=":material/function:")


def plot(f, h=340, key=None, **k):
    f.update_layout(height=h)
    return st.plotly_chart(f, width="stretch", config={"displayModeBar": False}, key=key, **k)


def batang(baris, maks):
    """Batang mendatar sederhana. baris: [(nama, nilai teks, [(nilai, warna, teks, warna teks)])]"""
    o = ""
    for nama, teks, seg in baris:
        o += f'<div class="bar"><div class="a"><span>{nama}</span><b>{teks}</b></div><div class="b">' + "".join(
            f'<div style="width:{100 * max(v, 0) / maks:.2f}%;background:{w};color:{tw}">{t}</div>' for v, w, t, tw in seg) + "</div></div>"
    html(o)


def temuan_html(F):
    html("<div>" + "".join(f'<div class="temuan"><div class="n" style="color:{c}">{n}</div><div><b>{T(a)}</b><div class="k">{b}</div></div></div>' for n, a, b, c in F) + "</div>")


def aksi_html(A):
    html("<div>" + "".join(f'<div class="aksi"><div class="no">{i}</div><div><b>{T(a["aksi"])}</b><div class="a">{a["alasan"]}</div></div><div class="w">{a["waktu"]}</div></div>'
                           for i, a in enumerate(A, 1)) + "</div>")
