import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.fmt import bulan, pct, short
from core.theme import *


def garis(s, h=300, nama=None, warna=YEL):
    s = s / 1e6
    f = go.Figure(go.Scatter(x=s.index, y=s.values, line=dict(color=warna, width=3.5), name=nama, hovertemplate="%{y:.2f} juta<extra></extra>"))
    f.update_xaxes(tickformat="%m/%y"); f.update_yaxes(ticksuffix=" juta")
    return f


def render(B):
    q = B.q
    tpl = os.path.join(HERE, "template", "template_rgu.xlsx")
    r = q.get("rgu_stat", {}).get(("RGU90D", "Circle Java"))
    if r:
        j = f"Pelanggan aktif {'turun' if r['from_peak'] < -.005 else 'berada di puncak'}" + (f" {pct(-r['from_peak'], 0)} dari puncaknya" if r["from_peak"] < -.005 else "")
        head("Kualitas pelanggan", j, "RGU90D adalah pelanggan yang menghasilkan pendapatan dalam 90 hari terakhir. Cara hitungnya beda dari base market share, jadi bandingkan arahnya, jangan dijumlahkan.")
    else:
        head("Kualitas pelanggan", "Data RGU belum diunggah", "Bagian ini dilewati, dan halaman lain tetap berjalan normal. Untuk mengaktifkannya, isi template di bawah dengan angka dari Power BI lalu unggah bersama file market share.")
        if os.path.exists(tpl):
            st.download_button("Unduh template RGU", open(tpl, "rb").read(), "template_rgu.xlsx")
    if "rgu" in q:
        R = q["rgu"]
        for m in ("RGU90D", "RGU30D"):
            S = {a: x for (k, a), x in q["rgu_stat"].items() if k == m}
            if not S: continue
            bagian(m)
            cc = st.columns(len(S))
            for c, a in zip(cc, sorted(S, key=lambda a: a != "Circle Java")):
                x = S[a]
                angka(c, a, short(x["now"]), (f"{'+' if x['yoy'] > 0 else '−'}{pct(abs(x['yoy']))} dari tahun lalu" if "yoy" in x else f"{pct(x['from_peak'])} dari puncak"), "r" if x.get("yoy", x["from_peak"]) < 0 else "y")
            if m == "RGU90D":
                a, b = st.columns(2, gap="large")
                with a:
                    st.markdown("**RGU90D Circle Java**")
                    plot(garis(R[(R.metric == m) & (R.area == "Circle Java")].set_index("month").value), 290)
                with b:
                    st.markdown("**RGU90D dan base market share, awal = 100**")
                    x = R[(R.metric == m) & (R.area == "Circle Java")].set_index("month").value.sort_index()
                    y = B.months[B.months.grp == "IOH"].set_index("month").base
                    ix = x.index.intersection(y.index)
                    if len(ix) > 2:
                        f = go.Figure()
                        f.add_scatter(x=ix, y=x[ix] / x[ix[0]] * 100, name="RGU90D", line=dict(color=YEL, width=3.5))
                        f.add_scatter(x=ix, y=y[ix] / y[ix[0]] * 100, name="Base market share", line=dict(color=INK, width=2.2))
                        f.update_xaxes(tickformat="%m/%y"); f.update_traces(hovertemplate="%{y:.1f}")
                        plot(f, 290)
                if B.brk:
                    st.caption(f"Lompatan base pada {bulan(B.brk['date'])} terjadi serentak di semua operator, jadi kemungkinan besar perubahan hitungan data.")
    if "baru" in q:
        n, o = q["baru"], q["lama"]
        bagian("Pembelian paket oleh pelanggan baru", "Pelanggan berumur 0–1 bulan dibanding pelanggan yang lebih lama.")
        t = q["tenure"]
        lab = t.label.str.upper().str.replace(" ", "")
        s = t[lab == "0-1M"].groupby("month").value.sum()
        c = st.columns([1, 2], gap="large")
        with c[0]:
            angka(st, "Pelanggan baru (0–1 bulan)", short(n["now"]), f"{pct(-n['from_peak'], 0)} di bawah puncak {bulan(n['peak_month'])}", "r")
            angka(st, "Pelanggan lebih lama", short(o["now"]), f"{pct(-o['from_peak'], 0)} di bawah puncak {bulan(o['peak_month'])}")
        with c[1]:
            f = go.Figure(go.Bar(x=[bulan(i) for i in s.index], y=s.values, marker_color=YEL, text=[short(v) for v in s.values], textposition="outside", hoverinfo="skip"))
            f.update_yaxes(visible=False, range=[0, s.max() * 1.15]); plot(f, 280)
        st.caption("Penurunan bisa berarti pelanggan baru lebih cepat pasif, atau jumlah pelanggan barunya sendiri yang berkurang. Bandingkan dengan GrossAdd di Power BI.")
    if "atl" in q:
        a = q["atl"].groupby(["month", "label"]).value.sum().unstack()
        if {"ATL", "BTL"} <= set(a):
            sh = a.BTL / a.sum(axis=1)
            st.markdown(f"Porsi pembelian paket lewat BTL: **{pct(sh.iloc[-1])}** ({bulan(sh.index[-1])}), sebelumnya {pct(sh.iloc[0])} ({bulan(sh.index[0])}).")
    if "bulanan" in q:
        m = q["bulanan"]
        bagian("Pendapatan dan pemakaian", "Dari sheet bulanan di file market share.")
        it = [(k, v) for k, v in (("Revenue", "Pendapatan"), ("VLR", "VLR"), ("Pack purchase", "Pembelian paket")) if k in m]
        cc = st.columns(len(it) + ("arpu" in q))
        for c, (k, v) in zip(cc, it):
            s = m[k].dropna()
            y = s.index[-1] - pd.DateOffset(years=1)
            g = s.iloc[-1] / s[y] - 1 if y in s.index else None
            angka(c, v, ("Rp" if k == "Revenue" else "") + short(s.iloc[-1]), f"{'+' if g > 0 else '−'}{pct(abs(g))} dari tahun lalu" if g is not None else bulan(s.index[-1]), "" if g is None else "r" if g < 0 else "y")
        if "arpu" in q:
            angka(cc[-1], "Pendapatan per VLR", "Rp" + short(q["arpu"].iloc[-1]), "perkiraan, bukan ARPU resmi")
