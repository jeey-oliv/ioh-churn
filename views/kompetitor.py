from datetime import date

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import kompetitor as KP
from core.fmt import kab, op
from core.theme import *

S = st.session_state
SW = {"Berjalan": GREEN, "Akan Datang": BLUE, "Terpantau": "#8A8A8A", "Selesai": "#B5B5B5"}
lok = lambda x: {"NASIONAL": "Nasional", "CIRCLE JAVA": "Circle Java"}.get(x, kab(x))


def periode(x):
    if pd.notna(x.mulai) and pd.notna(x.selesai): return f"{x.mulai:%d/%m/%Y} – {x.selesai:%d/%m/%Y}"
    if pd.notna(x.selesai): return f"Sampai {x.selesai:%d/%m/%Y}"
    return f"Terlihat {x.tanggal:%d/%m/%Y}"


def linimasa(B, G):
    a, b, c = st.columns(3)
    o = a.multiselect("Operator", sorted(G.operator.unique()), format_func=op, placeholder="Semua Operator")
    j = b.multiselect("Jenis Strategi", sorted(G.jenis.unique()), placeholder="Semua Jenis")
    l = c.multiselect("Lokasi", sorted(G.lokasi.unique()), format_func=lok, placeholder="Semua Lokasi")
    X = G[(G.operator.isin(o) if o else True) & (G.jenis.isin(j) if j else True) & (G.lokasi.isin(l) if l else True)] if o or j or l else G
    if X.empty: st.info("Tidak ada temuan dengan pilihan ini."); return
    now = pd.Timestamp(date.today()); lo = now - pd.Timedelta(days=KP.HARI)
    with kartu("garis"):
        bagian("Linimasa 2 Bulan Terakhir", "Batang menunjukkan masa berlaku. Titik berarti hanya diketahui kapan terlihat.")
        Y = X.sort_values(["operator", "tanggal"]).head(18).reset_index(drop=True); f = go.Figure()
        lab = [f"{KP.nama(r.merek)}: {(r.judul or r.caption_en)[:44]}{'…' if len(r.judul or r.caption_en) > 44 else ''}" for r in Y.itertuples()]
        lab = [t + "\u200b" * i for i, t in enumerate(lab)]
        for i, r in enumerate(Y.itertuples()):
            w = OPC.get(r.operator, GRAY)
            if pd.notna(r.selesai):
                s = max(r.mulai if pd.notna(r.mulai) else r.tanggal, lo); e = max(r.selesai, s + pd.Timedelta(days=1))
                f.add_bar(y=[lab[i]], x=[(e - s).total_seconds() * 1000], base=[s], orientation="h", marker_color=w, hovertemplate=f"{r.jenis}<br>{periode(r)}<extra></extra>")
            else: f.add_scatter(y=[lab[i]], x=[r.tanggal], mode="markers", marker=dict(size=14, color=w, symbol="diamond"), hovertemplate=f"{r.jenis}<br>{periode(r)}<extra></extra>")
        f.add_vline(x=now, line_color=INK, line_width=2); f.add_annotation(x=now, y=1, yref="paper", text="<b>Hari Ini</b>", showarrow=False, yshift=12)
        f.update_xaxes(type="date", tickformat="%d/%m", showgrid=True, range=[lo, max(Y.selesai.max() if Y.selesai.notna().any() else now, now) + pd.Timedelta(days=5)])
        f.update_yaxes(autorange="reversed", showgrid=False, categoryorder="array", categoryarray=lab); f.update_layout(showlegend=False, bargap=.35, margin=dict(t=26)); plot(f, 90 + 34 * len(Y))
    st.write(""); X = X.reset_index(drop=True)
    for i in range(0, len(X), 3):
        for c, r in zip(st.columns(3, gap="medium"), X.iloc[i:i + 3].itertuples()):
            with c, kartu("g" + r.id):
                if p := KP.path_foto(r.foto): st.image(p, width="stretch")
                html(f'<span class="chip" style="background:{OPC.get(r.operator, GRAY)}">{KP.nama(r.merek)}</span> <span class="chip" style="background:{SW[r.status]}">{r.status}</span>'
                     f'<div style="font-weight:700;margin:.5rem 0 .15rem">{r.judul or r.caption_en}</div><div class="bagsub">{r.jenis}, {lok(r.lokasi)}<br>{periode(r)}</div>'
                     + (f'<div class="bagsub">Sumber: <a href="{r.url}" target="_blank">{r.sumber or "Tautan"}</a></div>' if str(r.url).startswith("http") else ""))
                a, b = st.columns([1.6, 1])
                v = a.checkbox("Masukkan ke PPT", value=bool(r.ppt), key="p_" + r.id)
                if v != bool(r.ppt): d = KP.load(); d.loc[d.id == r.id, "ppt"] = v; KP.write(d); st.rerun()
                if b.button("Hapus", key="h_" + r.id, type="tertiary"): KP.hapus(r.id); st.rerun()


def web(B):
    with kartu("web"):
        bagian("Scraping Web", "Mencari berita dan halaman promo kompetitor dari 2 bulan terakhir. Artikel daftar harga otomatis dilewati.")
        if st.button("Cari Strategi Terbaru", type="primary", icon=":material/travel_explore:"):
            b = st.progress(0.0, "Memulai…"); S["hasil"] = KP.scrape(KP.sources(), list(B.K.index), lambda p, t: b.progress(min(p, 1.0), t)); b.empty()
        with st.expander("Atur Kata Kunci dan Sumber"):
            e = st.data_editor(KP.sources(), num_rows="dynamic", hide_index=True, width="stretch", key="src", column_config={"aktif": st.column_config.CheckboxColumn("Aktif", default=True),
                "jenis": st.column_config.SelectboxColumn("Jenis Sumber", options=["Kata kunci berita", "Halaman web"], default="Kata kunci berita", required=True), "isi": st.column_config.TextColumn("Kata Kunci atau Alamat", width="large", required=True)})
            if st.button("Simpan Sumber"): e = e.dropna(subset=["isi"]); e["aktif"] = e.aktif.fillna(True); e.to_csv(KP.SRC, index=False); st.success("Sumber tersimpan.")
        if "hasil" not in S: return
        h, log = S["hasil"]
        old = set(KP.load().url); h = h[~h.url.isin(old)].reset_index(drop=True)
        if len(h):
            bagian(f"{len(h)} Temuan Baru", "Centang yang benar, betulkan bila perlu, lalu simpan. Caption Inggris dipakai di PPT.")
            v = h[["merek", "jenis", "judul", "caption_en", "tanggal", "mulai", "selesai", "lokasi", "sumber", "url"]].copy(); v.insert(0, "simpan", False); v.insert(5, "ppt", False)
            for c in ("tanggal", "mulai", "selesai"): v[c] = pd.to_datetime(v[c])
            D = lambda t: st.column_config.DateColumn(t, format="DD/MM/YYYY")
            e = st.data_editor(v, hide_index=True, width="stretch", height=min(420, 80 + 36 * len(v)), key="ed_web", disabled=["sumber", "url"], column_config={"simpan": "Simpan", "merek": st.column_config.SelectboxColumn("Merek", options=list(KP.MEREK), required=True),
                "jenis": st.column_config.SelectboxColumn("Jenis", options=list(KP.JENIS), required=True), "judul": st.column_config.TextColumn("Judul", width="large"), "caption_en": st.column_config.TextColumn("Caption Inggris", width="medium"), "ppt": "Masuk PPT",
                "tanggal": D("Tanggal Terbit"), "mulai": D("Mulai"), "selesai": D("Selesai"), "lokasi": st.column_config.SelectboxColumn("Lokasi", options=["NASIONAL", "CIRCLE JAVA"] + sorted(B.K.index)), "sumber": "Sumber", "url": st.column_config.LinkColumn("Tautan", display_text="Buka")})
            if st.button("Simpan yang Dicentang"):
                x = e[e.simpan].drop(columns="simpan")
                if x.empty: st.warning("Centang dulu temuan yang ingin disimpan.")
                else: x["asal"], x["foto"] = "Web", ""; k = KP.add(x); S["pesan"] = f"{k} temuan tersimpan."; st.rerun()
        elif log.Ditemukan.sum() == 0 and log.Keterangan.str.contains("terhubung|kode").all(): st.error("Pencarian gagal. Periksa koneksi internet, atau pakai menu Unggah Foto.")
        else: st.info("Tidak ada temuan baru.")
        with st.expander("Rincian Pencarian"): st.dataframe(log, hide_index=True, width="stretch")


def foto(B):
    with kartu("foto"):
        bagian("Unggah Foto dan Caption", "Untuk banner, booth, atau promo yang ditemui di lapangan. Caption ditulis dalam bahasa Inggris dan tampil di PPT.")
        S.setdefault("fx", 0)
        up = st.file_uploader("Foto", type=["jpg", "jpeg", "png", "webp"], accept_multiple_files=True, key=f"foto_{S['fx']}", label_visibility="collapsed")
        if not up: return
        isi = []
        for i, u in enumerate(up):
            a, b = st.columns([1, 2.2], gap="medium"); k = f"{S['fx']}_{i}"
            a.image(u, width="stretch")
            with b:
                cap = st.text_input("Caption (Bahasa Inggris)", key="c" + k, max_chars=110, placeholder="Free 1 kg of rice with every AXIS starter pack")
                x, y = st.columns(2); mk = x.selectbox("Operator", list(KP.MEREK), format_func=KP.nama, index=None, placeholder="Pilih Operator", key="m" + k); jn = y.selectbox("Jenis Strategi", list(KP.JENIS), index=None, placeholder="Pilih Jenis", key="j" + k)
                x, y = st.columns(2); lk = x.selectbox("Lokasi", ["CIRCLE JAVA"] + sorted(B.K.index), format_func=lok, key="l" + k); tg = y.date_input("Tanggal Terlihat", date.today(), max_value=date.today(), format="DD/MM/YYYY", key="t" + k)
                x, y = st.columns([1.4, 1], vertical_alignment="bottom"); pr = x.date_input("Masa Berlaku (Boleh Kosong)", (), format="DD/MM/YYYY", key="r" + k); pt = y.checkbox("Masukkan ke PPT", True, key="q" + k)
            isi.append((u, cap.strip(), mk, jn, lk, tg, pr, pt)); st.divider()
        if st.button(f"Simpan {len(isi)} Temuan", type="primary"):
            kur = [i for i, z in enumerate(isi, 1) if not (z[1] and z[2] and z[3])]
            if kur: st.error("Lengkapi caption, operator, dan jenis strategi untuk foto nomor " + ", ".join(map(str, kur)) + "."); return
            rows = []
            for u, cap, mk, jn, lk, tg, pr, pt in isi:
                try: nm = KP.simpan_foto(u.getvalue())
                except Exception: st.error(f"{u.name} tidak bisa dibaca sebagai foto."); return
                rows.append(dict(asal="Foto", merek=mk, jenis=jn, judul="", caption_en=cap, tanggal=pd.Timestamp(tg), mulai=pd.Timestamp(pr[0]) if len(pr) else pd.NaT, selesai=pd.Timestamp(pr[1]) if len(pr) > 1 else pd.NaT,
                                 lokasi=lk, sumber="Temuan Lapangan", url="", foto=nm, ppt=pt))
            KP.add(pd.DataFrame(rows)); S["fx"] += 1; S["pesan"] = f"{len(rows)} temuan tersimpan dan masuk ke linimasa."; st.rerun()


def render(B):
    G = B.gerak; ak = G[G.status == "Berjalan"] if len(G) else G
    if len(G):
        t = G.jenis.value_counts(); o = G.operator.value_counts()
        j = f"{len(ak)} strategi kompetitor sedang berjalan" if len(ak) else f"{len(G)} strategi kompetitor terpantau"
        sub = f"Paling banyak dipakai: {t.index[0].lower()}. Paling aktif: {op(o.index[0])}. Berdasarkan temuan yang tersimpan dalam 2 bulan terakhir."
    else: j, sub = "Belum ada strategi kompetitor yang tercatat", "Mulai dengan Scraping Web atau Unggah Foto."
    head("Kompetitor", j, sub)
    if m := S.pop("pesan", None): st.success(m)
    if B.R is not None:
        c = st.columns(3)
        for x, o in zip(c, ("TELKOMSEL", "XLSF")):
            k = B.R[(B.R.naik == o) & (B.R.naik_pp >= .2)]
            kpi(x, op(o), f"{int((G.operator == o).sum()) if len(G) else 0} strategi", ("Paling naik di " + ", ".join(k.nama)) if len(k) else "Tidak menonjol di klaster mana pun", "r" if len(k) else "", OPC[o])
        if len(G): kpi(c[2], "Cara yang paling sering dipakai", G.jenis.value_counts().index[0], f"{int(G.jenis.value_counts().iloc[0])} dari {len(G)} temuan")
        else: kpi(c[2], "Cara yang paling sering dipakai", "–", "Belum ada temuan")
        st.write("")
    m = st.segmented_control("Menu Kompetitor", ["Linimasa", "Scraping Web", "Unggah Foto"], default="Linimasa", label_visibility="collapsed", key="mk") or "Linimasa"
    if m == "Linimasa": linimasa(B, G) if len(G) else None
    elif m == "Scraping Web": web(B)
    else: foto(B)
    st.write("")
    with didapat():
        st.markdown(f"""- **Scraping Web** membaca berita lewat umpan RSS dan halaman promo resmi, lalu mengenali operator, jenis strategi, dan masa berlakunya dari teks. Hasilnya bisa salah baca, jadi selalu diperiksa sebelum disimpan.
- **Tanggal** adalah tanggal terbit atau tanggal terlihat di lapangan. Yang lebih lama dari {KP.HARI} hari disembunyikan, kecuali masih berjalan.
- **Paling naik di** diambil dari data market share yang diunggah, jadi ikut berubah saat data berganti.
- Strategi yang berjalan bersamaan dengan turunnya share belum tentu penyebabnya.""")
