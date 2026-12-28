import plotly.graph_objects as go
import streamlit as st

from core import narasi as T_, ppt
from core.fmt import kab, num, pct, pp, rentang, short
from core.theme import *


def dua_batang(X):
    """Dibutuhkan vs perkiraan masuk, selisih merah."""
    m = max(X["total"], X["laju"])
    k = max(X["ekstra"], 0)
    batang([("Pelanggan Baru yang Dibutuhkan", short(X["total"]), [(X["total"], INK, "", "#fff")]),
            ("Perkiraan yang Masuk", short(X["laju"]), [(X["laju"], YEL, "", INK)] + ([(k, RED, f"Kurang {short(k)}", "#fff")] if k > 0 else []))], m)


def unduh(B, tag=""):
    k = f"{B.key}_{B.target_pp}_{hash(str(st.session_state.get('bobot')))}_{hash(B.gerak.to_csv())}"
    if st.session_state.get("ppt_key") != k:
        if st.button("Buat PPT", type="primary", icon=":material/slideshow:", width="stretch"):
            with st.spinner("Menyusun Slide…"):
                st.session_state["ppt"], st.session_state["ppt_key"] = ppt.build(B), k
            st.rerun()
    else:
        st.download_button("Unduh PPT", st.session_state["ppt"], f"IOH_Growth_{B.hz[0]:%Y%m}-{B.hz[-1]:%Y%m}.pptx", type="primary", icon=":material/download:", width="stretch",
                           mime="application/vnd.openxmlformats-officedocument.presentationml.presentation")


def render(B):
    X = B.T
    head(f"Ringkasan {rentang(B.hz)}", T_.utama(B), f"Share IOH di Circle Java sekarang {pct(X['share'], 2)}, targetnya {pct(X['share_target'], 2)}.")
    if B.contoh: catatan("<b>Data Contoh.</b> Unggah data terbaru di menu Beranda, dan semua angka di sini ikut berubah.", "yel")
    a, b = st.columns([1.15, 1], gap="medium")
    with a, kartu("target"):
        bagian("Seberapa Jauh dari Target")
        dua_batang(X)
        st.caption(f"Perkiraan kekurangan antara {short(X['ekstra_lo'])} dan {short(X['ekstra_hi'])}.")
        unduh(B)
    with b, kartu("temuan"):
        bagian("Yang Perlu Diperhatikan")
        temuan_html(T_.temuan(B))
    st.write("")
    a, b = st.columns([1.55, 1], gap="medium")
    K = B.K[B.K.ekstra > 0].head(10)
    with a, kartu("prioritas"):
        bagian("10 Wilayah Prioritas", "Tambahan pelanggan baru yang dibutuhkan, di atas laju sekarang.")
        D = K.iloc[::-1]
        f = go.Figure(go.Bar(y=[kab(k) + (" *" if c else "") for k, c in zip(D.index, D.cek_data)], x=D.ekstra, orientation="h", marker_color=[STATUS[s] for s in D.status],
                             text=[num(v) for v in D.ekstra], textposition="outside", customdata=D.isu, hovertemplate="%{y}<br>%{customdata}<extra></extra>", cliponaxis=False))
        f.update_xaxes(visible=False, range=[0, K.ekstra.max() * 1.15] if len(K) else None); f.update_layout(bargap=.28, margin=dict(t=6))
        plot(f, 380)
        if K.cek_data.any(): st.caption("Tanda * berarti datanya bergerak tidak wajar dan perlu diperiksa dulu.")
    with b, kartu("status"):
        bagian("Status 3 Warna", "Jumlah kabupaten/kota menurut kondisinya.")
        n = B.K.status.value_counts()
        for s, k in (("Kritis", "Share turun tajam atau churn sangat tinggi"), ("Waspada", "Mulai turun atau butuh dorongan besar"), ("Aman", "Tidak ada masalah menonjol")):
            html(f'<div class="temuan" style="grid-template-columns:4.2rem 1fr"><div class="n" style="font-size:2rem;color:{"#B98200" if s == "Waspada" else STATUS[s]}">{int(n.get(s, 0))}</div><div><b>{s}</b><div class="k">{k}</div></div></div>')
        st.button("Lihat Profil Kabupaten", on_click=lambda: st.session_state.update(pindah="Profil Kabupaten"), width="stretch")
    st.caption(T_.SUMBER)
