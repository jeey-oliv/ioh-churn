"""Kebutuhan pelanggan baru = menutup churn + menjaga share + menaikkan share.

base_akhir   = base_awal + pelanggan baru − churn        (berlaku sama untuk IOH dan kompetitor)
base_target  = share_target / (1 − share_target) × base_kompetitor_akhir
Pelanggan baru dihitung sebagai jumlah tetap per minggu yang membawa base IOH tepat ke base_target,
sambil memperhitungkan bahwa pelanggan baru pun bisa churn sebelum periode berakhir.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def ga_needed(base0, rate, target, n):
    """rate: laju churn mingguan (tetap). Mengembalikan total pelanggan baru selama n minggu."""
    s = 1 - rate
    tail = np.where(rate > 0, (1 - s ** n) / np.where(rate > 0, rate, 1), n)
    return np.maximum((target - base0 * s ** n) / tail, 0) * n


def build(P: pd.DataFrame, future: pd.DatetimeIndex, churn_rate_f: float, churn_rate_now: float,
          target_pp: float, mult: pd.Series, w=8) -> dict:
    """P: panel kabupaten sampai batas data. mult: bobot pertumbuhan per kabupaten (0 = hanya bertahan)."""
    n = len(future)
    last = P.date.max()
    rec = P[P.date > last - pd.Timedelta(days=7 * w)]
    b = P[P.date == last].set_index("kab")
    m = rec.groupby("kab")[["ga", "churn", "base", "mkt_ga", "mkt_churn"]].mean()
    K = pd.DataFrame({"region": b.region, "area": b.area, "base": b.base, "komp": b.mkt_base - b.base})
    K["share"] = K.base / (K.base + K.komp).replace(0, np.nan)
    adj = churn_rate_f / churn_rate_now if churn_rate_now else 1.0      # penyesuaian bila model bukan rata-rata 8 minggu
    K["rate"] = (m.churn / m.base.replace(0, np.nan)).fillna(0) * adj
    K["laju"] = m.ga * n
    K["komp_akhir"] = (K.komp + ((m.mkt_ga - m.ga) - (m.mkt_churn - m.churn)) * n).clip(lower=0)
    s = K.share.fillna(0)
    K["target_jaga"] = np.where(K.base > 0, s / (1 - s).clip(lower=.01) * K.komp_akhir, 0)

    b0, k1 = K.base.sum(), K.komp_akhir.sum()
    s0 = b0 / (b0 + K.komp.sum())
    s1 = min(s0 + target_pp / 100, .99)
    tgt = s1 / (1 - s1) * k1
    grow = tgt - K.target_jaga.sum()
    wt = K.komp * mult.reindex(K.index).fillna(0)
    if wt.sum() <= 0:
        wt = K.komp
    K["target"] = (K.target_jaga + grow * wt / wt.sum()).clip(lower=0)
    K["share_target"] = K.target / (K.target + K.komp_akhir).replace(0, np.nan)
    # tiga komponen
    K["g_churn"] = ga_needed(K.base, K.rate, K.base, n)
    K["g_total"] = ga_needed(K.base, K.rate, K.target, n)
    K["g_jaga"] = ga_needed(K.base, K.rate, K.target_jaga, n)
    K["ekstra"] = K.g_total - K.laju
    K["ekstra_pct"] = K.ekstra / K.laju.replace(0, np.nan)
    # kewajaran data: base pasar melonjak jauh dari rata-rata circle
    old = P[P.date == last - pd.Timedelta(days=91)].set_index("kab").mkt_base
    if len(old):
        gr = b.mkt_base / old.replace(0, np.nan) - 1
        K["cek_data"] = (gr - (b.mkt_base.sum() / old.sum() - 1)).abs() > .10
        K["pasar_13mg"] = gr
    else:
        K["cek_data"], K["pasar_13mg"] = False, np.nan
    T = dict(base=b0, share=s0, share_target=s1, target=tgt, komp=K.komp.sum(), komp_akhir=k1, n=n,
             churn=K.g_churn.sum(), jaga=K.g_jaga.sum() - K.g_churn.sum(), naik=K.g_total.sum() - K.g_jaga.sum(),
             total=K.g_total.sum(), laju=K.laju.sum(), tanpa_aksi=(b0 + (m.ga - m.churn).sum() * n))
    T["ekstra"] = T["total"] - T["laju"]
    T["share_tanpa_aksi"] = T["tanpa_aksi"] / (T["tanpa_aksi"] + k1)
    # per bulan, sesuai jumlah minggu
    mo = pd.Series(1, index=future).groupby(future.to_period("M")).sum()
    M = pd.DataFrame({"minggu": mo.values}, index=mo.index.to_timestamp())
    for k in ("total", "laju", "churn", "ekstra"):
        M[k] = T[k] / n * M.minggu
    M["share_target"] = s0 + (s1 - s0) * M.minggu.cumsum() / n
    return dict(K=K, T=T, M=M)


def notebook_versions(P, n_months, target_pp):
    """Rumus dua notebook awal (data bulanan, rata-rata 3 bulan berulang), sebagai pembanding di halaman metode."""
    g = P.groupby("date")[["base", "ga", "churn", "mkt_base"]].sum()
    g["komp"] = g.mkt_base - g.base
    mo = g.groupby(g.index.to_period("M"))
    B, C, ch = mo.base.last(), mo.komp.last(), mo.churn.sum()
    if len(B) < 5:
        return None

    def ma(x, n):
        h = list(x.tail(3))
        for _ in range(n):
            h.append(np.mean(h[-3:]))
        return h[3:]
    s1 = B.iloc[-1] / (B.iloc[-1] + C.iloc[-1]) + target_pp / 100
    churn = sum(ma(ch, n_months))
    ends = {"Kompetitor dianggap datar": ma(C, n_months)[-1],
            "Kompetitor mengikuti tren base": C.iloc[-1] + sum(ma(C.diff().dropna(), n_months))}
    return {k: s1 / (1 - s1) * v - B.iloc[-1] + churn for k, v in ends.items()}


def backtest_accounting(P, brk, H=13):
    """Rumus mana yang paling tepat menghitung share 13 minggu kemudian bila pelanggan baru & churn diketahui?
    Semua deret disetarakan dulu ke skala data terbaru."""
    g = P.groupby("date")[["base", "ga", "churn", "mkt_base", "mkt_ga", "mkt_churn"]].sum()
    pre = (g.index < brk["date"]) if brk else np.zeros(len(g), bool)

    def side(b, ga, ch, f):
        k = lambda c: np.where(pre, f[c], 1) if f else 1
        B = b * k("base")
        return B, (ga / b * k("ga") - ch / b * k("churn")) * B
    fac = brk["fac"] if brk else {"ioh": None, "komp": None}
    B, net = side(g.base, g.ga, g.churn, fac["ioh"])
    C, netc = side(g.mkt_base - g.base, g.mkt_ga - g.ga, g.mkt_churn - g.churn, fac["komp"])
    rows = []
    for o in range(30, len(g) - H + 1, 2):
        c0 = C.iloc[o - 1]
        i1 = B.iloc[o - 1] + net.iloc[o:o + H].sum()
        act = B.iloc[o + H - 1] / (B.iloc[o + H - 1] + C.iloc[o + H - 1])
        rows.append([i1 / (i1 + k) - act for k in (c0 + netc.iloc[o:o + H].sum(), c0, 2 * c0 - C.iloc[o - 14])])
    if len(rows) < 6:
        return None
    E = pd.DataFrame(rows, columns=["Pelanggan baru − churn untuk semua operator (dipakai)", "Kompetitor dianggap datar",
                                    "Kompetitor mengikuti tren base"]) * 100
    return pd.DataFrame({"Rata-rata meleset (poin)": E.abs().mean(), "Bias (poin)": E.mean()})
