import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import narasi as T_
from core.fmt import bulan, kab, num, pct, pp, rentang, short
from core.theme import *


def fan(fc, nama, warna):
    h = fc.hist.tail(52) * 100
    m = fc.mean * 100
    f = go.Figure()
    f.add_scatter(x=h.index, y=h, name="Kenyataan", mode="lines", line=dict(color=INK, width=2.2))
    f.add_scatter(x=list(m.index) + list(m.index[::-1]), y=list(m * (1 + fc.err80)) + list((m * (1 - fc.err80))[::-1]), fill="toself",
                  fillcolor="rgba(252,184,19,.28)", line=dict(width=0), name="Kisaran 80%", hoverinfo="skip")
    f.add_scatter(x=m.index, y=m, name="Prediksi", mode="lines", line=dict(color=warna, width=3.5))
    f.update_yaxes(ticksuffix="%", title="per minggu"); f.update_xaxes(tickformat="%m/%y")
    f.update_traces(hovertemplate="%{y:.2f}%", selector=dict(mode="lines"))
    return f


def jembatan(T):
    n = ["Menutup churn", "Menjaga share", f"Menaikkan share {num((T['share_target'] - T['share']) * 100, 1)} poin", "Total dibutuhkan", "Laju sekarang", "Usaha ekstra"]
    v = [T["churn"], T["jaga"], T["naik"], T["total"], -T["laju"], T["ekstra"]]
    f = go.Figure(go.Waterfall(x=n, y=v, measure=["relative"] * 3 + ["total", "relative", "total"], text=[short(abs(x)) for x in v], textposition="outside",
                               connector=dict(line=dict(color="#BBB")), increasing=dict(marker_color=YEL), decreasing=dict(marker_color="#BDBDBD"),
                               totals=dict(marker_color=INK), hoverinfo="x+text"))
    f.update_yaxes(visible=False, range=[0, T["total"] * 1.15])
    return f


def render(B):
    T, X = B.T, B.fc
    head("Forecast dan target", T_.utama(B), f"Periode {rentang(B.hz)} ({T['n']} minggu). Geser target share di panel kiri untuk melihat skenario lain.")
    bagian("Dari mana angkanya", "Dibaca dari kiri: kebutuhan dijumlahkan, lalu dikurangi pelanggan baru yang diperkirakan masuk pada laju sekarang.")
    plot(jembatan(T), 370)
    st.markdown(f"Usaha ekstra diperkirakan antara **{short(T['ekstra_lo'])}** dan **{short(T['ekstra_hi'])}**. Kisarannya lebar karena angka ini selisih dua angka besar. "
                f"Tanpa perubahan apa pun, share diperkirakan menjadi **{pct(T['share_tanpa_aksi'], 2)}** pada {bulan(B.hz[-1])}.")
    M = B.M
    d = pd.DataFrame({"Bulan": [bulan(i) for i in M.index], "Minggu": M.minggu.values, "Target share": [pct(x, 2) for x in M.share_target],
                      "Pelanggan baru dibutuhkan": [num(x) for x in M.total], "Untuk menutup churn": [num(x) for x in M.churn],
                      "Laju sekarang": [num(x) for x in M.laju], "Usaha ekstra": [num(x) for x in M.ekstra]})
    st.dataframe(d, width="stretch", hide_index=True)

    bagian("Prediksi churn IOH", "Persentase pelanggan IOH yang churn setiap minggu.")
    plot(fan(X, "churn", RED), 330)
    a = X.mean.mean() / X.hist.tail(8).mean() - 1
    st.markdown(f"Churn diperkirakan **{'stabil' if abs(a) < .02 else 'naik' if a > 0 else 'turun'}** di sekitar **{pct(X.mean.mean(), 2)} per minggu**. "
                f"Total {T['n']} minggu bisa meleset sekitar {pct(X.err80, 0)}.")
    with st.expander("Seberapa bisa dipercaya?"):
        if len(X.table):
            t = X.table.copy()
            t["Rata-rata meleset"], t["Bias"] = t["Rata-rata meleset"].map(pct), t["Bias"].map(lambda v: ("+" if v > 0 else "−") + pct(abs(v)))
            st.dataframe(t, width="stretch", hide_index=True)
            st.markdown(f"Setiap cara diuji di {X.n_test} titik waktu lampau dengan menebak {T['n']} minggu ke depan. Cara selain rata-rata 8 minggu hanya dipakai kalau "
                        "kesalahannya minimal 10% lebih kecil.")
        if X.coverage is not None:
            st.markdown(f"Pada pengujian, kisaran 80% benar-benar memuat kenyataan **{pct(X.coverage, 0)}** dari waktu."
                        + (" Artinya kisaran ini masih agak terlalu sempit, jadi beri ruang lebih saat merencanakan." if X.coverage < .72 else ""))
        if X.note: st.caption(X.note)
        st.caption("Efek Lebaran dan Nataru belum dimodelkan karena data belum mencakup dua tahun penuh.")

    bagian("Target per kabupaten", "Total target dibagi menurut ukuran pasar kompetitor di tiap kabupaten dan bobot klasternya, bukan disamaratakan.")
    K = B.K.reset_index()
    c1, c2 = st.columns(2)
    rg = c1.multiselect("Region", sorted(K.region.unique()), placeholder="Semua region")
    kl = c2.multiselect("Klaster", sorted(K.klaster.unique()), placeholder="Semua klaster")
    if rg: K = K[K.region.isin(rg)]
    if kl: K = K[K.klaster.isin(kl)]
    t = pd.DataFrame({"Kabupaten/kota": K.kab.map(kab), "Region": K.region, "Sales area": K.area.astype(str).str.title(), "Klaster": K.klaster, "Base": K.base.round(),
                      "Share (%)": K.share * 100, "Target (%)": K.share_target * 100, "Dibutuhkan": K.g_total.round(), "Laju sekarang": K.laju.round(),
                      "Usaha ekstra": K.ekstra.round(), "Cek data": K.cek_data.map({True: "Perlu dicek", False: ""})})
    nf = {c: st.column_config.NumberColumn(format="localized") for c in ("Base", "Dibutuhkan", "Laju sekarang", "Usaha ekstra")}
    nf |= {c: st.column_config.NumberColumn(format="%.1f") for c in ("Share (%)", "Target (%)")}
    st.dataframe(t, width="stretch", hide_index=True, height=420, column_config=nf)
    st.download_button("Unduh tabel (CSV)", t.to_csv(index=False).encode("utf-8-sig"), "target_kabupaten.csv", "text/csv")
    st.caption("Usaha ekstra negatif berarti laju sekarang sudah melebihi kebutuhan. 'Perlu dicek' berarti base semua operator di sana berubah tidak wajar.")
