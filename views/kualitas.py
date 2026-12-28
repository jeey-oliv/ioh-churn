import os

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core.fmt import bulan, num, pct, short
from core.theme import *


def render(B):
    q = B.q; r = q.get("rgu_stat", {}).get(("RGU90D", "Circle Java")); n = q.get("baru")
    if not r and not n:
        head("Kualitas Pelanggan", "Data RGU belum diunggah", "Menu lain tetap berjalan normal. Tambahkan file RGU di Beranda untuk membuka analisis ini.")
        with kartu("kosong"):
            bagian("Cara Mengaktifkan"); st.write("Unduh template, isi angka dari Power BI, lalu unggah bersama file market share.")
            st.download_button("Unduh Template RGU", open(os.path.join(HERE, "template", "template_rgu.xlsx"), "rb").read(), "template_rgu.xlsx", icon=":material/download:")
    elif r:
        jt = r["peak"] - r["now"]
        head("Kualitas Pelanggan", f"{short(jt)} pelanggan aktif hilang sejak {bulan(r['peak_month'])}" if r["from_peak"] < -.005 else "Pelanggan aktif berada di titik tertinggi",
             "Pelanggan aktif (RGU90D) adalah yang masih menghasilkan pendapatan dalam 90 hari terakhir.")
        z = q["rgu"]; z = z[(z.metric == "RGU90D") & (z.area == "Circle Java")].set_index("month").value.sort_index() / 1e6
        a, b = st.columns([1, 2.1], gap="medium")
        with a:
            html(f'<div style="background:{RED if r["from_peak"] < -.005 else GREEN};color:#fff;padding:1.5rem 1.5rem;height:100%"><div style="font-weight:600">Pelanggan Aktif Sekarang</div><div style="font-size:2.6rem;font-weight:700;line-height:1.15">{short(r["now"])}</div>'
                 f'<div style="font-size:3.4rem;font-weight:700;line-height:1.1;margin-top:1rem">{"−" + num(-r["from_peak"] * 100) + "%" if r["from_peak"] < 0 else "Puncak"}</div><div>dari puncak {short(r["peak"])}</div></div>')
        with b, kartu("rgu"):
            bagian("Perjalanan Pelanggan Aktif", "Juta pelanggan.")
            f = go.Figure(go.Scatter(x=z.index, y=z, mode="lines", line=dict(color=YEL, width=5), fill="tozeroy", fillcolor="rgba(252,184,19,.18)", hovertemplate="%{y:.2f} juta<extra></extra>"))
            dr = z.diff(3).idxmin() if len(z) > 4 else None
            f.add_scatter(x=[r["peak_month"], z.index[-1]], y=[z.max(), z.iloc[-1]], mode="markers", marker=dict(size=13, color=[INK, RED]), hoverinfo="skip")
            f.add_annotation(x=r["peak_month"], y=z.max(), text=f"<b>Puncak {num(z.max(), 1)}</b>", showarrow=False, yshift=20)
            f.add_annotation(x=z.index[-1], y=z.iloc[-1], text=f"<b>{num(z.iloc[-1], 1)}</b>", showarrow=False, yshift=20, font=dict(color=RED))
            if dr is not None and z.diff(3)[dr] < 0:
                f.add_vrect(x0=dr - pd.DateOffset(months=3), x1=dr, fillcolor=RED, opacity=.09, line_width=0)
                f.add_annotation(x=dr - pd.DateOffset(days=45), y=z.min() - (z.max() - z.min()) * .28, text=f"Turun Tercepat<br><b>−{num(-z.diff(3)[dr], 1)} juta</b>", showarrow=False, font=dict(color=RED, size=12))
            f.update_layout(showlegend=False, margin=dict(t=14)); f.update_yaxes(range=[z.min() - (z.max() - z.min()) * .5, z.max() + (z.max() - z.min()) * .25]); f.update_xaxes(tickformat="%m/%y")
            plot(f, 300)
    else:
        head("Kualitas Pelanggan", "Pelanggan baru makin jarang membeli paket" if n["from_peak"] < -.05 else "Pembelian paket pelanggan baru terjaga")
    if n:
        st.write("")
        a, b = st.columns([1.5, 1], gap="medium")
        t = q["tenure"]; s = t[t.label.str.upper().str.replace(" ", "") == "0-1M"].groupby("month").value.sum()
        with a, kartu("paket"):
            bagian("Pembelian Paket oleh Pelanggan Baru", "Pelanggan berumur 0–1 bulan.")
            f = go.Figure(go.Bar(x=[bulan(i, False) for i in s.index], y=s.values, marker_color=[INK if v == s.max() else RED if i == len(s) - 1 else YEL for i, v in enumerate(s)], text=[short(v) for v in s], textposition="outside", hoverinfo="skip"))
            f.update_yaxes(visible=False, range=[0, s.max() * 1.15]); f.update_layout(margin=dict(t=8), bargap=.25); plot(f, 280)
        with b, kartu("banding"):
            bagian("Masalahnya di Pelanggan Baru" if n["from_peak"] < q["lama"]["from_peak"] - .1 else "Baru dan Lama", "Penurunan dari puncaknya.")
            batang([("Pelanggan Baru", f"−{num(-n['from_peak'] * 100)}%", [(-n["from_peak"], RED, "", "#fff")]), ("Pelanggan Lama", f"−{num(-q['lama']['from_peak'] * 100)}%", [(-q["lama"]["from_peak"], "#9A9A9A", "", "#fff")])], 1)
            html(f"<div class='catatan yel' style='margin-top:.8rem'><b>Artinya buat Bisnis</b><br>{'Menambah pelanggan saja tidak cukup. Pastikan mereka membeli paket kedua.' if n['from_peak'] < -.4 else 'Pelanggan baru masih cukup aktif membeli paket.'}</div>")
    if r:
        st.write(""); R = {a: x for (m, a), x in q["rgu_stat"].items() if m == "RGU90D" and a != "Circle Java"}
        for c, (a, x) in zip(st.columns(max(len(R), 1)), sorted(R.items(), key=lambda t: t[1]["from_peak"])):
            kpi(c, f"{a}", short(x["now"]), f"−{num(-x['from_peak'] * 100, 1)}% dari puncak", "r", RED if x["from_peak"] <= -.1 else YEL)
    if "bulanan" in q:
        st.write(""); m = q["bulanan"]; it = [(k, v) for k, v in (("Revenue", "Pendapatan"), ("VLR", "Pelanggan di Jaringan (VLR)"), ("Pack purchase", "Pembelian Paket")) if k in m]
        for c, (k, v) in zip(st.columns(len(it)), it):
            s = m[k].dropna(); y = s.index[-1] - pd.DateOffset(years=1); g = s.iloc[-1] / s[y] - 1 if y in s.index else None
            kpi(c, v, ("Rp" if k == "Revenue" else "") + short(s.iloc[-1]), f"{'+' if g > 0 else '−'}{pct(abs(g))} dari tahun lalu" if g is not None else bulan(s.index[-1]), "" if g is None else "r" if g < 0 else "g", INK)
    st.write("")
    with didapat():
        st.markdown("""- **RGU90D** dan **pembelian paket** berasal dari Power BI, sedangkan market share dari data Facebook. Cara hitungnya berbeda, jadi arahnya boleh dibandingkan tapi angkanya tidak dijumlahkan.
- **Dari puncak** membandingkan bulan terakhir dengan bulan tertinggi yang ada di data.
- Turunnya pembelian paket pelanggan baru bisa berarti mereka lebih cepat pasif, atau jumlah pelanggan barunya sendiri berkurang.""")
        if "atl" in q:
            a = q["atl"].groupby(["month", "label"]).value.sum().unstack()
            if {"ATL", "BTL"} <= set(a): sh = a.BTL / a.sum(axis=1); st.write(f"Porsi pembelian lewat BTL: {pct(sh.iloc[-1])} ({bulan(sh.index[-1])}), sebelumnya {pct(sh.iloc[0])} ({bulan(sh.index[0])}).")
        if "rgu" in q:
            x = q["rgu"].pivot_table(index=["metric", "area"], columns="month", values="value"); x.columns = [bulan(c) for c in x.columns]
            st.dataframe(x.iloc[:, -13:].reset_index().rename(columns={"metric": "Metrik", "area": "Area"}), hide_index=True, width="stretch")
