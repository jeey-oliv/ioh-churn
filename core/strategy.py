"""Klaster -> peran -> lawan -> aksi. Semua aturan tertulis di sini dan bisa diubah."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .fmt import num, op, pct, pp

# peran: (bobot pertumbuhan, warna, tujuan)
PERAN = {
    "Benteng IOH": (1.0, "#FCB813", "Jaga keunggulan dan naikkan nilai per pelanggan tanpa diskon massal."),
    "Benteng Terancam": (1.3, "#E60012", "Hentikan penurunan share di wilayah besar sebelum churn ikut melonjak."),
    "Rawan Tergerus": (1.2, "#F0803C", "Tahan pelanggan yang goyah dan rebut kembali pangsa pelanggan baru."),
    "Pasar Berimbang": (1.0, "#5B8DB8", "Cari celah harga dan kanal untuk naik satu tingkat."),
    "Wilayah Lawan, Bocor": (0.5, "#6E5A8A", "Perbaiki kualitas akuisisi dulu, baru menambah volume."),
    "Wilayah Lawan, Peluang": (0.7, "#3E8E7E", "Tumbuh selektif di titik yang sudah terbukti menerima IOH."),
}


def profile(out: pd.DataFrame, P: pd.DataFrame, long: pd.DataFrame, W=26) -> pd.DataFrame:
    dates = np.sort(P.date.unique())[-W:]
    L = long[long.date.isin(dates)].copy()
    L["cluster"] = L.kab.map(out.cluster)
    L = L.dropna(subset=["cluster"])
    a = L[L.date.isin(dates[-4:])].groupby(["cluster", "operator"])[["base"]].sum().base.unstack(fill_value=0)
    z = L[L.date.isin(dates[:4])].groupby(["cluster", "operator"])[["base"]].sum().base.unstack(fill_value=0)
    a, z = a.div(a.sum(axis=1), axis=0), z.div(z.sum(axis=1), axis=0)
    ioh = [c for c in a.columns if c in ("INDOSAT", "HUTCHISON")]
    oth = [c for c in a.columns if c not in ioh]
    Q = P[P.date.isin(dates[-13:])].copy()
    Q["cluster"] = Q.kab.map(out.cluster)
    q = Q.dropna(subset=["cluster"]).groupby("cluster")[["base", "ga", "churn", "mkt_base", "mkt_ga", "mkt_churn"]].sum()
    R = pd.DataFrame({
        "n_kab": out.groupby("cluster").size(), "base": out.groupby("cluster").base_last.sum(),
        "ms": a[ioh].sum(axis=1), "ms_delta": (a[ioh].sum(axis=1) - z[ioh].sum(axis=1)) * 100,
        "churn": q.churn / q.base, "ga": q.ga / q.base, "soga": q.ga / q.mkt_ga, "churn_share": q.churn / q.mkt_churn,
        "churn_trend": out.groupby("cluster").churn_trend.median()})
    d = (a[oth] - z[oth]) * 100
    R["penguasa"], R["penguasa_ms"] = a[oth].idxmax(axis=1), a[oth].max(axis=1)
    R["naik"], R["naik_pp"] = d.idxmax(axis=1), d.max(axis=1)
    R["lawan"] = np.where(R.naik_pp >= .2, R.naik, R.penguasa)
    R["share_base"] = R.base / R.base.sum()
    for c in d:
        R["d_" + c] = d[c]
    return R


def assign(R: pd.DataFrame, circle: dict) -> pd.DataFrame:
    R = R.copy()
    role = []
    for _, r in R.iterrows():
        if r.penguasa_ms >= .60 or r.ms < circle["ms"] * .5:
            x = "Wilayah Lawan, Bocor" if r.ms_delta <= -.3 else "Wilayah Lawan, Peluang"
        elif r.ms >= circle["ms"] * .95:
            x = "Benteng Terancam" if r.ms_delta <= -.5 else "Benteng IOH"
        elif r.ms_delta <= -.3:
            x = "Rawan Tergerus"
        else:
            x = "Pasar Berimbang"
        role.append(x)
    R["peran"] = role
    nama, seen = [], {}
    for x in role:
        seen[x] = seen.get(x, 0) + 1
        nama.append(x if role.count(x) == 1 else f"{x} {seen[x]}")
    R["nama"] = nama
    R["bobot"] = [PERAN[x][0] for x in role]
    R["warna"] = [PERAN[x][1] for x in role]
    R["tujuan"] = [PERAN[x][2] for x in role]
    return R


def actions(r: pd.Series, circle: dict, harga: tuple | None, pasif: bool, target: dict) -> list[dict]:
    """Aksi dipilih dari kondisi klaster. Tiap aksi membawa alasan berupa angka dan cara mengukurnya."""
    A = []
    lw = op(r.lawan)
    harga, rasio = harga or (None, None)
    besar = r.ms >= circle["ms"] * .95

    def add(prio, aksi, alasan, ukur, waktu):
        A.append(dict(prio=prio, aksi=aksi, alasan=alasan, ukur=ukur, waktu=waktu))
    if r.churn >= circle["churn"] * 1.15:
        add(1, "Tawarkan perpanjangan sebelum masa aktif habis",
            f"Churn {pct(r.churn, 2)} per minggu, di atas rata-rata circle {pct(circle['churn'], 2)}.",
            "Churn mingguan dan persentase penawaran yang diambil", "0–30 hari")
    if r.ms_delta <= -.3 and r.naik_pp >= .2:
        add(1, f"Buat penawaran tandingan untuk {op(r.naik)}",
            f"Share IOH {pp(r.ms_delta)} dalam 26 minggu, sementara {op(r.naik)} {pp(r.naik_pp)}." + (f" {harga}" if harga else ""),
            "Perubahan share dan pangsa pelanggan baru", "0–45 hari")
    elif harga and rasio < .95:
        add(3, f"Tonjolkan harga IOH yang lebih hemat dari {lw}", harga, "Penjualan paket yang dipromosikan", "0–30 hari")
    elif harga:
        add(3, f"Uji paket tandingan {lw} di beberapa kabupaten dulu", harga, "Penjualan paket uji dibanding kabupaten pembanding", "30–60 hari")
    if r.soga < r.ms - .005:
        add(2, "Perkuat outlet dan kanvasing di kabupaten prioritas",
            f"Pangsa pelanggan baru {pct(r.soga)}, lebih rendah dari share {pct(r.ms)}. Kalau dibiarkan, share akan turun.",
            "Pangsa pelanggan baru dan outlet aktif", "0–60 hari")
    elif r.soga > r.ms + .02 and r.churn >= circle["churn"] * 1.15:
        add(2, "Dampingi pelanggan baru di 90 hari pertama",
            f"Pangsa pelanggan baru {pct(r.soga)} sudah di atas share {pct(r.ms)}, tapi banyak yang pergi lagi.",
            "Pelanggan baru yang masih aktif di hari ke-30 dan ke-90", "0–90 hari")
    elif r.soga > r.ms + .005:
        add(3, "Pertahankan kanal akuisisi yang sudah berhasil",
            f"Pangsa pelanggan baru {pct(r.soga)} di atas share {pct(r.ms)}.", "Pangsa pelanggan baru per kanal", "Berjalan")
    if r.peran.startswith("Wilayah Lawan"):
        add(3, "Pilih kantong yang jaringannya sudah kuat, jangan merata",
            f"{op(r.penguasa)} menguasai {pct(r.penguasa_ms, 0)} base. Cek kualitas jaringan sebelum menambah promo.",
            "Share per kecamatan prioritas dan keluhan jaringan", "30–90 hari")
    if r.churn_trend >= .05:
        add(2, "Cari penyebab kenaikan churn per paket dan kanal",
            f"Churn naik {pct(r.churn_trend, 0)} dalam 26 minggu terakhir.", "Daftar penyebab dengan angkanya", "0–14 hari")
    if besar and r.ms_delta > -.5:
        add(3, "Naikkan nilai pelanggan lewat paket keluarga dan hiburan",
            f"Share {pct(r.ms)} relatif stabil, jadi diskon besar tidak perlu.", "Pendapatan per pelanggan", "30–90 hari")
    if pasif and r.soga >= r.ms - .005:
        add(2, "Beri bonus saat pelanggan baru membeli paket kedua",
            "Pembelian paket oleh pelanggan baru (0–1 bulan) sedang turun di level region.", "Pembelian paket kedua dalam 30 hari", "0–30 hari")
    if len(A) < 2:
        add(4, "Pantau dan jalankan penawaran saat tanda bahaya muncul",
            "Tidak ada masalah menonjol. Bertindak bila share turun lebih dari 0,5 poin.", "Share dan churn mingguan", "Berjalan")
    return sorted(A, key=lambda a: a["prio"])[:4]


# ---------------------------------------------------------------- versi Inggris untuk PPT
NAMA_EN = {"Benteng IOH": "IOH Stronghold", "Benteng Terancam": "Stronghold at Risk", "Rawan Tergerus": "Eroding Market",
           "Pasar Berimbang": "Contested Market", "Wilayah Lawan, Bocor": "Rival Turf, Leaking", "Wilayah Lawan, Peluang": "Rival Turf, Opening",
           "Data terbatas": "Limited data"}
# awal kalimat aksi -> (aksi, ukuran keberhasilan). {op} diisi nama operator di akhir kalimat aslinya.
AKSI_EN = {
    "Tawarkan perpanjangan": ("Offer renewals before validity expires", "Weekly churn, offer take-up"),
    "Buat penawaran tandingan": ("Launch a counter-offer against {op}", "Market share, SOGA"),
    "Tonjolkan harga IOH": ("Promote IOH's lower price per GB vs {op}", "Sales of promoted packs"),
    "Uji paket tandingan": ("Pilot a rival-matching pack in selected areas", "Pilot vs control area sales"),
    "Perkuat outlet": ("Strengthen outlets in priority areas", "SOGA, active outlets"),
    "Dampingi pelanggan baru": ("Onboard new customers for 90 days", "Day-30 and day-90 active rate"),
    "Pertahankan kanal": ("Keep investing in channels that already win", "SOGA by channel"),
    "Pilih kantong": ("Focus on pockets with strong network coverage", "Share in focus districts"),
    "Cari penyebab": ("Diagnose rising churn by pack and channel", "Ranked list of churn drivers"),
    "Naikkan nilai": ("Upsell family and entertainment bundles", "Revenue per customer"),
    "Beri bonus": ("Reward new customers on their second pack", "Second-pack rate in 30 days"),
    "Pantau": ("Monitor and act on early warning signs", "Weekly share and churn"),
}


def nama_en(n: str) -> str:
    for k in sorted(NAMA_EN, key=len, reverse=True):
        if str(n).startswith(k):
            return NAMA_EN[k] + str(n)[len(k):]
    return str(n)


def aksi_en(a: dict) -> tuple[str, str, str]:
    w = a["waktu"].replace("hari", "days").replace("Berjalan", "Ongoing")
    for k, (t, u) in AKSI_EN.items():
        if a["aksi"].startswith(k):
            return t.replace("{op}", a["aksi"].replace(" untuk ", " dari ").split(" dari ")[-1]), u, w
    return a["aksi"], a["ukur"], w          # aksi baru yang belum diterjemahkan tetap tampil apa adanya
