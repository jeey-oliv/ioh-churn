import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import strategy as S
from core.fmt import kab, num, op, pct, pp, rentang, short
from core.theme import *


def render(B):
    K = B.K[B.K.base > 0]
    n = st.selectbox("Pilih kabupaten/kota", list(K.index), format_func=kab)
    r = K.loc[n]
    if r.ekstra > 0:
        j = f"{kab(n)} perlu {num(r.ekstra)} pelanggan baru di atas laju sekarang"
    else:
        j = f"{kab(n)}: laju sekarang sudah mencukupi target"
    head(f"{r.region}, {str(r.area).title()}", j, f"Klaster: {r.klaster}. Target {rentang(B.hz)}.")
    if r.cek_data:
        catatan(f"Base semua operator di sini berubah {'+' if r.pasar_13mg > 0 else '−'}{pct(abs(r.pasar_13mg), 0)} dalam 3 bulan, jauh berbeda dari rata-rata circle. Pastikan dulu ini kejadian nyata, bukan perubahan data.", "awas")
    c = st.columns(4)
    angka(c[0], "Share", pct(r.share), f"{pp(r.share_delta)} dalam {B.W} minggu", "r" if r.share_delta < 0 else "y")
    angka(c[1], "Target share", pct(r.share_target), f"dari base {short(r.base)}", "y")
    angka(c[2], "Churn per minggu", pct(r.rate, 2), f"rata-rata circle {pct(B.fc.hist.tail(8).mean(), 2)}")
    angka(c[3], "Pelanggan baru dibutuhkan", short(r.g_total), f"laju sekarang {short(r.laju)}")
    L = B.L[B.L.kab == n]
    s = L.pivot_table(index="date", columns="operator", values="base", aggfunc="sum")
    s = s.div(s.sum(axis=1), axis=0) * 100
    a, b = st.columns(2, gap="large")
    with a:
        bagian("Share tiap operator")
        f = go.Figure()
        ioh = s[[x for x in s if x in ("INDOSAT", "HUTCHISON")]].sum(axis=1)
        f.add_scatter(x=s.index, y=ioh, name="IOH", line=dict(color=YEL, width=4))
        for o in s:
            if o not in ("INDOSAT", "HUTCHISON"):
                f.add_scatter(x=s.index, y=s[o], name=op(o), line=dict(color=OPC.get(o, GRAY), width=2))
        f.update_yaxes(ticksuffix="%"); f.update_xaxes(tickformat="%m/%y"); f.update_traces(hovertemplate="%{y:.1f}%")
        plot(f, 320)
    with b:
        bagian("Pelanggan baru dan churn IOH per minggu")
        g = B.P[B.P.kab == n].set_index("date").tail(52)
        f = go.Figure()
        f.add_scatter(x=g.index, y=g.ga, name="Pelanggan baru", line=dict(color=YEL, width=3))
        f.add_scatter(x=g.index, y=g.churn, name="Churn", line=dict(color=RED, width=2.2))
        f.update_xaxes(tickformat="%m/%y"); f.update_yaxes(rangemode="tozero", tickformat=",.0f"); f.update_traces(hovertemplate="%{y:,.0f}")
        plot(f, 320)
    if pd.notna(r.naik) and r.naik_pp >= .2:
        st.markdown(f"Operator yang paling naik di sini adalah **{op(r.naik)}** ({pp(r.naik_pp)} dalam {B.W} minggu).")
    if r.klaster in B.aksi:
        bagian("Yang disarankan", f"Mengikuti strategi klaster {r.klaster}. Sesuaikan dengan kondisi lapangan.")
        aksi_html(B.aksi[r.klaster])
    else:
        catatan("Data kabupaten ini terlalu tipis untuk dikelompokkan, jadi belum ada saran khusus. Pantau dulu pergerakannya.")
