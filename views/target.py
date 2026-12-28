import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import narasi as T_
from core.fmt import bulan, kab, num, pct, pp, rentang, short
from core.theme import *
from views.ringkasan import dua_batang


def fan(fc):
    h, m = fc.hist.tail(52) * 100, fc.mean * 100
    f = go.Figure()
    f.add_scatter(x=list(m.index) + list(m.index[::-1]), y=list(m * (1 + fc.err80)) + list((m * (1 - fc.err80))[::-1]), fill="toself", fillcolor="rgba(252,184,19,.28)", line=dict(width=0), name="Kisaran", hoverinfo="skip")
    f.add_scatter(x=h.index, y=h, name="Sudah Terjadi", mode="lines", line=dict(color=INK, width=2.6))
    f.add_scatter(x=[h.index[-1]] + list(m.index), y=[h.iloc[-1]] + list(m), name="Perkiraan", mode="lines", line=dict(color="#D99A00", width=4))
    f.add_vline(x=h.index[-1], line_dash="dot", line_color="#999")
    f.update_yaxes(ticksuffix="%"); f.update_xaxes(tickformat="%m/%y"); f.update_traces(hovertemplate="%{y:.2f}%", selector=dict(mode="lines"))
    return f


def render(B):
    X, F = B.T, B.fc
    head("Forecast & Target", T_.utama(B), f"Untuk {rentang(B.hz)}. Ubah target share lewat penggeser di panel kiri.")
    a, b = st.columns([1.3, 1], gap="medium")
    with a, kartu("gap"):
        bagian("Dibutuhkan dan yang Akan Masuk", "Batang hitam adalah kebutuhan. Batang kuning adalah perkiraan bila tidak ada perubahan.")
        dua_batang(X)
        if X["ekstra"] > 0: st.caption(f"Artinya, akuisisi perlu naik sekitar {pct(X['total'] / X['laju'] - 1, 0)} dari laju sekarang.")
    with b, kartu("untuk"):
        bagian("Untuk Apa Pelanggan Baru Itu")
        t = X["total"] or 1
        batang([("Menggantikan yang Pergi", short(X["churn"]), [(X["churn"], RED, pct(X["churn"] / t, 0), "#fff")]),
                ("Menjaga Share Tetap", short(X["jaga"]), [(X["jaga"], "#9A9A9A", "", "#fff")]),
                (f"Menaikkan Share {num((X['share_target'] - X['share']) * 100, 1)} Poin", short(X["naik"]), [(X["naik"], YEL, pct(X["naik"] / t, 0) if X["naik"] > .08 * t else "", INK)])], t)
    st.write("")
    c = st.columns(len(B.M))
    for x, (i, m) in zip(c, B.M.iterrows()):
        kpi(x, f"Target {bulan(i)}", short(m.total), f"Kurang {short(m.ekstra)}" if m.ekstra > 0 else "Sudah cukup", "r" if m.ekstra > 0 else "g", YEL)
    st.write("")
    with kartu("churn"):
        d = F.mean.mean() / F.hist.tail(8).mean() - 1
        bagian(f"Perkiraan Churn: {'Stabil' if abs(d) < .02 else 'Naik' if d > 0 else 'Turun'}, Sekitar {num(F.mean.mean() * 1000, 0)} dari 1.000 Pelanggan Pergi Tiap Minggu")
        plot(fan(F), 310)
    st.write("")
    with kartu("tabel"):
        bagian("Target per Kabupaten")
        K = B.K.reset_index(); c1, c2 = st.columns(2)
        rg = c1.multiselect("Region", sorted(K.region.unique()), placeholder="Semua Region"); kl = c2.multiselect("Klaster", sorted(K.klaster.unique()), placeholder="Semua Klaster")
        if rg: K = K[K.region.isin(rg)]
        if kl: K = K[K.klaster.isin(kl)]
        t = pd.DataFrame({"Kabupaten/Kota": K.kab.map(kab), "Status": K.status, "Klaster": K.klaster, "Share": K.share * 100, "Target": K.share_target * 100, "Dibutuhkan": K.g_total.round(),
                          "Perkiraan Masuk": K.laju.round(), "Kekurangan": K.ekstra.clip(lower=0).round(), "Catatan": K.cek_data.map({True: "Cek Data", False: ""})})
        nf = {c: st.column_config.NumberColumn(format="localized") for c in ("Dibutuhkan", "Perkiraan Masuk")} | {c: st.column_config.NumberColumn(format="%.1f%%") for c in ("Share", "Target")}
        nf["Kekurangan"] = st.column_config.ProgressColumn(format="localized", min_value=0, max_value=float(max(B.K.ekstra.max(), 1)), color="red")
        st.dataframe(t, width="stretch", hide_index=True, height=400, column_config=nf)
        st.download_button("Unduh Tabel", t.to_csv(index=False).encode("utf-8-sig"), "target_kabupaten.csv", "text/csv", icon=":material/download:")
    st.write("")
    with didapat():
        st.markdown(f"""**Kebutuhan pelanggan baru**
1. Base akhir = base awal + pelanggan baru − churn, berlaku sama untuk IOH dan kompetitor.
2. Base target IOH = share target ÷ (1 − share target) × base kompetitor di akhir periode.
3. Total dibagi ke kabupaten menurut ukuran pasar kompetitor dan bobot klasternya.

**Perkiraan masuk** adalah rata-rata 8 minggu terakhir × {X['n']} minggu. **Kekurangan** bisa berkisar {short(X['ekstra_lo'])} sampai {short(X['ekstra_hi'])}.

**Perkiraan churn** memakai cara *{F.model}*, dengan rata-rata {pct(F.mean.mean(), 2)} per minggu dan kisaran meleset ±{pct(F.err80, 0)} untuk total periode.""")
        if len(F.table):
            t = F.table.copy(); t["Rata-rata meleset"], t["Bias"] = t["Rata-rata meleset"].map(pct), t["Bias"].map(lambda v: ("+" if v > 0 else "−") + pct(abs(v)))
            t.columns = [T(c) for c in t.columns]
            st.dataframe(t, width="stretch", hide_index=True)
            st.caption(f"Setiap cara diuji di {F.n_test} titik waktu lampau. Cara selain rata-rata 8 minggu dipakai hanya kalau kesalahannya minimal 10% lebih kecil.")
        if F.coverage is not None: st.write(f"Saat diuji, kisaran ini memuat kenyataan {pct(F.coverage, 0)} dari waktu, sedangkan idealnya 80%." + (" Beri ruang lebih saat merencanakan." if F.coverage < .72 else ""))
        if F.note: st.write(F.note)
        st.write("Efek Lebaran dan Nataru belum dihitung karena data belum genap dua tahun.")
