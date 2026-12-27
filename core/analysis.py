"""Satu pintu perhitungan. Dashboard dan PPT membaca hasil yang sama dari sini."""
from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pandas as pd

from . import cluster as C, data as D, forecast as F, intel, quality, strategy as S, target as T


def prepare(bundle, horizon_months=3):
    """Bagian berat yang tidak bergantung pada target: forecast, klaster, kualitas."""
    L = bundle.long
    ops = set(L.operator)
    if not ops & set(D.FOCUS):
        raise ValueError("Operator INDOSAT / HUTCHISON tidak ditemukan di data.")
    if not ops - set(D.FOCUS):
        raise ValueError("Data kompetitor tidak ditemukan, jadi market share tidak bisa dihitung.")
    cut = D.last_full_month(L)
    Lc = L[L.date.dt.to_period("M") <= cut]
    if Lc.date.nunique() < 13:
        raise ValueError("Data kurang dari 13 minggu. Minimal dibutuhkan 3 bulan penuh.")
    last = Lc.date.max()
    end = (cut + horizon_months).end_time
    future = pd.date_range(last + pd.Timedelta(days=7), end, freq="7D")
    P = D.build_panel(Lc)
    brk = D.detect_break(Lc)
    g = P.groupby("date")[["base", "ga", "churn", "mkt_base", "mkt_ga", "mkt_churn"]].sum()
    pre = (g.index < brk["date"]) if brk else np.zeros(len(g), bool)
    k = brk["factors"] if brk else {"churn_rate": 1, "ga_rate": 1}
    rc = (g.churn / g.base) * np.where(pre, k["churn_rate"], 1)
    rg = (g.ga / g.base) * np.where(pre, k["ga_rate"], 1)
    fc, fg = F.forecast_rate(rc, future), F.forecast_rate(rg, future)

    # bulanan per grup operator
    grp = Lc.operator.map(lambda o: "IOH" if o in D.FOCUS else "XLSF" if o in ("XL", "SMARTFREN") else o)
    w = Lc.assign(grp=grp, ym=Lc.date.dt.to_period("M"))
    fl = w.groupby(["ym", "grp"])[["ga", "churn"]].sum()
    bs = w[w.date == w.groupby("ym").date.transform("max")].groupby(["ym", "grp"]).base.sum()
    MO = fl.join(bs).reset_index()
    for c in ("base", "ga", "churn"):
        MO[c + "_sh"] = MO[c] / MO.groupby("ym")[c].transform("sum")
    MO["month"] = MO.ym.dt.to_timestamp()

    # klaster
    W = min(26, P.date.nunique())
    feat = C.build_features(P, Lc, D.FOCUS, brk, True, W=W)
    out = R = None
    info = {}
    E = feat[feat.eligible]
    if len(E) >= 20:
        Z, _, _ = C.preprocess(E, C.DEFAULT_FEATS, 2.5, "Standard")
        sc = C.scan_k(Z, algos=["K-Means"])
        sbk = C.stability_by_k(Z, sc)
        kk = C.recommend_actionable(sbk)
        out, _, _, ev = C.run_clustering(feat, C.DEFAULT_FEATS, "K-Means", kk, 2.5, "Standard")
        rec = g.tail(13).sum()
        circ = dict(ms=g.base.iloc[-1] / g.mkt_base.iloc[-1], churn=rec.churn / rec.base, soga=rec.ga / rec.mkt_ga)
        R = S.assign(S.profile(out, P, Lc, W), circ).sort_values("base", ascending=False)
        out["nama"] = out.cluster.map(R.nama)
        info = dict(k=kk, table=sbk, ev=ev, n=len(E), circle=circ)
    q = quality.run(bundle, cut)
    acc = T.backtest_accounting(P, brk)
    return SimpleNamespace(bundle=bundle, L=Lc, P=P, g=g, cut=cut, last=last, last_raw=L.date.max(), future=future, brk=brk, fc=fc, fg=fg,
                           months=MO, feat=feat, out=out, R=R, info=info, q=q, acc=acc, W=W,
                           hz=[m.to_timestamp() for m in pd.period_range(cut + 1, cut + horizon_months, freq="M")])


def finish(A, target_pp=1.0, bobot: dict | None = None):
    """Bagian ringan: target, strategi, dan harga. Dihitung ulang tiap target digeser."""
    R = A.R
    if R is not None:
        w = R.nama.map(lambda n: (bobot or {}).get(n)).astype(float).fillna(R.bobot)
        mult = A.out.cluster.map(w)
    else:
        mult = pd.Series(1.0, index=A.P.kab.unique())
    now = (A.g.churn / A.g.base).tail(8).mean()
    t = T.build(A.P, A.future, float(A.fc.mean.mean()), float(now), target_pp, mult)
    K, X = t["K"], t["T"]
    K["klaster"] = A.out.nama.reindex(K.index).fillna("Data terbatas") if A.out is not None else "–"
    # siapa yang naik di tiap kabupaten
    ds = np.sort(A.P.date.unique())[-A.W:]
    s = lambda dd: (lambda x: x.div(x.sum(axis=1).replace(0, np.nan), axis=0))(
        A.L[A.L.date.isin(dd)].groupby(["kab", "operator"]).base.sum().unstack(fill_value=0))
    d = (s(ds[-4:]) - s(ds[:4])) * 100
    oth = [c for c in d.columns if c not in D.FOCUS]
    K["share_delta"] = d[[c for c in d if c in D.FOCUS]].sum(axis=1, min_count=1)
    ok = d[oth].notna().any(axis=1)
    K["naik"] = d.loc[ok, oth].idxmax(axis=1)
    K["naik_pp"] = d[oth].max(axis=1)
    e = np.sqrt((X["churn"] * A.fc.err80) ** 2 + (X["laju"] * A.fg.err80) ** 2)
    X["ekstra_lo"], X["ekstra_hi"] = max(X["ekstra"] - e, 0), X["ekstra"] + e
    price = intel.load()
    aksi = {}
    if R is not None:
        agg = K.groupby("klaster")[["ekstra", "g_total", "laju"]].sum()
        for _, r in R.iterrows():
            aksi[r.nama] = S.actions(r, A.info["circle"], intel.gap_text(price, r.lawan) if len(price) else None,
                                     bool(A.q.get("pasif")), {})
        R = R.join(agg, on="nama")
    B = SimpleNamespace(**vars(A))
    B.R, B.K, B.T, B.M, B.aksi, B.price, B.target_pp = R, K.sort_values("ekstra", ascending=False), X, t["M"], aksi, price, target_pp
    B.nb = T.notebook_versions(A.P, len(A.hz), target_pp)
    return B


def checklist(A) -> list[tuple[bool, str, str]]:
    b, q = A.bundle, A.q
    n = len(intel.load())
    return [
        (True, "Market share, pelanggan baru, dan churn", f"{A.P.kab.nunique()} kabupaten/kota, {A.L.date.nunique()} minggu"),
        (A.out is not None, "Klaster dan strategi", f"{A.info.get('n', 0)} kabupaten layak dikelompokkan" if A.out is not None else "butuh minimal 20 kabupaten dengan data cukup"),
        ("rgu" in q, "RGU90D dan RGU30D", "terbaca" if "rgu" in q else "file RGU tidak ada, analisis pelanggan aktif dilewati"),
        ("tenure" in q, "Pembelian paket menurut lama berlangganan", "terbaca" if "tenure" in q else "tidak ada, bagian ini dilewati"),
        ("bulanan" in q, "Pendapatan, VLR, dan pembelian paket bulanan", "terbaca" if "bulanan" in q else "tidak ada, bagian ini dilewati"),
        (n > 0, "Harga paket kompetitor", f"{n} catatan harga" if n else "kosong, strategi memakai klaster dan pergeseran share saja"),
    ]
