import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import intel as I
from core.fmt import num, op
from core.theme import *

NM = {"IOH": "IOH", "TELKOMSEL": "Telkomsel", "XL": "XL/AXIS", "SMARTFREN": "Smartfren"}


def simpan(d, sumber):
    try:
        n = I.save(I.normalize(d, sumber))
        st.session_state["pesan"] = f"{n} harga baru tersimpan." if n else "Semua harga ini sudah tercatat."
        st.session_state.pop("tempel", None); st.rerun()
    except ValueError as e:
        st.error(str(e))


def render(B):
    d = B.price
    b = I.bands(d) if len(d) else pd.DataFrame()
    j = "Belum ada harga kompetitor"
    if len(b):
        w = b.loc[b.groupby("kelas", observed=True).per_gb.idxmin()]
        menang = (w.operator == "IOH").sum()
        j = f"IOH paling hemat per GB di {menang} dari {len(w)} kelas harga" if menang else "Di setiap kelas harga, ada lawan yang lebih hemat per GB dari IOH"
    head("Kompetitor", j, "Perbandingan paket bulanan (28–31 hari) memakai kuota utama. Harga web umumnya nasional, jadi promo lokal perlu ditambahkan manual.")
    if m := st.session_state.pop("pesan", None): st.success(m)
    if len(b):
        f = go.Figure()
        for o in ("IOH", "TELKOMSEL", "XL", "SMARTFREN"):
            x = b[b.operator == o]
            if len(x):
                f.add_bar(x=x.kelas.astype(str), y=x.per_gb, name=NM[o], marker_color=OPC[o], text=["Rp" + num(v) for v in x.per_gb], textposition="outside",
                          customdata=(x.merek + " " + x.paket + ", Rp" + x.harga.map(num)), hovertemplate="%{customdata}<extra></extra>")
        f.update_layout(barmode="group"); f.update_yaxes(title="Rp per GB", tickformat=",.0f")
        bagian("Harga per GB termurah di tiap kelas harga", "Makin rendah makin hemat bagi pelanggan.")
        plot(f, 360)
        st.caption(f"Pencatatan terakhir {d.tanggal.max():%d/%m/%Y}. Harga dari agen bisa sedikit berbeda dari harga resmi. Catatan yang lebih tua dari 6 bulan tidak ikut dibandingkan.")
        if (pd.Timestamp.now() - d.tanggal.max()).days > 45:
            catatan("Data harga sudah lebih dari 45 hari. Perbarui sebelum dipakai untuk keputusan.", "yel")
    t1, t2, t3, t4 = st.tabs(["Ambil dari web", "Tempel teks", "Unggah atau ubah", "Perubahan harga"])
    with t1:
        st.write("Dashboard membuka alamat di bawah dan membaca harga yang tampil. Hasilnya ditampilkan dulu sebelum disimpan.")
        s = st.data_editor(I.sources(), num_rows="dynamic", hide_index=True, width="stretch", key="src", column_config={
            "aktif": st.column_config.CheckboxColumn("Aktif", default=True),
            "merek": st.column_config.SelectboxColumn("Merek", options=["campuran", "Telkomsel", "XL", "AXIS", "Smartfren", "IM3", "Tri"], required=True, default="campuran"),
            "url": st.column_config.TextColumn("Alamat halaman", width="large", required=True),
            "mode": st.column_config.SelectboxColumn("Mode", options=["http", "browser"], default="http", required=True,
                                                     help="Pakai 'browser' untuk situs yang isinya baru muncul setelah dimuat, misalnya situs operator.")})
        if st.button("Ambil harga sekarang", type="primary"):
            s = s.dropna(subset=["url"]); s["aktif"] = s.aktif.fillna(True); s.to_csv(I.SRC, index=False)
            with st.spinner("Membuka halaman satu per satu…"):
                st.session_state["hasil"] = I.scrape(s)
        if "hasil" in st.session_state:
            h, log = st.session_state["hasil"]
            st.dataframe(log, width="stretch", hide_index=True)
            if len(h):
                e = st.data_editor(h[["merek", "paket", "harga", "kuota_gb", "hari", "sumber", "url"]], hide_index=True, width="stretch", num_rows="dynamic", key="ed_web")
                st.caption("Periksa dulu. Hapus baris yang salah baca.")
                if st.button("Simpan hasil ini"):
                    st.session_state.pop("hasil"); simpan(e, "web")
    with t2:
        st.write("Cara paling andal untuk aplikasi MyTelkomsel, myXL, atau poster promo: salin daftar paketnya, lalu tempel di sini.")
        c1, c2 = st.columns(2)
        mk = c1.selectbox("Merek", ["Baca dari teks", "Telkomsel", "XL", "AXIS", "Smartfren", "IM3", "Tri"])
        hr = c2.number_input("Masa aktif bila tidak tertulis (hari)", 1, 365, 30)
        tx = st.text_area("Teks", height=160, placeholder="AXIS\nBronet 12 GB: Rp50.000\nBronet 33 GB: Rp80.000")
        if st.button("Baca teks") and tx.strip():
            st.session_state["tempel"] = I.parse_text(tx, None if mk == "Baca dari teks" else mk, int(hr))
        if (x := st.session_state.get("tempel")) is not None:
            if x.empty:
                st.warning("Tidak ada pasangan kuota dan harga yang terbaca. Pastikan ada tulisan seperti '12 GB' dan 'Rp50.000'.")
            else:
                e = st.data_editor(x, hide_index=True, width="stretch", num_rows="dynamic", key="ed_txt")
                if st.button("Simpan"): simpan(e, "Tempel teks")
    with t3:
        up = st.file_uploader("Unggah CSV atau Excel (kolom: merek, paket, harga, kuota_gb, hari)", type=["csv", "xlsx"], key="up_harga")
        if up is not None and st.button("Simpan file ini"):
            simpan(pd.read_csv(up) if up.name.endswith(".csv") else pd.read_excel(up), up.name)
        st.write("Semua catatan harga. Bisa diubah, ditambah, atau dihapus.")
        e = st.data_editor(d, hide_index=True, width="stretch", num_rows="dynamic", key="ed_all", height=380)
        if st.button("Simpan perubahan"):
            try:
                n = I.normalize(e.drop(columns=["operator"]), "Input manual"); n.to_csv(I.DB, index=False)
                st.session_state["pesan"] = "Perubahan tersimpan."; st.rerun()
            except ValueError as er:
                st.error(str(er))
    with t4:
        c = I.changes(d) if len(d) else pd.DataFrame()
        if len(c): st.dataframe(c, width="stretch", hide_index=True)
        else: st.write("Belum ada pembanding. Perubahan muncul setelah harga merek yang sama dicatat pada dua tanggal berbeda.")
