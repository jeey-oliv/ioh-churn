import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import strategy as S
from core.fmt import kab, num, op, pct, pp, short
from core.theme import *


def render(B):
    if B.R is None:
        head("Klaster dan strategi", "Klaster belum bisa dibentuk", "Butuh minimal 20 kabupaten dengan data yang cukup."); return
    R = B.R
    w = R.sort_values("ms_delta").iloc[0]
    head("Klaster dan strategi", f"{len(R)} kelompok kabupaten, {len(R)} cara bertarung" if w.ms_delta > -.3 else f"{w.nama} paling mendesak: share {pp(w.ms_delta)}",
         f"{B.info['n']} kabupaten dikelompokkan menurut karakter pasarnya, bukan letaknya. Kabupaten dengan data terlalu tipis dipisahkan.")
    f = go.Figure()
    for _, r in R.iterrows():
        d = B.out[B.out.nama == r.nama]
        f.add_scatter(x=d.ms * 100, y=d.churn_rate * 100, mode="markers", name=r.nama, text=[kab(i) for i in d.index],
                      marker=dict(size=(d.base_last ** .5 / 28).clip(6, 46), color=r.warna, opacity=.8, line=dict(color="white", width=1)),
                      hovertemplate="%{text}<br>Share %{x:.1f}%<br>Churn %{y:.2f}% per minggu<extra></extra>")
    f.update_xaxes(title="Share IOH", ticksuffix="%", showgrid=True); f.update_yaxes(title="Churn per minggu", ticksuffix="%", type="log", tickvals=[1, 1.5, 2, 3, 4, 6, 8])
    f.update_layout(legend=dict(itemsizing="constant"))
    plot(f, 430)
    st.caption("Satu titik adalah satu kabupaten, ukurannya mengikuti jumlah pelanggan IOH.")
    t = pd.DataFrame({"Klaster": R.nama, "Kabupaten": R.n_kab, "Porsi base": R.share_base.map(lambda x: pct(x, 0)), "Share": R.ms.map(pct),
                      "Perubahan share": R.ms_delta.map(pp), "Churn per minggu": R.churn.map(lambda x: pct(x, 2)),
                      "Lawan yang naik": [f"{op(a)} ({pp(b)})" if b >= .2 else "Tidak menonjol" for a, b in zip(R.naik, R.naik_pp)],
                      "Usaha ekstra": R.ekstra.map(lambda x: short(x) if x > 0 else "Sudah cukup")})
    st.dataframe(t, width="stretch", hide_index=True)

    bagian("Strategi per klaster", "Aksi dipilih otomatis dari kondisi klaster. Ini usulan awal: uji di beberapa kabupaten dan bandingkan dengan yang tidak diberi program.")
    n = st.segmented_control("Klaster", list(R.nama), default=w.nama, label_visibility="collapsed") or w.nama
    r = R[R.nama == n].iloc[0]
    html(f'<div style="font-size:1.12rem;font-weight:700;margin-top:.6rem"><span class="pil" style="background:{r.warna}"></span>{r.nama}</div><div class="sub">{r.tujuan}</div>')
    c = st.columns(4)
    angka(c[0], "Share", pct(r.ms), f"{pp(r.ms_delta)} dalam {B.W} minggu", "r" if r.ms_delta < 0 else "y")
    angka(c[1], "Pangsa pelanggan baru", pct(r.soga), "di bawah share" if r.soga < r.ms else "di atas share")
    angka(c[2], "Churn per minggu", pct(r.churn, 2), f"rata-rata circle {pct(B.info['circle']['churn'], 2)}")
    angka(c[3], "Usaha ekstra", short(r.ekstra) if r.ekstra > 0 else "Tidak perlu", f"dari laju {short(r.laju)}")
    aksi_html(B.aksi[n])
    kk = B.K[B.K.klaster == n]
    st.markdown("**Kabupaten dengan kebutuhan tambahan terbesar:** " + ", ".join(kab(k) for k in kk[kk.ekstra > 0].index[:10]) + ("." if (kk.ekstra > 0).any() else "tidak ada."))

    with st.expander("Atur bobot pertumbuhan per klaster"):
        st.write("Bobot menentukan klaster mana yang menanggung porsi kenaikan share lebih besar. Nilai bawaannya pertimbangan awal, silakan ubah.")
        e = st.data_editor(pd.DataFrame({"Klaster": R.nama, "Bobot": [(st.session_state.get("bobot") or {}).get(a, b) for a, b in zip(R.nama, R.bobot)]}),
                           hide_index=True, disabled=["Klaster"], column_config={"Bobot": st.column_config.NumberColumn(min_value=0.0, max_value=3.0, step=.1)})
        a, b = st.columns([1, 4])
        if a.button("Terapkan bobot"):
            st.session_state["bobot"] = dict(zip(e.Klaster, e.Bobot.fillna(0).astype(float))); st.rerun()
        if b.button("Kembalikan ke bawaan"):
            st.session_state.pop("bobot", None); st.rerun()
