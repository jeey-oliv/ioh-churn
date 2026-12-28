"""IOH Growth Studio. Jalankan: streamlit run app.py"""
import glob
import io
import os

import pandas as pd
import streamlit as st

from core import analysis as N, data as D
from core.fmt import bulan, rentang
from core.theme import HERE, html, setup
from views import beranda, kabupaten, klaster, kompetitor, kualitas, metode, pasar, ringkasan, target

setup()
PAGES = {"Beranda": (beranda, "home"), "Ringkasan": (ringkasan, "dashboard"), "Kondisi Pasar": (pasar, "monitoring"), "Forecast & Target": (target, "flag"),
         "Klaster & Strategi": (klaster, "hub"), "Profil Kabupaten": (kabupaten, "location_on"), "Kompetitor": (kompetitor, "visibility"),
         "Kualitas Pelanggan": (kualitas, "group"), "Data & Metode": (metode, "function")}
S = st.session_state


@st.cache_resource(show_spinner="Membaca File dan Menghitung…", max_entries=4)
def load(key, _blobs, mapping=None, sheet=None):
    return N.prepare(D.load_bundle(_blobs, mapping, sheet))


def contoh():
    return {os.path.basename(f): open(f, "rb").read() for f in sorted(glob.glob(os.path.join(HERE, "data", "*.xlsx")))}


def hitung(blobs):
    """Kembalikan hasil siap pakai. Melempar ValueError dengan pesan yang bisa dibaca pengguna."""
    key = D.file_key(list(blobs.values()))
    mp = S.get("map")
    try:
        A = load(key, blobs, mp[1], mp[2]) if mp and mp[0] in blobs else load(key, blobs)
    except ValueError as e:
        if str(e) == "NEED_MAPPING":
            xl = [b for n, b in blobs.items() if n.lower().endswith(("xlsx", "xlsm"))]
            if xl and len(xl) == len(blobs) and all(D.parse_rgu(pd.ExcelFile(io.BytesIO(b), engine=D.ENGINE)) is not None for b in xl):
                raise ValueError("Yang terunggah baru file RGU. Tambahkan juga file market share, karena semua hitungan utama berasal dari sana.")
        raise
    A.key = key
    return A


def petakan(blobs):
    """Format belum dikenali: pengguna mencocokkan kolom sekali."""
    st.subheader("Cocokkan Kolom")
    st.write("Format file ini belum dikenali. Tunjukkan kolom mana yang berisi apa.")
    nm = [n for n in blobs if n.lower().endswith((".xlsx", ".xlsm"))]
    if not nm:
        st.error("Kolom di CSV harus bernama: minggu, kab, operator, base, ga, churn."); return
    fn = st.selectbox("File", nm)
    xl = pd.ExcelFile(io.BytesIO(blobs[fn]), engine=D.ENGINE)
    sh = st.selectbox("Sheet", xl.sheet_names)
    df = xl.parse(sh, nrows=30)
    cols = [str(c) for c in df.columns]
    g = D.guess_columns(df.columns)
    lab = {"date": "Tanggal Minggu", "kab": "Kabupaten/Kota", "operator": "Operator", "base": "Jumlah Pelanggan (Base)", "ga": "Pelanggan Baru (Gross Add)",
           "churn": "Churn", "region": "Region (Boleh Kosong)", "area": "Sales Area (Boleh Kosong)"}
    mp, cc = {}, st.columns(2)
    for i, (k, t) in enumerate(lab.items()):
        o = ["(kosong)"] + cols
        v = cc[i % 2].selectbox(t, o, index=o.index(str(g[k])) if k in g else 0, key=f"map_{fn}_{sh}_{k}")
        if v != "(kosong)": mp[k] = df.columns[cols.index(v)]
    st.dataframe(df.head(5), width="stretch")
    if st.button("Pakai Pencocokan Ini", type="primary"):
        if not {"date", "kab", "operator", "base", "ga", "churn"} <= set(mp): st.error("Enam kolom pertama wajib dipilih.")
        else: S["map"] = (fn, mp, sh); S["baru"] = True; st.rerun()


if "pindah" in S: S["page"] = S.pop("pindah")
with st.sidebar:
    logo = os.path.join(HERE, "assets", "logo.png")
    if os.path.exists(logo): st.image(logo, width=150)
    html("<div style='font-size:1.3rem;font-weight:700;padding-left:.2rem'>IOH Growth Studio</div>")
    page = st.radio("Menu", list(PAGES), key="page", label_visibility="collapsed", format_func=lambda p: f":material/{PAGES[p][1]}: {p}")
    st.divider()

A, err = None, None
blobs = S.get("blobs")
if blobs or page != "Beranda":
    try:
        src = blobs or contoh()
        if not src: raise ValueError("Belum ada data. Unggah file market share di menu Beranda.")
        A = hitung(src)
    except ValueError as e:
        err = str(e)

if S.pop("baru", False) and A is not None:
    S["pindah"] = "Ringkasan"; st.rerun()

if page == "Beranda":
    beranda.render(A, err, petakan)
    if A is None: st.stop()
elif err:
    st.error("Format file belum dikenali. Buka Beranda untuk mencocokkan kolom." if err == "NEED_MAPPING" else err); st.stop()

with st.sidebar:
    html(f"<div style='font-size:.9rem'><b>{'Data Unggahan' if blobs else 'Data Contoh'}</b><br><span style='color:#666'>Sampai {bulan(A.cut.to_timestamp())}, target {rentang(A.hz)}</span></div>")
    if page != "Beranda":
        S.setdefault("target_pp", 1.0)
        pp_ = st.slider("Target Kenaikan Share (Poin)", 0.0, 3.0, step=0.1, key="t_", value=S["target_pp"])
        S["target_pp"] = pp_
if page != "Beranda":
    B = N.finish(A, S["target_pp"], S.get("bobot"))
    B.key, B.contoh = A.key, not blobs
    PAGES[page][0].render(B)
