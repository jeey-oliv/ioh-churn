import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import kompetitor as KP
from core.fmt import kab, num, op, pct, pp, short
from core.theme import *


def render(B):
    if B.R is None:
        head("Klaster & Strategi", "Klaster belum bisa dibentuk", "Butuh minimal 20 kabupaten dengan data yang cukup."); return
    R = B.R; w = R.sort_values("ms_delta").iloc[0]
    head("Klaster & Strategi", f"Prioritas utama: klaster {w.nama}" if w.ms_delta <= -.3 else f"{len(R)} jenis wilayah, {len(R)} strategi berbeda",
         "Kabupaten yang kondisinya mirip dikelompokkan, supaya strateginya tidak disamaratakan.")
    if st.session_state.get("kl") not in list(R.nama): st.session_state["kl"] = w.nama
    c = st.columns(len(R))
    for x, (_, r) in zip(c, R.iterrows()):
        x.markdown(f'<div class="kpi" style="border-top-color:{r.warna}"><div class="n" style="font-size:1.05rem;min-height:2.6rem">{r.nama}</div><div class="d">{int(r.n_kab)} kabupaten</div><div class="d {"r" if r.ms_delta < -.1 else "g" if r.ms_delta > .1 else ""}">Share {pp(r.ms_delta)}</div></div>', unsafe_allow_html=True)
    st.write("")
    n = st.segmented_control("Pilih Klaster", list(R.nama), key="kl") or w.nama
    r = R[R.nama == n].iloc[0]; kabs = B.out.index[B.out.nama == n]
    a, b = st.columns([1.5, 1], gap="medium")
    with a, kartu("aksi"):
        html(f'<span class="chip" style="background:{r.warna};color:{INK if r.warna in (YEL, ORANGE) else "#fff"}">{r.nama}</span>')
        bagian(r.tujuan.rstrip(".")); aksi_html(B.aksi[n])
    with b, kartu("kondisi"):
        bagian("Kondisinya"); ch = B.info["circle"]["churn"]
        temuan_html([(pct(r.ms), "Share IOH", f"{pp(r.ms_delta)} dalam {B.W} minggu", RED if r.ms_delta < -.1 else GREEN),
                     (pct(r.churn, 2), "Churn per Minggu", f"Rata-rata circle {pct(ch, 2)}", RED if r.churn > ch * 1.15 else INK),
                     (pct(r.soga), "Pangsa Pelanggan Baru", "Lebih rendah dari share" if r.soga < r.ms else "Lebih tinggi dari share", RED if r.soga < r.ms else GREEN),
                     (op(r.lawan), "Lawan Utama", f"Share {pp(r['d_' + r.lawan])}", INK)])
    st.write("")
    a, b = st.columns([1, 1], gap="medium")
    with a, kartu("gerak"):
        bagian(f"Yang Sedang Dilakukan {op(r.lawan)}")
        g = KP.relevan(B.gerak, r.lawan, kabs, 4)
        for _, x in g.iterrows():
            html(f'<div class="gerak" style="border-color:{OPC.get(x.operator, GRAY)}"><b>{x.judul or x.caption_en}</b><div class="k">{KP.nama(x.merek)}, {x.jenis}, {x.tanggal:%d/%m/%Y}</div></div>')
        if g.empty: st.write("Belum ada temuan. Tambahkan lewat menu Kompetitor.")
        else: st.caption("Terjadi pada waktu yang sama, tapi belum tentu penyebab turunnya share.")
    with b, kartu("wilayah"):
        kk = B.K[B.K.klaster == n]; kk = kk[kk.ekstra > 0].head(8)
        bagian("Mulai dari Wilayah Ini", "Tambahan pelanggan baru yang dibutuhkan.")
        if len(kk):
            for k, z in kk.iterrows(): pass
            f = go.Figure(go.Bar(y=[kab(k) for k in kk.index][::-1], x=kk.ekstra[::-1], orientation="h", marker_color=r.warna, text=[num(v) for v in kk.ekstra[::-1]], textposition="outside", hoverinfo="skip", cliponaxis=False))
            f.update_xaxes(visible=False, range=[0, kk.ekstra.max() * 1.22]); f.update_layout(margin=dict(t=4), bargap=.3); plot(f, 40 + 32 * len(kk))
        else: st.write("Laju sekarang sudah mencukupi di semua wilayah klaster ini.")
    st.write("")
    with didapat():
        st.markdown(f"Kabupaten dikelompokkan dengan **K-Means** berdasarkan ukuran base, share, perubahan share, churn, tren churn, serta selisih pelanggan baru dan churn. {B.info['n']} kabupaten ikut dikelompokkan. Tiap titik di bawah adalah satu kabupaten.")
        f = go.Figure()
        for _, q in R.iterrows():
            d = B.out[B.out.nama == q.nama]
            f.add_scatter(x=d.ms * 100, y=d.churn_rate * 100, mode="markers", name=q.nama, text=[kab(i) for i in d.index], marker=dict(size=(d.base_last ** .5 / 28).clip(6, 46), color=q.warna, opacity=.8, line=dict(color="white", width=1)),
                          hovertemplate="%{text}<br>Share %{x:.1f}%<br>Churn %{y:.2f}%<extra></extra>")
        f.update_xaxes(title="Share IOH", ticksuffix="%", showgrid=True); f.update_yaxes(title="Churn per Minggu", ticksuffix="%", type="log", tickvals=[1, 1.5, 2, 3, 4, 6, 8]); f.update_layout(legend=dict(itemsizing="constant"))
        plot(f, 400)
        t = pd.DataFrame({"Klaster": R.nama, "Kabupaten": R.n_kab, "Porsi Base": R.share_base.map(lambda x: pct(x, 0)), "Share": R.ms.map(pct), "Perubahan Share": R.ms_delta.map(pp), "Churn per Minggu": R.churn.map(lambda x: pct(x, 2)), "SOGA": R.soga.map(pct),
                          "Kekurangan": R.ekstra.map(lambda x: short(x) if x > 0 else "Sudah Cukup")})
        st.dataframe(t, width="stretch", hide_index=True)
        st.write("**Aksi** dipilih dari aturan. Misalnya, churn 15% di atas rata-rata memunculkan aksi perpanjangan, dan share yang turun memunculkan tanggapan terhadap strategi lawan. Uji dulu di beberapa kabupaten sebelum diperluas.")
        st.write("**Bobot pertumbuhan** menentukan klaster mana yang menanggung kenaikan share lebih besar.")
        e = st.data_editor(pd.DataFrame({"Klaster": R.nama, "Bobot": [(st.session_state.get("bobot") or {}).get(a, b) for a, b in zip(R.nama, R.bobot)]}), hide_index=True, disabled=["Klaster"],
                           column_config={"Bobot": st.column_config.NumberColumn(min_value=0.0, max_value=3.0, step=.1)})
        a, b, _ = st.columns([1, 1.2, 3])
        if a.button("Terapkan Bobot"): st.session_state["bobot"] = dict(zip(e.Klaster, e.Bobot.fillna(0).astype(float))); st.rerun()
        if b.button("Kembalikan Bawaan"): st.session_state.pop("bobot", None); st.rerun()
