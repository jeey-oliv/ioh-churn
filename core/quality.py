"""Kualitas pelanggan: hanya menghitung apa yang datanya ada."""
from __future__ import annotations

import pandas as pd


def _trend(s: pd.Series) -> dict:
    s = s.sort_index()
    pk = s.idxmax()
    out = dict(now=s.iloc[-1], month=s.index[-1], peak=s.max(), peak_month=pk, from_peak=s.iloc[-1] / s.max() - 1)
    yr = s.index[-1] - pd.DateOffset(years=1)
    if yr in s.index:
        out["yoy"] = s.iloc[-1] / s[yr] - 1
    return out


def run(bundle, cutoff: pd.Period) -> dict:
    lim = cutoff.to_timestamp()
    q = {}
    if bundle.rgu is not None:
        r = bundle.rgu[bundle.rgu.month <= lim]
        if len(r):
            q["rgu"] = r
            q["rgu_stat"] = {(m, a): _trend(d.set_index("month").value) for (m, a), d in r.groupby(["metric", "area"]) if len(d) >= 2}
    if bundle.pack is not None:
        p = bundle.pack[bundle.pack.month <= lim]
        c = p[p.area == "Circle Java"]
        t = c[c.block == "Tenure"]
        if len(t):
            q["tenure"] = t
            new = t[t.label.str.upper().str.replace(" ", "") == "0-1M"].groupby("month").value.sum()
            old = t[~t.label.str.upper().str.replace(" ", "").isin(["0-1M", "TOTAL"])].groupby("month").value.sum()
            if len(new) >= 3:
                q["baru"], q["lama"] = _trend(new), _trend(old)
                q["pasif"] = new.iloc[-1] < .8 * new.iloc[:-1].tail(3).mean() or q["baru"]["from_peak"] < -.4
        a = c[(c.block == "ATL/BTL") & c.label.isin(["ATL", "BTL"])]
        if len(a):
            q["atl"] = a
    if bundle.monthly is not None:
        m = bundle.monthly[bundle.monthly.month <= lim]
        c = m[m.area == "Circle Java"].pivot_table(index="month", columns="metric", values="value")
        if len(c) >= 2:
            q["bulanan"] = c
            if {"Revenue", "VLR"} <= set(c):
                q["arpu"] = (c.Revenue / c.VLR).dropna()
    return q
