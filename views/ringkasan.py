import streamlit as st

from core import narasi as T_, ppt
from core.fmt import kab, num, op, pct, pp, rentang, short
from core.theme import *


def render(B):
    T = B.T
    p = T_.pasar(B)
    head(f"Circle Java, {rentang(B.hz)}", T_.utama(B),
         f"Share sekarang {pct(T['share'], 2)}. Angka di atas sudah memperhitungkan churn IOH dan pergerakan kompetitor.")
    c = st.columns(4)
    angka(c[0], "Share sekarang", pct(T["share"], 2), f"{pp(p['d_ms'])} {p['lab']}", "y")
    angka(c[1], "Pelanggan baru dibutuhkan", short(T["total"]), f"selama {T['n']} minggu")
    angka(c[2], "Dengan laju sekarang", short(T["laju"]), "rata-rata 8 minggu terakhir")
    angka(c[3], "Usaha ekstra", short(max(T["ekstra"], 0)), f"kisaran {short(T['ekstra_lo'])} – {short(T['ekstra_hi'])}", "r")

    bagian("Yang perlu diketahui")
    F = T_.temuan(B)
    cc = st.columns(2, gap="large")
    for i, (a, b) in enumerate(F):
        cc[i % 2].markdown(f"**{a}**  \n{b}")

    bagian("Kabupaten yang paling perlu didorong", "Diurutkan dari jumlah pelanggan baru tambahan yang dibutuhkan di atas laju sekarang.")
    K = B.K[B.K.ekstra > 0].head(10)
    d = K.reset_index()[["kab", "klaster", "share", "share_target", "ekstra", "naik", "naik_pp", "cek_data"]].copy()
    d["kab"] = d.kab.map(kab) + d.cek_data.map({True: " *", False: ""})
    d["naik"] = [f"{op(a)} ({pp(b)})" if b >= .2 else "Tidak menonjol" for a, b in zip(d.naik, d.naik_pp)]
    d["share"], d["share_target"], d["ekstra"] = d.share.map(pct), d.share_target.map(pct), d.ekstra.map(num)
    d = d[["kab", "klaster", "share", "share_target", "ekstra", "naik"]]
    d.columns = ["Kabupaten/kota", "Klaster", "Share", "Target", "Tambahan pelanggan baru", "Lawan yang naik"]
    st.dataframe(d, width="stretch", hide_index=True)
    if K.cek_data.any():
        st.caption("\\* Base semua operator di wilayah ini berubah tidak wajar dalam 3 bulan terakhir. Periksa datanya sebelum menetapkan target.")

    bagian("Bawa ke rapat", "PPT berbahasa Inggris dan memakai template IOH. Grafiknya bisa diedit di PowerPoint, dan slide menyesuaikan data yang tersedia.")
    k = f"ppt_{B.key}_{B.target_pp}_{hash(str(st.session_state.get('bobot')))}_{len(B.price)}"
    if st.session_state.get("ppt_key") != k:
        if st.button("Buat PPT", type="primary"):
            with st.spinner("Menyusun slide…"):
                st.session_state["ppt"], st.session_state["ppt_key"] = ppt.build(B), k
            st.rerun()
    else:
        st.download_button("Unduh PPT", st.session_state["ppt"], f"IOH_Growth_{B.hz[0]:%Y%m}-{B.hz[-1]:%Y%m}.pptx", type="primary",
                           mime="application/vnd.openxmlformats-officedocument.presentationml.presentation")
    catatan(T_.SUMBER)
