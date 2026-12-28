import pandas as pd
import streamlit as st

from core import analysis as N, narasi as T_
from core.fmt import bulan, kab, num, pct, short
from core.theme import *


def render(B):
    head("Data & Metode", "Apa yang dibaca, dihitung, dan dilewati", T_.SUMBER)
    a, b = st.columns([1, 1.2], gap="medium")
    with a, kartu("lengkap"):
        bagian("Kelengkapan Data")
        for ok, x, y in N.checklist(B): html(f'<div class="cek" style="font-size:.95rem">{"✅" if ok else "⚪"} <b>{x}</b><br><span class="no">{y}</span></div>')
    with b, kartu("periode"):
        bagian("Periode")
        st.markdown(f"Data mingguan **{B.L.date.min():%d/%m/%Y}** sampai **{B.last_raw:%d/%m/%Y}**. Bulan lengkap terakhir **{bulan(B.cut.to_timestamp())}**."
                    + (" Minggu sesudahnya belum genap sebulan, jadi tidak dipakai." if B.last_raw > B.last else ""))
        if B.brk: catatan(f"Pada {B.brk['date']:%d/%m/%Y}, pelanggan <b>semua</b> operator berubah serentak sekitar {pct(abs(B.brk['pct']))}. Ini dianggap perubahan hitungan data, jadi data sebelumnya disetarakan saat membuat perkiraan. Market share tidak terpengaruh.", "yel")
        bagian("Batasan")
        st.markdown("""- Data per kabupaten, bukan per pelanggan. Dashboard menunjukkan **di mana** dan **siapa yang naik**, bukan **alasan** orang pergi.
- Angka pelanggan baru berbeda dari GrossAdd di Power BI karena sumber dan definisinya berbeda.
- Strategi adalah usulan berbasis aturan. Uji dulu di beberapa kabupaten.""")
    st.write("")
    with kartu("rumus"):
        bagian("Cara Menghitung Kebutuhan Pelanggan Baru")
        st.markdown("""1. **Base akhir = base awal + pelanggan baru − churn**, berlaku sama untuk IOH dan kompetitor.
2. **Base target IOH = share target ÷ (1 − share target) × base kompetitor di akhir periode.**
3. Kebutuhan adalah jumlah tetap per minggu yang membawa base IOH ke target itu. Pelanggan baru yang keburu churn ikut dihitung.
4. Total dibagi ke kabupaten menurut ukuran pasar kompetitor dan bobot klaster.""")
        x, y = st.columns(2, gap="medium")
        if B.acc is not None:
            with x:
                st.markdown("**Seberapa Tepat Rumusnya**")
                a = B.acc.reset_index(names="Rumus"); a.columns = [T(c) for c in a.columns]
                for c in a.columns[1:]: a[c] = a[c].map(lambda v: num(v, 2) if v >= 0 else "−" + num(-v, 2))
                st.dataframe(a, width="stretch", hide_index=True)
                st.caption("Diuji untuk menghitung share 13 minggu kemudian. Bias positif berarti kebutuhan cenderung dihitung terlalu rendah.")
        if B.nb:
            with y:
                st.markdown("**Dibanding Rumus Notebook**")
                st.dataframe(pd.DataFrame([("Dashboard Ini", short(B.T["total"]))] + [(k, short(v)) for k, v in B.nb.items()], columns=["Cara", "Pelanggan Baru Dibutuhkan"]), width="stretch", hide_index=True)
    if B.R is not None:
        st.write("")
        with kartu("klaster"):
            bagian("Pemilihan Jumlah Klaster", f"Dipakai {B.info['k']} klaster, jumlah terbanyak yang masih stabil saat 20% kabupaten dibuang secara acak berulang kali.")
            t = B.info["table"][["K", "Silhouette", "ARI", "min_Jaccard", "min_cluster"]].round(2)
            t.columns = ["Jumlah Klaster", "Keterpisahan (Silhouette)", "Kestabilan (ARI)", "Kestabilan Klaster Terlemah", "Kabupaten di Klaster Terkecil"]
            st.dataframe(t, width="stretch", hide_index=True)
            x = B.feat[~B.feat.eligible]
            with st.expander(f"{len(x)} Kabupaten Tidak Dikelompokkan"):
                st.dataframe(pd.DataFrame({"Kabupaten/Kota": [kab(i) for i in x.index], "Alasan": x.alasan_keluar.values}), width="stretch", hide_index=True)
