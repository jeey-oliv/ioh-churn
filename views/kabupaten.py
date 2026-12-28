import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import kompetitor as KP
from core.fmt import kab, num, op, pct, pp, rentang, short
from core.theme import *


def render(B):
    K = B.K[B.K.base > 0]; S = st.session_state
    n = K.status.value_counts()
    a, b, c = st.columns([1, 1, 1.7], vertical_alignment="bottom")
    rg = a.selectbox("Region", ["Semua Region"] + sorted(K.region.unique()))
    st_ = b.selectbox("Status", ["Semua Status"] + [s for s in STATUS if s in n.index])
    Q = K if rg == "Semua Region" else K[K.region == rg]
    if st_ != "Semua Status": Q = Q[Q.status == st_]
    if Q.empty: st.info("Tidak ada kabupaten dengan pilihan ini."); return
    k = c.selectbox("Kabupaten/Kota", list(Q.index), format_func=lambda i: f"{kab(i)} ({K.status[i]})")
    r = K.loc[k]; w = STATUS[r.status]; circ = float(B.fc.hist.tail(8).mean())
    html(f'<div style="display:grid;grid-template-columns:minmax(9rem,13rem) 1fr;margin:.3rem 0"><div style="background:{w};color:{INK if r.status == "Waspada" else "#fff"};padding:1.2rem 1.3rem;display:flex;flex-direction:column;justify-content:center">'
         f'<div style="font-size:.9rem;font-weight:600">Status</div><div style="font-size:2rem;font-weight:700;line-height:1.1">{r.status}</div></div>'
         f'<div style="background:{INK};color:#fff;padding:1.2rem 1.6rem"><div style="color:{YEL};font-weight:700;font-size:.92rem">{kab(k)}, {r.region}</div><div style="font-size:1.6rem;font-weight:700;line-height:1.25">{T(r.isu)}</div>'
         f'<div style="color:#CFCFCF;font-size:.95rem;margin-top:.25rem">Klaster {r.klaster}. ' + (f"Butuh {num(r.ekstra)} pelanggan baru tambahan untuk {rentang(B.hz)}." if r.ekstra > 0 else "Laju pelanggan baru sudah mencukupi target.") + "</div></div></div>")
    if r.cek_data: catatan("<b>Cek data dulu.</b> Pelanggan semua operator di sini berubah tidak wajar dalam 3 bulan terakhir.", "awas")
    reg = K[K.region == r.region]; rk = int((reg.share > r.share).sum()) + 1
    c = st.columns(4)
    kpi(c[0], "Share IOH", pct(r.share), f"Peringkat {rk} dari {len(reg)} di {r.region}", "", YEL)
    kpi(c[1], f"Perubahan {B.W} minggu", pp(r.share_delta), "Naik" if r.share_delta > 0 else "Turun", "g" if r.share_delta >= 0 else "r", GREEN if r.share_delta >= 0 else RED)
    kpi(c[2], "Churn per minggu", pct(r.rate, 2), f"{num(abs(r.rate / circ - 1) * 100)}% {'di atas' if r.rate > circ else 'di bawah'} rata-rata", "r" if r.rate > circ * 1.15 else "", RED if r.rate > circ * 1.15 else INK)
    kpi(c[3], "Kekurangan pelanggan baru", num(max(r.ekstra, 0)), f"Target share {pct(r.share_target)}", "", INK)
    st.write("")
    L = B.L[B.L.kab == k]
    s = L.assign(g=L.operator.map(lambda o: "IOH" if o in ("INDOSAT", "HUTCHISON") else o)).pivot_table(index="date", columns="g", values="base", aggfunc="sum")
    s = s.div(s.sum(axis=1), axis=0) * 100
    a, b = st.columns([1.5, 1], gap="medium")
    with a, kartu("share"):
        bagian("IOH dan Lawan yang Paling Naik")
        f = go.Figure(); s2 = s.tail(B.W)
        lw = r.naik if pd.notna(r.naik) and r.naik in s2 else None
        for o in s2:
            on = o in ("IOH", lw)
            f.add_scatter(x=s2.index, y=s2[o], name="IOH" if o == "IOH" else op(o), mode="lines", line=dict(color=OPC.get(o, GRAY) if on else "#CFCFCF", width=4.5 if o == "IOH" else 3 if on else 1.6), hovertemplate="%{y:.1f}%")
            f.add_annotation(x=s2.index[-1], y=s2[o].iloc[-1], text=f"<b>{'IOH' if o == 'IOH' else op(o)}</b>", showarrow=False, xanchor="left", xshift=6, font=dict(color=("#9A6B00" if o == "IOH" else OPC.get(o, GRAY)) if on else "#999", size=12))
        f.update_yaxes(ticksuffix="%"); f.update_xaxes(tickformat="%m/%y"); f.update_layout(showlegend=False, margin=dict(r=82, t=8)); plot(f, 300)
    with b, kartu("gauge"):
        bagian("Pelanggan Baru dan Churn", "Rata-rata per minggu, 8 minggu terakhir.")
        g = B.P[B.P.kab == k].tail(8)[["ga", "churn"]].mean(); m = max(g.max(), 1)
        batang([("Pelanggan Baru Masuk", num(g.ga), [(g.ga, YEL, "", INK)]), ("Pelanggan Pergi", num(g.churn), [(g.churn, RED, "", "#fff")])], m)
        d = g.ga - g.churn
        html(f'<div style="font-size:1.35rem;font-weight:700;color:{GREEN if d >= 0 else RED};margin-top:.5rem">{"+" if d >= 0 else "−"}{num(abs(d))} Pelanggan per Minggu</div>')
    st.write("")
    a, b = st.columns([1.5, 1], gap="medium")
    with a, kartu("aksi"):
        bagian("Yang Disarankan")
        if r.klaster in B.aksi: aksi_html(B.aksi[r.klaster][:3])
        else: st.write("Data wilayah ini terlalu tipis untuk dikelompokkan. Pantau dulu pergerakannya.")
    with b, kartu("lapangan"):
        bagian("Temuan Kompetitor di Sini")
        g = B.gerak[B.gerak.lokasi == k].head(3)
        for _, x in g.iterrows():
            if p := KP.path_foto(x.foto): st.image(p, width="stretch")
            html(f'<div class="gerak" style="border-color:{OPC.get(x.operator, GRAY)}"><b>{x.caption_en or x.judul}</b><div class="k">{KP.nama(x.merek)}, {x.tanggal:%d/%m/%Y}</div></div>')
        if g.empty: st.write("Belum ada temuan lapangan di wilayah ini.")
        st.button("Tambah Temuan", on_click=lambda: S.update(pindah="Kompetitor"), icon=":material/add_a_photo:")
    st.write("")
    with didapat():
        st.markdown(f"""- **Kritis:** share turun 1 poin atau lebih dalam {B.W} minggu, atau churn dua kali rata-rata circle.
- **Waspada:** share turun 0,3 poin, churn 15% di atas rata-rata, atau pelanggan baru perlu naik 50%.
- **Aman:** tidak memenuhi keduanya.
- **Target share** dibagi dari target circle menurut ukuran pasar dan klaster. Saran mengikuti strategi klaster, jadi sesuaikan dengan kondisi lapangan.""")
