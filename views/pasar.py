import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import narasi as T_
from core.fmt import bulan, op, pct, pp
from core.theme import *

MET = {"Market share": ("base_sh", "Porsi pelanggan tiap operator"), "Pangsa pelanggan baru (SOGA)": ("ga_sh", "Porsi pelanggan baru yang diraih tiap operator"),
       "Pangsa churn": ("churn_sh", "Porsi churn dari tiap operator. Makin kecil makin baik")}


def tren(M, col, brk=None, h=330):
    f = go.Figure()
    for g in ("IOH", "TELKOMSEL", "XLSF"):
        d = M[M.grp == g]
        if len(d):
            f.add_scatter(x=d.month, y=d[col] * 100, name=OPN[g], mode="lines", line=dict(color=OPC[g], width=4 if g == "IOH" else 2.2),
                          hovertemplate="%{y:.2f}%<extra>" + OPN[g] + "</extra>")
    f.update_yaxes(ticksuffix="%"); f.update_xaxes(tickformat="%m/%y"); f.update_layout(hovermode="x unified")
    return f


def render(B):
    p = T_.pasar(B)
    head("Kondisi pasar", T_.judul_pasar(B), f"Posisi {bulan(p['month'])}. XLSmart adalah gabungan XL, AXIS, dan Smartfren.")
    c = st.columns(3)
    angka(c[0], "Market share", pct(p["now"].base_sh, 2), f"{pp(p['d_ms'])} {p['lab']}", "y")
    angka(c[1], "Pangsa pelanggan baru", pct(p["now"].ga_sh, 2), f"{pp(p['d_soga'])} {p['lab']}", "r" if p["d_soga"] < 0 else "y")
    angka(c[2], "Pangsa churn", pct(p["now"].churn_sh, 2), f"{pp(p['d_churn'])} {p['lab']}", "r" if p["d_churn"] > 0 else "y")

    bagian("Pergerakan bulanan")
    m = st.segmented_control("Ukuran", list(MET), default="Market share", label_visibility="collapsed") or "Market share"
    st.caption(MET[m][1])
    plot(tren(B.months, MET[m][0]))

    bagian("Region", "Share IOH per region pada akhir periode.")
    P = B.P
    d1, d0 = P.date.max(), P.date.max() - pd.Timedelta(days=91)
    r = lambda d: (lambda g: g.base / g.mkt_base)(P[P.date == d].groupby("region")[["base", "mkt_base"]].sum())
    R = pd.DataFrame({"now": r(d1), "old": r(d0)}).sort_values("now", ascending=False)
    cc = st.columns(max(len(R), 1))
    for c, (n, x) in zip(cc, R.iterrows()):
        angka(c, n, pct(x.now, 1), f"{pp((x.now - x.old) * 100)} dalam 3 bulan", "r" if x.now < x.old else "y")

    if B.R is not None:
        bagian("Siapa yang naik di tiap klaster", f"Perubahan share per operator dalam {B.W} minggu terakhir, dalam poin.")
        cs = [c for c in B.R.columns if c.startswith("d_")]
        f = go.Figure()
        f.add_bar(y=B.R.nama, x=B.R.ms_delta, name="IOH", orientation="h", marker_color=YEL)
        for c in cs:
            f.add_bar(y=B.R.nama, x=B.R[c], name=op(c[2:]), orientation="h", marker_color=OPC.get(c[2:], GRAY))
        f.update_layout(barmode="group", bargap=.28); f.update_yaxes(autorange="reversed"); f.add_vline(x=0, line_color="#999")
        f.update_traces(hovertemplate="%{x:.2f} poin")
        plot(f, 110 + 72 * len(B.R))
        catatan("Kenaikan share lawan menunjukkan ke mana pasar bergeser. Data ini tidak bisa membuktikan bahwa pelanggan IOH pindah ke operator tersebut.")
