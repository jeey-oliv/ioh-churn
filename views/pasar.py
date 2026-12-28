import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import narasi as T_
from core.fmt import bulan, op, pct, pp
from core.theme import *

MET = {"Market Share": "base_sh", "Pelanggan Baru": "ga_sh", "Churn": "churn_sh"}
ARTI = {"Market Share": "Dari semua pelanggan seluler, berapa persen milik tiap operator.", "Pelanggan Baru": "Dari semua pelanggan baru, berapa persen memilih tiap operator (SOGA).",
        "Churn": "Dari semua pelanggan yang pergi, berapa persen dari tiap operator. Makin kecil makin baik."}


def tren(M, col):
    f = go.Figure()
    for g in ("TELKOMSEL", "XLSF", "IOH"):
        d = M[M.grp == g]
        if len(d):
            f.add_scatter(x=d.month, y=d[col] * 100, name=OPN[g], mode="lines", line=dict(color=OPC[g], width=4.5 if g == "IOH" else 2.2), hovertemplate="%{y:.2f}%")
            f.add_annotation(x=d.month.iloc[-1], y=d[col].iloc[-1] * 100, text=f"<b>{pct(d[col].iloc[-1])}</b>", showarrow=False, xanchor="left", xshift=6, font=dict(color="#9A6B00" if g == "IOH" else OPC[g]))
    f.update_yaxes(ticksuffix="%"); f.update_xaxes(tickformat="%m/%y"); f.update_layout(hovermode="x unified", margin=dict(r=52))
    return f


def render(B):
    p = T_.pasar(B)
    head("Kondisi Pasar", T_.judul_pasar(B), f"Posisi {bulan(p['month'])}, {p['lab']}. XLSmart adalah gabungan XL, AXIS, dan Smartfren.")
    c = st.columns(3)
    kpi(c[0], "Market share", pct(p["now"].base_sh, 2), pp(p["d_ms"]), "g" if p["d_ms"] >= 0 else "r", YEL)
    kpi(c[1], "Pangsa pelanggan baru", pct(p["now"].ga_sh, 2), pp(p["d_soga"]), "g" if p["d_soga"] >= 0 else "r", GREEN if p["d_soga"] >= 0 else RED)
    kpi(c[2], "Pangsa churn", pct(p["now"].churn_sh, 2), pp(p["d_churn"]), "r" if p["d_churn"] > 0 else "g", RED if p["d_churn"] > 0 else GREEN)
    st.write("")
    with kartu("tren"):
        a, b = st.columns([1.4, 1], vertical_alignment="center")
        with a: bagian("Pergerakan Tiap Bulan")
        m = b.segmented_control("Ukuran", list(MET), default="Market Share", label_visibility="collapsed") or "Market Share"
        st.caption(ARTI[m]); plot(tren(B.months, MET[m]), 340)
    st.write("")
    a, b = st.columns([1, 1.5], gap="medium")
    with a, kartu("region"):
        bagian("Share IOH per Region", "Batang: sekarang. Angka kecil: perubahan 3 bulan.")
        P = B.P; d1 = P.date.max(); d0 = d1 - pd.Timedelta(days=91)
        r = lambda d: (lambda g: g.base / g.mkt_base)(P[P.date == d].groupby("region")[["base", "mkt_base"]].sum())
        R = pd.DataFrame({"now": r(d1), "old": r(d0)}).sort_values("now", ascending=False)
        for n, x in R.iterrows():
            d = (x.now - x.old) * 100
            batang([(f"{n} <span style='color:{GREEN if d >= 0 else RED};font-size:.86rem;font-weight:600'>{pp(d) if pd.notna(d) else ''}</span>", pct(x.now), [(x.now, YEL, "", INK)])], .6)
    with b, kartu("lawan"):
        bagian("Siapa yang Naik di Tiap Klaster", f"Perubahan share dalam {B.W} minggu, dalam poin.")
        if B.R is not None:
            cs = [c for c in B.R.columns if c.startswith("d_")]; O = B.R
            z = [[r.ms_delta] + [r[c] for c in cs] for _, r in O.iterrows()]
            f = go.Figure(go.Heatmap(z=z, x=["IOH"] + [op(c[2:]) for c in cs], y=list(O.nama), colorscale=[[0, "#E8555F"], [.5, "#FFFFFF"], [1, "#4FA37E"]], zmid=0, showscale=False, xgap=4, ygap=4,
                                     text=[[pp(v, 1).replace(" poin", "") for v in r] for r in z], texttemplate="<b>%{text}</b>", hovertemplate="%{y}, %{x}: %{text} poin<extra></extra>"))
            f.update_yaxes(autorange="reversed", showgrid=False); f.update_xaxes(side="top"); f.update_layout(margin=dict(t=30))
            plot(f, 300)
            st.caption("Hijau berarti naik, merah berarti turun.")
        else: st.write("Klaster belum terbentuk karena data kabupaten terlalu sedikit.")
    st.write("")
    with didapat():
        st.markdown(f"""- **Market share** = pelanggan IOH ÷ pelanggan semua operator, diambil dari minggu terakhir tiap bulan.
- **Pangsa pelanggan baru (SOGA)** dan **pangsa churn** = jumlah IOH ÷ jumlah semua operator, dijumlahkan sebulan.
- **Poin** adalah selisih dua persentase. Dari 34% ke 35% berarti naik 1 poin.
- Naiknya share lawan tidak membuktikan bahwa pelanggan IOH pindah ke sana.""")
