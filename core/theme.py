"""Gaya visual mengikuti template presentasi IOH: garis kuning di kiri, label merah, judul hitam tebal, panel abu muda."""
import os

import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YEL, RED, INK, PANEL, GRAY, LINE = "#FCB813", "#E60012", "#1A1A1A", "#F7F7F7", "#6B6B6B", "#E3E3E3"
BLUE, ORANGE, GREEN = "#2F6DA8", "#F0803C", "#2E7D5B"
OPC = {"IOH": YEL, "TELKOMSEL": RED, "XLSF": BLUE, "XL": BLUE, "SMARTFREN": "#8A5BA6", "INDOSAT": YEL, "HUTCHISON": ORANGE}
OPN = {"IOH": "IOH", "TELKOMSEL": "Telkomsel", "XLSF": "XLSmart"}

CSS = f"""<style>
html, body, .stApp, .stMarkdown, button, input {{font-family:'Indosat','Segoe UI','Helvetica Neue',Arial,sans-serif;}}
.stApp {{border-left:10px solid {YEL};}}
.block-container {{padding:2.6rem 3rem 4rem; max-width:1280px;}}
section[data-testid="stSidebar"] {{background:{PANEL}; border-right:1px solid {LINE};}}
.label {{color:{RED}; font-weight:700; font-size:.86rem;}}
.judul {{font-size:2rem; font-weight:700; line-height:1.2; color:{INK}; max-width:30em; margin:.15rem 0 .4rem;}}
.sub {{color:{GRAY}; font-size:1rem; max-width:62em; margin-bottom:1.3rem;}}
.bag {{font-size:1.18rem; font-weight:700; margin:1.9rem 0 .15rem; color:{INK};}}
.bagsub {{color:{GRAY}; font-size:.92rem; margin-bottom:.5rem; max-width:62em;}}
.angka {{border-top:3px solid {INK}; padding:.55rem 0 .3rem;}}
.angka.y {{border-color:{YEL};}} .angka.r {{border-color:{RED};}}
.angka .n {{font-size:1.75rem; font-weight:700; line-height:1.2; font-variant-numeric:tabular-nums;}}
.angka .t {{font-size:.92rem; font-weight:600;}} .angka .d {{font-size:.86rem; color:{GRAY};}}
.catatan {{background:{PANEL}; padding:.75rem 1rem; font-size:.93rem; margin:.7rem 0; max-width:66em;}}
.catatan.awas {{background:#FDECEC;}} .catatan.yel {{background:#FFF6DC;}}
.aksi {{display:grid; grid-template-columns:7.5rem 1fr; gap:.2rem 1rem; padding:.8rem 0; border-top:1px solid {LINE};}}
.aksi .w {{color:{GRAY}; font-size:.88rem; padding-top:.1rem;}} .aksi b {{font-size:1rem;}}
.aksi .a {{font-size:.93rem; margin-top:.15rem;}} .aksi .u {{font-size:.88rem; color:{GRAY}; margin-top:.15rem;}}
.cek {{font-size:.86rem; padding:.2rem 0; line-height:1.35;}} .cek .no {{color:{GRAY};}}
.pil {{display:inline-block; width:.8rem; height:.8rem; border-radius:2px; margin-right:.45rem; vertical-align:-1px;}}
@media (max-width:700px) {{.block-container {{padding:2.6rem 1rem 3rem;}} .judul {{font-size:1.5rem;}} .aksi {{grid-template-columns:1fr;}}}}
</style>"""


def setup():
    st.set_page_config("IOH Growth Studio", "📶", layout="wide")
    t = go.layout.Template()
    ax = dict(gridcolor="#EDEDED", linecolor="#BDBDBD", zeroline=False, tickfont=dict(color=GRAY), title=dict(font=dict(color=GRAY, size=12)))
    t.layout = go.Layout(font=dict(family="Indosat, Segoe UI, Arial, sans-serif", size=13, color=INK), separators=",.",
                         paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", colorway=[YEL, RED, BLUE, ORANGE, "#8A5BA6", GREEN],
                         xaxis={**ax, "showgrid": False}, yaxis=ax, margin=dict(l=8, r=8, t=34, b=8),
                         legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, title_text=""), hoverlabel=dict(bgcolor="white"))
    pio.templates["ioh"] = t
    pio.templates.default = "ioh"
    st.markdown(CSS, unsafe_allow_html=True)


def html(s):
    st.markdown(s, unsafe_allow_html=True)


def head(label, judul, sub=""):
    html(f'<div class="label">{label}</div><div class="judul">{judul}</div>' + (f'<div class="sub">{sub}</div>' if sub else ""))


def bagian(t, sub=""):
    html(f'<div class="bag">{t}</div>' + (f'<div class="bagsub">{sub}</div>' if sub else ""))


def angka(col, t, n, d="", c=""):
    col.markdown(f'<div class="angka {c}"><div class="t">{t}</div><div class="n">{n}</div><div class="d">{d}</div></div>', unsafe_allow_html=True)


def catatan(s, c=""):
    html(f'<div class="catatan {c}">{s}</div>')


def plot(f, h=340, key=None):
    f.update_layout(height=h)
    st.plotly_chart(f, width="stretch", config={"displayModeBar": False}, key=key)


def aksi_html(A):
    for a in A:
        html(f'<div class="aksi"><div class="w">{a["waktu"]}</div><div><b>{a["aksi"]}</b><div class="a">{a["alasan"]}</div>'
             f'<div class="u">Ukur dengan: {a["ukur"]}</div></div></div>')
