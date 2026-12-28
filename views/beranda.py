import os

import pandas as pd
import streamlit as st

from core import analysis as N, data as D
from core.theme import *

S = st.session_state


def ganti(nama):
    S["pindah"] = nama


def render(A, err, petakan):
    head("IOH Growth Studio", "Ubah data churn menjadi strategi menambah pelanggan",
         "Unggah data market share, lalu lihat di mana pelanggan pergi, berapa yang harus ditambah, siapa lawannya, dan apa yang perlu dilakukan.")
    c = st.columns(3)
    for x, (n, a, b) in zip(c, [("1", "Unggah Data", "Satu file market share sudah cukup. File RGU boleh ditambahkan."),
                                ("2", "Baca Hasilnya", "Semua menu dihitung ulang otomatis mengikuti data yang diunggah."),
                                ("3", "Bawa ke Rapat", "Unduh PPT siap presentasi dalam bahasa Inggris.")]):
        x.markdown(f'<div class="langkah"><div class="n">{n}</div><b>{a}</b><div class="k">{b}</div></div>', unsafe_allow_html=True)
    st.write("")
    a, b = st.columns([1.05, 1], gap="medium")
    with a, kartu("unggah"):
        bagian("Unggah Data", "Kalau punya dua file, pilih keduanya sekaligus.")
        ups = st.file_uploader("File", type=["xlsx", "xlsm", "csv"], accept_multiple_files=True, label_visibility="collapsed", key="up_data")
        if ups:
            new = {u.name: u.getvalue() for u in ups}
            k = D.file_key(list(new.values()))
            if S.get("up_key") != k:
                S.update(up_key=k, blobs=new, baru=True); S.pop("map", None); S.pop("bobot", None); st.rerun()
        if err and err != "NEED_MAPPING": st.error(err)
        if err == "NEED_MAPPING": petakan(S["blobs"])
        if A is not None and S.get("blobs"):
            for ok, t, k in N.checklist(A):
                html(f'<div class="cek">{"✅" if ok else "⚪"} <b>{t}</b> <span class="no">{k}</span></div>')
            x, y = st.columns(2)
            x.button("Buka Ringkasan", type="primary", on_click=ganti, args=("Ringkasan",), width="stretch")
            if y.button("Hapus Data Unggahan", width="stretch"):
                for z in ("blobs", "up_key", "map", "bobot", "up_data"): S.pop(z, None)
                st.rerun()
        elif not err:
            st.button("Lihat dengan Data Contoh", on_click=ganti, args=("Ringkasan",), width="stretch")
    with b, kartu("format"):
        bagian("File yang Dibutuhkan")
        html('<div class="temuan" style="grid-template-columns:5.6rem 1fr"><div><span class="chip" style="background:#E60012">Wajib</span></div><div><b>Market Share</b><div class="k">Excel <i>ms_soga_churn</i>: pelanggan, pelanggan baru, dan churn mingguan tiap operator per kabupaten. Minimal 3 bulan.</div></div></div>'
             '<div class="temuan" style="grid-template-columns:5.6rem 1fr"><div><span class="chip">Opsional</span></div><div><b>RGU dan Pembelian Paket</b><div class="k">Dari Power BI. Kalau tidak ada, bagiannya dilewati tanpa eror.</div></div></div>')
        st.download_button("Unduh Template RGU", open(os.path.join(HERE, "template", "template_rgu.xlsx"), "rb").read(), "template_rgu.xlsx", icon=":material/download:")
        with st.expander("Contoh Isi File Market Share"):
            st.dataframe(pd.DataFrame({"minggu": ["2026-09-27"] * 3, "region": ["EJ"] * 3, "sales_area": ["SURABAYA"] * 3, "kab": ["KOTA SURABAYA"] * 3,
                                       "operator": ["INDOSAT", "TELKOMSEL", "SMARTFREN"], "base_abs": [1000, 1200, 800], "ga_abs": [20, 22, 18], "churn_abs": [19, 21, 15]}),
                         hide_index=True, width="stretch")
            st.caption("Angka di atas hanya ilustrasi.")
    st.write("")
    bagian("Pertanyaan yang Bisa Dijawab")
    Q = [("Bagaimana posisi IOH sekarang?", "Kondisi Pasar"), ("Berapa pelanggan yang harus ditambah?", "Forecast & Target"), ("Strategi apa yang cocok di tiap wilayah?", "Klaster & Strategi"),
         ("Bagaimana kondisi kabupaten saya?", "Profil Kabupaten"), ("Apa yang sedang dilakukan kompetitor?", "Kompetitor"), ("Apakah pelanggan kita masih aktif?", "Kualitas Pelanggan")]
    for i in range(0, 6, 3):
        for x, (q, m) in zip(st.columns(3), Q[i:i + 3]):
            with x, kartu("q" + m[:4]):
                html(f"<b>{T(q)}</b>")
                st.button(m, key="b_" + m, on_click=ganti, args=(m,), icon=":material/arrow_forward:", type="tertiary")
