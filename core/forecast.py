"""Prediksi laju mingguan (churn & pelanggan baru) untuk 3 bulan ke depan.

Prinsip: cara sederhana (rata-rata 8 minggu) adalah patokan. Model lain dipakai HANYA bila galat uji mundurnya
minimal 10% lebih kecil. Rentang prediksi diambil dari kesalahan nyata pada uji mundur, bukan asumsi rumus.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .data import clean_outliers


def _mean(w):
    return lambda y, h: np.repeat(y[-w:].mean(), h)


def _drift(y, h):
    k = min(26, len(y) - 1)
    return y[-1] + (y[-1] - y[-1 - k]) / k * np.cumsum(0.92 ** np.arange(1, h + 1))


def _theta(y, h):
    from statsmodels.tsa.forecasting.theta import ThetaModel
    return np.asarray(ThetaModel(pd.Series(y), period=1, deseasonalize=False).fit().forecast(h))


def _ar(y, h, lags=8):
    from sklearn.linear_model import Ridge
    mu, sd = y.mean(), y.std() or 1.0
    z = (y - mu) / sd
    X = np.column_stack([z[i:len(z) - lags + i] for i in range(lags)])
    m = Ridge(alpha=3.0).fit(X, z[lags:])
    hist = list(z)
    for _ in range(h):
        hist.append(float(m.predict(np.array(hist[-lags:]).reshape(1, -1))[0]))
    return np.array(hist[-h:]) * sd + mu


PATOKAN = "Rata-rata 8 minggu"
MODELS = {PATOKAN: _mean(8), "Rata-rata 13 minggu": _mean(13), "Nilai terakhir": _mean(1),
          "Tren teredam": _drift, "Theta": _theta, "Autoregresi (AR)": _ar}


def _run(fn, y, h):
    try:
        out = np.asarray(fn(y, h), float)
        return np.clip(out, 0, None) if np.isfinite(out).all() else np.repeat(y[-8:].mean(), h)
    except Exception:
        return np.repeat(y[-8:].mean(), h)


@dataclass
class Forecast:
    hist: pd.Series
    outlier: pd.Series
    mean: pd.Series          # laju mingguan ke depan
    err80: float             # galat relatif total horizon, cakupan 80%
    model: str
    table: pd.DataFrame      # hasil uji mundur
    n_test: int
    coverage: float | None   # seberapa sering rentang 80% benar pada uji
    note: str = ""


def forecast_rate(raw: pd.Series, future: pd.DatetimeIndex, step=2, min_train=30) -> Forecast:
    H = len(future)
    y, flag = clean_outliers(raw)
    v = raw.values.astype(float)
    n = len(v)
    origins = list(range(min_train, n - H + 1, step))
    if len(origins) < 6:
        mu = pd.Series(np.repeat(y.values[-8:].mean(), H), index=future)
        return Forecast(y, flag, mu, 0.08, PATOKAN, pd.DataFrame(), len(origins), None,
                        "Riwayat data terlalu pendek untuk uji mundur; rentang memakai ±8% sebagai perkiraan kasar.")
    err = {m: [] for m in MODELS}
    for o in origins:
        tr = clean_outliers(raw.iloc[:o])[0].values          # dibersihkan hanya dengan data yang sudah ada saat itu
        act = v[o:o + H].sum()
        for m, fn in MODELS.items():
            err[m].append(_run(fn, tr, H).sum() / act - 1)
    E = pd.DataFrame(err, index=[raw.index[o - 1] for o in origins])
    mape = E.abs().mean()
    best = mape.idxmin()
    use = best if mape[best] < 0.9 * mape[PATOKAN] else PATOKAN
    ab = E[use].abs()

    def q80(a):   # kuantil konservatif untuk sampel kecil
        a = np.sort(np.asarray(a)); k = int(np.ceil(0.8 * (len(a) + 1))) - 1
        return float(a[min(k, len(a) - 1)])
    # uji rentang: hanya memakai galat yang sudah selesai sebelum titik uji
    gap = int(np.ceil(H / step))
    hits = [ab.iloc[i] <= q80(ab.iloc[:i - gap + 1]) for i in range(gap + 4, len(ab))]
    tab = pd.DataFrame({"Cara": mape.index, "Rata-rata meleset": mape.values, "Bias": E.mean().values})
    tab["Dipakai"] = np.where(tab.Cara == use, "✓", "")
    mu = pd.Series(_run(MODELS[use], y.values, H), index=future)
    return Forecast(y, flag, mu, q80(ab), use, tab.sort_values("Rata-rata meleset").reset_index(drop=True), len(origins),
                    float(np.mean(hits)) if len(hits) >= 4 else None)
