import pandas as pd
import streamlit as st

from core import analysis as N, narasi as T_
from core.fmt import bulan, kab, num, pct, short
from core.theme import *


def render(B):
    head("Data dan metode", "Apa yang dibaca, dihitung, dan dilewati", T_.SUMBER)
    bagian("Kelengkapan data")
    for ok, a, b in N.checklist(B):
        html(f'<div class="cek" style="font-size:.95rem">{"✅" if ok else "⚪"} <b>{a}</b>: {b}</div>')
    st.markdown(f"Data mingguan {B.L.date.min():%d/%m/%Y} sampai {B.last_raw:%d/%m/%Y}. Bulan lengkap terakhir: **{bulan(B.cut.to_timestamp())}**."
                + (" Minggu sesudahnya belum genap sebulan, jadi tidak dipakai." if B.last_raw > B.last else ""))
    if B.brk:
        catatan(f"Pada minggu {B.brk['date']:%d/%m/%Y}, base <b>semua</b> operator berubah serentak sekitar {pct(abs(B.brk['pct']))}. Ini dianggap perubahan hitungan data, bukan kejadian pasar, "
                "sehingga data sebelumnya disetarakan saat melatih prediksi. Market share tidak terpengaruh karena semua operator berubah bersama.", "yel")
    bagian("Cara menghitung kebutuhan pelanggan baru")
    st.markdown("""1. **Base akhir = base awal + pelanggan baru − churn.** Aturan yang sama dipakai untuk IOH dan kompetitor.
2. **Base target IOH = share target ÷ (1 − share target) × base kompetitor di akhir periode.**
3. Kebutuhan pelanggan baru adalah jumlah tetap per minggu yang membawa base IOH ke target itu. Pelanggan baru yang keburu churn sebelum periode berakhir ikut dihitung.
4. Total circle dibagi ke kabupaten menurut ukuran pasar kompetitor dan bobot klaster.""")
    if B.acc is not None:
        st.markdown("**Kenapa rumus ini?** Setiap rumus diuji untuk menghitung share 13 minggu kemudian pada data lampau. Makin kecil melesetnya makin baik.")
        a = B.acc.reset_index(names="Rumus")
        for c in a.columns[1:]: a[c] = a[c].map(lambda v: num(v, 2) if v >= 0 else "−" + num(-v, 2))
        st.dataframe(a, width="stretch", hide_index=True)
        st.caption("Bias positif berarti rumus cenderung menganggap share IOH lebih tinggi dari kenyataan, sehingga kebutuhannya dihitung terlalu rendah.")
    if B.nb:
        t = [("Dashboard ini", short(B.T["total"]))] + [(f"Rumus notebook: {k.lower()}", short(v)) for k, v in B.nb.items()]
        st.markdown("**Perbandingan total kebutuhan pada target yang sama**")
        st.dataframe(pd.DataFrame(t, columns=["Cara", "Pelanggan baru dibutuhkan"]), width="stretch", hide_index=True)
    if B.R is not None:
        bagian("Klaster", "K-Means atas tujuh ciri: ukuran base, share, perubahan share, churn, tren churn, dan selisih pelanggan baru dengan churn.".replace("tujuh", "enam"))
        t = B.info["table"][["K", "Silhouette", "ARI", "min_Jaccard", "min_cluster"]].round(2)
        t.columns = ["Jumlah klaster", "Keterpisahan (Silhouette)", "Kestabilan (ARI)", "Kestabilan klaster terlemah", "Kabupaten di klaster terkecil"]
        st.dataframe(t, width="stretch", hide_index=True)
        st.caption(f"Dipakai {B.info['k']} klaster: jumlah terbanyak yang masih stabil saat 20% kabupaten dibuang secara acak berulang kali.")
        x = B.feat[~B.feat.eligible]
        with st.expander(f"{len(x)} kabupaten tidak dikelompokkan"):
            st.dataframe(pd.DataFrame({"Kabupaten/kota": [kab(i) for i in x.index], "Alasan": x.alasan_keluar.values}), width="stretch", hide_index=True)
    bagian("Batasan yang perlu diingat")
    st.markdown("""- Data ini per kabupaten, bukan per pelanggan. Dashboard bisa menunjukkan **di mana** dan **siapa yang naik**, tetapi tidak bisa membuktikan **alasan** orang pergi.
- Angka pelanggan baru berbeda dari GrossAdd di Power BI karena sumber dan definisinya berbeda.
- Strategi adalah usulan berbasis aturan. Uji dulu di beberapa kabupaten dengan kabupaten pembanding.""")
