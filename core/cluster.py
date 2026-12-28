"""Segmentasi kabupaten/kota berdasarkan KARAKTERISTIK (bukan letak geografis).

Alur yang dipakai (dan dapat diaudit di dashboard):
  1. Rekayasa fitur dari deret mingguan (jendela W minggu terakhir, sudah disesuaikan pergeseran level).
  2. Penyaringan kabupaten berdata tipis (base kecil / churn sering nol) agar tidak mencemari cluster.
  3. Pra-pemrosesan: winsorizing -> penskalaan (Robust/Standard) -> (opsional) PCA.
  4. Perbandingan algoritma (K-Means, GMM, Hierarki-Ward) x jumlah cluster K dengan indeks validasi internal
     (Silhouette, Calinski-Harabasz, Davies-Bouldin, BIC untuk GMM).
  5. Validasi stabilitas: subsampling berulang (ARI & Jaccard per cluster, Hennig 2007), kesepakatan antar-algoritma,
     sensitivitas terhadap pilihan fitur / penskalaan / winsorizing.
"""
from __future__ import annotations

import warnings

import numpy as np
import pandas as pd
from scipy.stats import theilslopes
from sklearn.cluster import AgglomerativeClustering, KMeans
from sklearn.decomposition import PCA
from sklearn.metrics import (adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_samples,
                             silhouette_score)
from sklearn.mixture import GaussianMixture
from sklearn.preprocessing import RobustScaler, StandardScaler

warnings.filterwarnings("ignore")

FEATURES = {
    "size_log":    ("Skala base (log10)", "Ukuran pasar pelanggan operator fokus", True),
    "ms":          ("Market share", "Base fokus / total base semua operator", True),
    "ms_delta":    ("Δ Market share (pp)", "Perubahan MS dari awal ke akhir jendela", True),
    "churn_rate":  ("Churn mingguan (median)", "Churn / base, median jendela", True),
    "churn_trend": ("Tren churn (relatif)", "Kemiringan Theil–Sen × W / median", True),
    "churn_vol":   ("Volatilitas churn", "MAD/median (CV robust)", False),
    "ga_rate":     ("GA mingguan (median)", "Gross add / base, median jendela", False),
    "net_rate":    ("Net add rate", "GA rate − churn rate", True),
    "acq_index":   ("Indeks akuisisi (SOGA/MS)", ">1: merebut pelanggan baru lebih besar dari porsi base", False),
    "leak_index":  ("Indeks kebocoran (churn share/MS)", ">1: porsi churn industri lebih besar dari porsi base", False),
    "comp_share":  ("Pangsa pesaing terkuat", "MS operator non-fokus terbesar di kabupaten tsb", False),
    "hhi":         ("Konsentrasi pasar (HHI)", "Σ pangsa² semua operator", False),
}
DEFAULT_FEATS = [k for k, v in FEATURES.items() if v[2]]


def _slope_rel(y: np.ndarray, W: int) -> float:
    y = y[np.isfinite(y)]
    if len(y) < 8 or np.median(y) <= 0:
        return np.nan
    sl = theilslopes(y, np.arange(len(y)))[0]
    return float(sl * W / np.median(y))


def build_features(panel: pd.DataFrame, long: pd.DataFrame, focus: list[str], brk: dict | None, shift: bool = True,
                   W: int = 26, min_base: float = 5000, max_zero_churn: float = 0.25) -> pd.DataFrame:
    dates = np.sort(panel.date.unique())
    win = dates[-W:]
    P = panel[panel.date.isin(win)]
    piv = lambda c: P.pivot(index="date", columns="kab", values=c)
    base, ga, ch = piv("base"), piv("ga"), piv("churn")
    mb, mga, mch = piv("mkt_base"), piv("mkt_ga"), piv("mkt_churn")
    cr = ch / base.replace(0, np.nan)
    gr = ga / base.replace(0, np.nan)
    ms = base / mb.replace(0, np.nan)
    if shift and brk is not None:
        f = brk["factors"]
        pre = cr.index < brk["date"]
        cr = cr.mul(np.where(pre, f["churn_rate"], 1.0), axis=0)
        gr = gr.mul(np.where(pre, f["ga_rate"], 1.0), axis=0)
    F = pd.DataFrame(index=base.columns)
    F["base_last"] = base.tail(4).mean()
    F["size_log"] = np.log10(F["base_last"].clip(lower=1))
    F["ms"] = ms.median()
    F["ms_delta"] = (ms.tail(4).mean() - ms.head(4).mean()) * 100
    F["churn_rate"] = cr.median()
    F["churn_trend"] = cr.apply(lambda c: _slope_rel(c.values, W))
    F["churn_vol"] = cr.apply(lambda c: (np.median(np.abs(c - c.median())) * 1.4826 / c.median()) if c.median() > 0 else np.nan)
    F["ga_rate"] = gr.median()
    F["net_rate"] = F["ga_rate"] - F["churn_rate"]
    ms_mean = ms.mean().replace(0, np.nan)
    F["acq_index"] = (ga.sum() / mga.sum().replace(0, np.nan)) / ms_mean
    F["leak_index"] = (ch.sum() / mch.sum().replace(0, np.nan)) / ms_mean
    # pesaing terkuat & HHI dari data operator
    L = long[long.date.isin(dates[-4:])]
    sh = L.groupby(["kab", "operator"])["base"].mean().unstack(fill_value=0)
    sh = sh.div(sh.sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    others = [c for c in sh.columns if c not in focus]
    F["comp_share"] = sh[others].max(axis=1) if others else np.nan
    F["comp_name"] = sh[others].idxmax(axis=1).where(sh[others].max(axis=1) > 0, "") if others else ""
    F["hhi"] = (sh ** 2).sum(axis=1)
    F["zero_churn_frac"] = (ch == 0).mean()
    F["region"] = P.drop_duplicates("kab").set_index("kab")["region"]
    F["area"] = P.drop_duplicates("kab").set_index("kab")["area"]
    F["eligible"] = (F["base_last"] >= min_base) & (F["zero_churn_frac"] <= max_zero_churn) & F[DEFAULT_FEATS].notna().all(axis=1)
    F["alasan_keluar"] = np.where(F["base_last"] < min_base, "Base < ambang",
                          np.where(F["zero_churn_frac"] > max_zero_churn, "Churn sering nol (data tipis)",
                          np.where(~F[DEFAULT_FEATS].notna().all(axis=1), "Fitur tidak lengkap", "")))
    return F


# ----------------------------------------------------------------------------- pra-pemrosesan
def preprocess(F: pd.DataFrame, feats: list[str], winsor: float = 2.5, scaler: str = "Robust", pca_var: float | None = None):
    X = F[feats].astype(float).copy()
    if winsor > 0:
        lo, hi = X.quantile(winsor / 100), X.quantile(1 - winsor / 100)
        X = X.clip(lo, hi, axis=1)
    Z = (RobustScaler() if scaler == "Robust" else StandardScaler()).fit_transform(X.values)
    pca = None
    if pca_var:
        pca = PCA(n_components=pca_var, svd_solver="full").fit(Z)
        Z = pca.transform(Z)
    return Z, X, pca


def _fit(Z, algo: str, k: int, seed: int = 0):
    if algo == "K-Means":
        return KMeans(k, n_init=20, random_state=seed).fit_predict(Z)
    if algo == "GMM":
        return GaussianMixture(k, covariance_type="full", n_init=5, random_state=seed, reg_covar=1e-4).fit(Z).predict(Z)
    return AgglomerativeClustering(k, linkage="ward").fit_predict(Z)


ALGOS = ["K-Means", "GMM", "Hierarki (Ward)"]


def scan_k(Z, ks=range(2, 9), algos=ALGOS, min_frac=0.05):
    rows = []
    n = len(Z)
    for a in algos:
        for k in ks:
            if k >= n:
                continue
            try:
                lab = _fit(Z, a, k)
                if len(set(lab)) < 2:
                    continue
                sizes = np.bincount(lab)
                row = dict(Algoritma=a, K=k, Silhouette=silhouette_score(Z, lab),
                           CH=calinski_harabasz_score(Z, lab), DB=davies_bouldin_score(Z, lab),
                           min_cluster=int(sizes.min()), min_frac=float(sizes.min() / n))
                if a == "GMM":
                    row["BIC"] = GaussianMixture(k, covariance_type="full", n_init=3, random_state=0, reg_covar=1e-4).fit(Z).bic(Z)
                if a == "K-Means":
                    row["Inertia"] = KMeans(k, n_init=10, random_state=0).fit(Z).inertia_
                rows.append(row)
            except Exception:
                continue
    df = pd.DataFrame(rows)
    return df


def recommend_k(scan: pd.DataFrame, algo="K-Means", min_frac=0.05) -> tuple[int, pd.DataFrame]:
    d = scan[scan.Algoritma == algo].copy()
    d["ok"] = (d.min_frac >= min_frac) & (d.min_cluster >= 3)
    d["rank_sil"] = d.Silhouette.rank(ascending=False)
    d["rank_ch"] = d.CH.rank(ascending=False)
    d["rank_db"] = d.DB.rank(ascending=True)
    d["skor_rank"] = d[["rank_sil", "rank_ch", "rank_db"]].mean(axis=1)
    cand = d[d.ok] if d.ok.any() else d
    best = cand.sort_values(["skor_rank", "K"]).iloc[0]
    return int(best.K), d


def relabel(lab: np.ndarray) -> np.ndarray:
    """Beri nomor cluster 1..K berdasar ukuran (terbesar = 1) agar stabil lintas run."""
    order = pd.Series(lab).value_counts().index.tolist()
    mp = {o: i + 1 for i, o in enumerate(order)}
    return np.array([mp[x] for x in lab])


# ----------------------------------------------------------------------------- stabilitas & sensitivitas
def stability(Z, algo: str, k: int, B: int = 40, frac: float = 0.8, seed: int = 1):
    rng = np.random.default_rng(seed)
    ref = _fit(Z, algo, k)
    n = len(Z)
    aris, jac = [], {c: [] for c in range(k)}
    for b in range(B):
        idx = rng.choice(n, int(n * frac), replace=False)
        lab = _fit(Z[idx], algo, k, seed=b)
        aris.append(adjusted_rand_score(ref[idx], lab))
        for c in range(k):
            m = ref[idx] == c
            if m.sum() == 0:
                continue
            best = 0.0
            for c2 in set(lab):
                m2 = lab == c2
                best = max(best, (m & m2).sum() / (m | m2).sum())
            jac[c].append(best)
    sizes = pd.Series(ref).value_counts().index.tolist()
    mp = {o: i + 1 for i, o in enumerate(sizes)}
    jtab = pd.DataFrame({"Cluster": [mp[c] for c in range(k)],
                         "Jaccard rata-rata": [np.mean(v) if v else np.nan for v in jac.values()]}).sort_values("Cluster")
    return dict(ari_mean=float(np.mean(aris)), ari_sd=float(np.std(aris)), ari_all=aris, jaccard=jtab)


def agreement(Z, k: int, algos=ALGOS) -> pd.DataFrame:
    labs = {a: _fit(Z, a, k) for a in algos}
    M = pd.DataFrame([[adjusted_rand_score(labs[a], labs[b]) for b in algos] for a in algos], index=algos, columns=algos)
    return M


def feature_drop(F, feats, algo, k, winsor, scaler, pca_var=None) -> pd.DataFrame:
    Z0, _, _ = preprocess(F, feats, winsor, scaler, pca_var)
    ref = _fit(Z0, algo, k)
    rows = []
    for f in feats:
        sub = [x for x in feats if x != f]
        if len(sub) < 2:
            continue
        Z, _, _ = preprocess(F, sub, winsor, scaler, pca_var)
        rows.append((FEATURES.get(f, (f,))[0], adjusted_rand_score(ref, _fit(Z, algo, k))))
    return pd.DataFrame(rows, columns=["Fitur dihapus", "ARI vs referensi"]).sort_values("ARI vs referensi")


def setting_sensitivity(F, feats, algo, k, winsor, scaler) -> pd.DataFrame:
    Z0, _, _ = preprocess(F, feats, winsor, scaler)
    ref = _fit(Z0, algo, k)
    variants = [("Penskalaan", "Standard" if scaler == "Robust" else "Robust", dict(winsor=winsor, scaler="Standard" if scaler == "Robust" else "Robust")),
                ("Winsorizing", "0% (tanpa)", dict(winsor=0.0, scaler=scaler)),
                ("Winsorizing", "5%", dict(winsor=5.0, scaler=scaler)),
                ("Reduksi dimensi", "PCA 90% varians", dict(winsor=winsor, scaler=scaler, pca_var=0.90)),
                ("Algoritma", "K-Means" if algo != "K-Means" else "Hierarki (Ward)", None),
                ("Jumlah cluster", f"K = {k+1}", "k+1"), ("Jumlah cluster", f"K = {max(k-1, 2)}", "k-1")]
    rows = []
    for fac, name, kw in variants:
        try:
            if kw is None:
                alt = "K-Means" if algo != "K-Means" else "Hierarki (Ward)"
                lab = _fit(Z0, alt, k)
            elif isinstance(kw, str):
                lab = _fit(Z0, algo, k + 1 if kw == "k+1" else max(k - 1, 2))
            else:
                Z, _, _ = preprocess(F, feats, **kw)
                lab = _fit(Z, algo, k)
            rows.append((fac, name, adjusted_rand_score(ref, lab)))
        except Exception:
            continue
    return pd.DataFrame(rows, columns=["Faktor", "Variasi", "ARI vs referensi"])


def verdict(ari: float) -> tuple[str, str]:
    if ari >= 0.80: return "Sangat stabil", "ok"
    if ari >= 0.60: return "Cukup stabil", ""
    if ari >= 0.40: return "Kurang stabil", "warn"
    return "Tidak stabil — struktur cluster lemah (data cenderung kontinu)", "risk"


def run_clustering(F: pd.DataFrame, feats: list[str], algo: str, k: int, winsor: float, scaler: str, pca_var=None):
    E = F[F.eligible]
    Z, Xw, pca = preprocess(E, feats, winsor, scaler, pca_var)
    lab = relabel(_fit(Z, algo, k))
    out = E.copy()
    out["cluster"] = lab
    out["silhouette"] = silhouette_samples(Z, lab)
    # koordinat 2D untuk visualisasi (PCA pada ruang fitur terskala, terlepas dari pca_var)
    Z2, _, _ = preprocess(E, feats, winsor, scaler, None)
    p2 = PCA(2).fit(Z2)
    c = p2.transform(Z2)
    out["pc1"], out["pc2"] = c[:, 0], c[:, 1]
    load = pd.DataFrame(p2.components_.T, index=[FEATURES[f][0] for f in feats], columns=["PC1", "PC2"])
    return out, Z, load, p2.explained_variance_ratio_


def correlation_warning(F, feats, thr=0.8):
    C = F[F.eligible][feats].corr(method="spearman")
    pairs = [(FEATURES[a][0], FEATURES[b][0], C.loc[a, b]) for i, a in enumerate(feats) for b in feats[i + 1:] if abs(C.loc[a, b]) >= thr]
    return C, pairs


def stability_by_k(Z, scan: pd.DataFrame, algo="K-Means", ks=range(2, 8), B=20) -> pd.DataFrame:
    rows = []
    d = scan[scan.Algoritma == algo].set_index("K")
    for k in ks:
        if k not in d.index:
            continue
        st = stability(Z, algo, k, B=B)
        rows.append(dict(K=k, Silhouette=d.loc[k, "Silhouette"], min_cluster=int(d.loc[k, "min_cluster"]),
                         min_frac=float(d.loc[k, "min_frac"]), ARI=st["ari_mean"], min_Jaccard=float(st["jaccard"]["Jaccard rata-rata"].min())))
    return pd.DataFrame(rows)


def recommend_actionable(sbk: pd.DataFrame, ari_min=0.75, jac_min=0.60, sil_min=0.25, frac_min=0.05, kmax=6):
    """K 'aksi' = K terbesar (<=kmax) yang masih lolos ambang stabilitas & kualitas -> segmentasi paling kaya yang tetap bisa dipercaya."""
    ok = sbk[(sbk.ARI >= ari_min) & (sbk.min_Jaccard >= jac_min) & (sbk.Silhouette >= sil_min) & (sbk.min_frac >= frac_min) & (sbk.K <= kmax)]
    return int(ok.K.max()) if len(ok) else int(sbk.sort_values(["ARI"], ascending=False).iloc[0].K)
