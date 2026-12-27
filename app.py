"""IOH Growth Studio. Jalankan: streamlit run app.py"""
import glob
import io
import os

import pandas as pd
import streamlit as st

from core import analysis as N, data as D, intel
from core.fmt import bulan, rentang
from core.theme import HERE, catatan, html, setup
from views import kabupaten, klaster, kompetitor, kualitas, metode, pasar, ringkasan, target

setup()
PAGES = {"Ringkasan": ringkasan, "Kondisi Pasar": pasar, "Forecast & Target": target, "Klaster & Strategi": klaster,
         "Profil Kabupaten": kabupaten, "Kompetitor": kompetitor, "Kualitas Pelanggan": kualitas, "Data & Metode": metode}


@st.cache_resource(show_spinner="Membaca file dan menghitung…", max_entries=4)
def load(key, _blobs, mapping=None, sheet=None):
    b = D.load_bundle(_blobs, mapping, sheet)
    return N.prepare(b)


def petakan(blobs):
    """Format belum dikenali: pengguna mencocokkan kolom sekali."""
    st.title("Cocokkan kolom")
    st.write("Format file ini belum dikenali. Pilih sheet, lalu tunjukkan kolom mana yang berisi apa.")
    nm = [n for n in blobs if n.lower().endswith((".xlsx", ".xlsm"))]
    if not nm:
        st.error("Kolom di CSV harus bernama: minggu, kab, operator, base, ga, churn."); st.stop()
    fn = st.selectbox("File", nm)
    xl = pd.ExcelFile(io.BytesIO(blobs[fn]), engine=D.ENGINE)
    sh = st.selectbox("Sheet", xl.sheet_names)
    df = xl.parse(sh, nrows=30)
    cols = [str(c) for c in df.columns]
    g = D.guess_columns(df.columns)
    lab = {"date": "Tanggal minggu", "kab": "Kabupaten/kota", "operator": "Operator", "base": "Base pelanggan", "ga": "Pelanggan baru (gross add)",
           "churn": "Churn", "region": "Region (boleh kosong)", "area": "Sales area (boleh kosong)"}
    mp, cc = {}, st.columns(2)
    for i, (k, t) in enumerate(lab.items()):
        o = ["(kosong)"] + cols
        v = cc[i % 2].selectbox(t, o, index=o.index(str(g[k])) if k in g else 0, key=f"map_{fn}_{sh}_{k}")
        if v != "(kosong)":
            mp[k] = df.columns[cols.index(v)]
    st.dataframe(df.head(5), width="stretch")
    if st.button("Pakai pencocokan ini", type="primary"):
        if not {"date", "kab", "operator", "base", "ga", "churn"} <= set(mp):
            st.error("Enam kolom pertama wajib dipilih.")
        else:
            st.session_state["map"] = (fn, mp, sh); st.rerun()
    st.stop()


with st.sidebar:
    logo = os.path.join(HERE, "assets", "logo.png")
    if os.path.exists(logo):
        st.image(logo, width=150)
    html("<div style='font-size:1.25rem;font-weight:700'>IOH Growth Studio</div><div style='color:#6B6B6B;font-size:.88rem;margin-bottom:.6rem'>Market share, churn, dan strategi Circle Java</div>")
    page = st.radio("Halaman", list(PAGES), label_visibility="collapsed")
    st.divider()
    ups = st.file_uploader("Unggah data", type=["xlsx", "xlsm", "csv"], accept_multiple_files=True,
                           help="Wajib: file market share (ms_soga_churn…). Opsional: file RGU dan pembelian paket. Unggah keduanya sekaligus bila ada.")
    if ups:
        blobs = {u.name: u.getvalue() for u in ups}
    else:
        blobs = {os.path.basename(f): open(f, "rb").read() for f in sorted(glob.glob(os.path.join(HERE, "data", "*.xlsx")))}
        st.caption("Memakai data bawaan." if blobs else "Unggah file market share untuk mulai.")

if not blobs:
    st.title("Unggah file market share untuk mulai"); st.stop()
key = D.file_key(list(blobs.values()))
mp = st.session_state.get("map")
try:
    A = load(key, blobs, mp[1], mp[2]) if mp and mp[0] in blobs else load(key, blobs)
except ValueError as e:
    if str(e) != "NEED_MAPPING":
        st.error(str(e)); st.stop()
    only_rgu = all(D.parse_rgu(pd.ExcelFile(io.BytesIO(b), engine=D.ENGINE)) is not None for n, b in blobs.items() if n.lower().endswith(("xlsx", "xlsm")))
    if only_rgu and not any(n.lower().endswith(".csv") for n in blobs):
        st.error("Yang terunggah baru file RGU. Tambahkan file market share (ms_soga_churn…), karena semua hitungan utama berasal dari sana."); st.stop()
    petakan(blobs)

with st.sidebar:
    pp_ = st.slider("Target kenaikan share (poin)", 0.0, 3.0, 1.0, 0.1, help=f"Dibanding {bulan(A.cut.to_timestamp())}, dicapai pada {bulan(A.hz[-1])}.")
    st.caption(f"Data sampai {bulan(A.cut.to_timestamp())}, target {rentang(A.hz)}.")
    with st.expander("Data yang terbaca", expanded=bool(ups)):
        for ok, a, b in N.checklist(A):
            html(f'<div class="cek {"" if ok else "no"}">{"✅" if ok else "⚪"} <b>{a}</b><br><span class="no">{b}</span></div>')
B = N.finish(A, pp_, st.session_state.get("bobot"))
B.key = key
PAGES[page].render(B)
