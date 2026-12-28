"""Pemuatan & penyiapan data.

Format utama yang dikenali otomatis (sesuai file Indosat/IOH Circle Java):
  * sheet 'Data Mingguan (long)'  -> minggu, region, sales_area, kab, operator, base_abs, ga_abs, churn_abs
  * atau tiga sheet lebar 'Base Abs Mingguan', 'GA Abs Mingguan', 'Churn Abs Mingguan'
  * atau format apa pun yang kolomnya dipetakan manual lewat UI
Sheet pendukung (opsional): vlr, revenue, pack purchase (bulanan per area), RGU, pack purchase ATL/BTL & tenure.
"""
from __future__ import annotations

import hashlib
import io
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

try:
    import python_calamine  # noqa: F401  (pembaca Excel cepat)
    ENGINE = "calamine"
except ImportError:
    ENGINE = None

REGION_MAP = {"BN": "Bali Nusra", "CJ": "Central Java", "EJ": "East Java",
              "BALI NUSRA": "Bali Nusra", "BALI NUSA": "Bali Nusra",
              "CENTRAL JAVA": "Central Java", "EAST JAVA": "East Java"}
# Satu perusahaan dihitung sebagai satu operator. Merek di kiri digabung ke perusahaan di kanan.
PERUSAHAAN = {"XL": "XLSF", "AXIS": "XLSF", "SMARTFREN": "XLSF", "SF": "XLSF", "XL AXIATA": "XLSF",
              "BY.U": "TELKOMSEL", "BYU": "TELKOMSEL", "BY U": "TELKOMSEL", "TSEL": "TELKOMSEL", "SIMPATI": "TELKOMSEL",
              "IM3": "INDOSAT", "3": "HUTCHISON", "3ID": "HUTCHISON", "TRI": "HUTCHISON"}
# Baris jumlah yang sudah tersedia di file: dibuang bila rincian mereknya juga ada, supaya tidak terhitung ganda.
JUMLAH = {"IOH": {"INDOSAT", "HUTCHISON", "IM3", "3", "3ID", "TRI"}, "XLSF": {"XL", "AXIS", "SMARTFREN", "SF", "XL AXIATA"}}
DEFAULT_FOCUS = ["INDOSAT", "HUTCHISON"]
KEYS = ["date", "region", "area", "kab"]
LEVELS = {"Circle": None, "Region": "region", "Sales Area": "area", "Kabupaten/Kota": "kab"}

SYN = {
    "date": ["minggu", "date", "tanggal", "week", "periode", "period"],
    "region": ["region", "wilayah", "provinsi"],
    "area": ["sales_area", "sales area", "area", "salesarea"],
    "kab": ["kab", "kabupaten", "kabupaten/kota", "kab/kota", "kota", "city"],
    "operator": ["operator", "brand", "provider"],
    "base": ["base_abs", "base", "subs", "subscriber", "pelanggan"],
    "ga": ["ga_abs", "ga", "gross_add", "grossadd", "gross add"],
    "churn": ["churn_abs", "churn", "disconnect"],
}


@dataclass
class Bundle:
    long: pd.DataFrame
    monthly: pd.DataFrame | None = None   # area, metric, month, value
    rgu: pd.DataFrame | None = None       # area, month, rgu
    pack: pd.DataFrame | None = None      # area, brand, block, label, month, value
    notes: list = field(default_factory=list)
    key: str = ""


# ----------------------------------------------------------------------------- utilitas
def file_key(blobs: list[bytes]) -> str:
    h = hashlib.md5()
    for b in blobs:
        h.update(hashlib.md5(b).digest())
    return h.hexdigest()[:12]


def _norm(s) -> str:
    return re.sub(r"\s+", " ", str(s).strip().lower())


def guess_columns(cols) -> dict:
    out, used = {}, set()
    low = {c: _norm(c) for c in cols}
    for canon, syns in SYN.items():
        for c, l in low.items():
            if c in used:
                continue
            if l in syns:
                out[canon] = c; used.add(c); break
    return out


def _canonicalize(df: pd.DataFrame, mapping: dict, notes: list) -> pd.DataFrame:
    d = df.rename(columns={v: k for k, v in mapping.items()})[list(mapping.keys())].copy()
    if "region" not in d: d["region"] = "Wilayah-1"
    if "area" not in d: d["area"] = "-"
    d["date"] = pd.to_datetime(d["date"], errors="coerce", dayfirst=False)
    d["operator"] = (d["operator"].astype(str).str.replace(r"\s*\(.*?\)", "", regex=True).str.strip().str.upper()
                     .replace({"XLSMART": "XLSF"}))
    d["kab"] = d["kab"].astype(str).str.strip().str.upper()
    d["region"] = d["region"].astype(str).str.strip().str.upper().map(lambda x: REGION_MAP.get(x, x.title()))
    d["area"] = d["area"].astype("string").str.strip().str.upper().replace({"-": pd.NA, "": pd.NA, "NAN": pd.NA})
    for c in ("base", "ga", "churn"):
        d[c] = pd.to_numeric(d[c], errors="coerce").fillna(0.0)
    d = d.dropna(subset=["date"])
    n0 = max(len(d), 1)
    ada = set(d["operator"])
    tot = d["kab"].str.startswith("TOTAL") | (d["operator"] == "TOTAL")
    for jml, rinci in JUMLAH.items():
        if ada & rinci: tot |= d["operator"] == jml
    if tot.any():
        notes.append(f"{int(tot.sum()):,} baris agregat (TOTAL / IOH / XLSF) dibuang agar tidak terhitung ganda; dihitung ulang dari data kabupaten.")
    d = d[~tot]
    d["area"] = d["area"].fillna("Tidak terpetakan")
    d["operator"] = d["operator"].replace({**PERUSAHAAN, "IOH": "INDOSAT"})
    if len(d) < n0 * 0.5:
        notes.append("Peringatan: lebih dari separuh baris terbuang saat standardisasi; cek pemetaan kolom.")
    if "region" not in d: d["region"] = "Tidak terpetakan"
    d["region"] = d["region"].fillna("Tidak terpetakan")
    return d.groupby(KEYS + ["operator"], as_index=False)[["base", "ga", "churn"]].sum()


def _parse_wide(xl: pd.ExcelFile, notes: list):
    names = {_norm(s): s for s in xl.sheet_names}
    need = {"base": "base abs mingguan", "ga": "ga abs mingguan", "churn": "churn abs mingguan"}
    if not all(v in names for v in need.values()):
        return None
    parts = []
    for k, sn in need.items():
        w = xl.parse(names[sn])
        idc = [c for c in w.columns[:4]]
        m = w.melt(id_vars=idc, var_name="date", value_name=k)
        m.columns = ["region", "area", "kab", "operator", "date", k]
        parts.append(m)
    d = parts[0]
    for p in parts[1:]:
        d = d.merge(p, on=["region", "area", "kab", "operator", "date"], how="outer")
    d["date"] = pd.to_datetime(d["date"], format="%d-%b-%y", errors="coerce")
    notes.append("Format lebar (Base/GA/Churn Abs Mingguan) dikonversi otomatis ke format long.")
    return d[["date", "region", "area", "kab", "operator", "base", "ga", "churn"]]


def sheet_candidates(xl: pd.ExcelFile, nrows=3000) -> dict:
    """Kembalikan {sheet: (df, mapping)} untuk sheet yang tampak seperti data panel."""
    out = {}
    names = [s for s in xl.sheet_names if "long" in s.lower()] or xl.sheet_names
    for sn in names:
        try:
            df = xl.parse(sn, nrows=nrows)
        except Exception:
            continue
        m = guess_columns(df.columns)
        if {"date", "kab", "operator", "base", "ga", "churn"} <= set(m):
            out[sn] = (df, m)
    return out


# ----------------------------------------------------------------------------- sheet pendukung
def _month(v):
    try:
        s = str(int(float(v)))
        return pd.Timestamp(int(s[:4]), int(s[4:6]), 1)
    except Exception:
        return pd.NaT


def parse_monthly(xl: pd.ExcelFile) -> pd.DataFrame | None:
    rows = []
    for sn, metric in (("vlr", "VLR"), ("revenue", "Revenue"), ("pack purchase", "Pack purchase")):
        if sn not in xl.sheet_names:
            continue
        raw = xl.parse(sn, header=None)
        hdr = raw.iloc[0]
        months = [_month(v) for v in hdr[2:]]
        for _, r in raw.iloc[1:].iterrows():
            lab = str(r.iloc[1]).strip().upper() if pd.notna(r.iloc[1]) else ""
            if not lab or lab == "NAN":
                continue
            area = "Circle Java" if lab == "TOTAL" else REGION_MAP.get(lab, lab.title())
            for mo, v in zip(months, r.iloc[2:]):
                if pd.notna(mo) and pd.notna(v):
                    rows.append((area, metric, mo, float(v)))
    return pd.DataFrame(rows, columns=["area", "metric", "month", "value"]) if rows else None


def _period(v):
    """Kenali 202609, '202609', 20260930, 'Sep-26', atau tanggal."""
    if isinstance(v, (pd.Timestamp,)) or hasattr(v, "year"):
        return pd.Timestamp(v.year, v.month, 1)
    t = str(v).strip()
    m = re.match(r"^(20\d{2})(0[1-9]|1[0-2])(\d{2})?(\.0)?$", t)
    if m:
        return pd.Timestamp(int(m.group(1)), int(m.group(2)), 1)
    try:
        return pd.to_datetime(t, format="%b-%y")
    except Exception:
        return pd.NaT


def _area(lab: str) -> str:
    lab = str(lab).strip().upper()
    return "Circle Java" if lab in ("JAWA", "JAVA", "CIRCLE JAVA", "TOTAL") else REGION_MAP.get(lab, lab.title())


def parse_rgu(xl: pd.ExcelFile) -> pd.DataFrame | None:
    """RGU90D / RGU30D bulanan per area. Dua bentuk: salinan tabel Power BI (sheet 'RGU') atau sheet template 'RGU_ISI'."""
    rows = []
    if "RGU_ISI" in xl.sheet_names:
        raw = xl.parse("RGU_ISI", header=None)
        hi = next((i for i in range(min(10, len(raw))) if str(raw.iloc[i, 0]).strip().lower() == "metrik"), None)
        if hi is not None:
            months = [_period(v) for v in raw.iloc[hi, 2:]]
            for _, r in raw.iloc[hi + 1:].iterrows():
                if pd.isna(r.iloc[0]) or pd.isna(r.iloc[1]):
                    continue
                for mo, v in zip(months, pd.to_numeric(r.iloc[2:], errors="coerce")):
                    if pd.notna(mo) and pd.notna(v):
                        rows.append((str(r.iloc[0]).strip().upper(), _area(r.iloc[1]), mo, float(v)))
    if not rows and "RGU" in xl.sheet_names:
        raw = xl.parse("RGU", header=None)
        metric, months = None, None
        for _, r in raw.iterrows():
            a = str(r.iloc[0]).strip()
            m = re.search(r"RGU\s?(90|30)D", a.upper())
            if m:
                metric, months = f"RGU{m.group(1)}D", None
                continue
            if a.lower() == "circle":
                months = [_period(v) for v in r.iloc[1:]]
                continue
            if metric is None or months is None or a.lower() in ("nan", "total", ""):
                continue
            for mo, v in zip(months, pd.to_numeric(r.iloc[1:], errors="coerce")):
                if pd.notna(mo) and pd.notna(v):
                    rows.append((metric, _area(a), mo, float(v)))
    if not rows:
        return None
    return pd.DataFrame(rows, columns=["metric", "area", "month", "value"]).drop_duplicates(["metric", "area", "month"])


def parse_pack(xl: pd.ExcelFile) -> pd.DataFrame | None:
    """Parse blok 'cvm_atl' (ATL/BTL) dan 'tenure' dari sheet pack purchase per area."""
    sheet_area = {"java": "Circle Java", "pack purchase - east java": "East Java",
                  "pack purchase- bali nusra": "Bali Nusra", "pack purchase- central java": "Central Java"}
    rows = []
    if "PAKET_ISI" in xl.sheet_names:
        raw = xl.parse("PAKET_ISI", header=None)
        hi = next((i for i in range(min(10, len(raw))) if str(raw.iloc[i, 0]).strip().lower() == "area"), None)
        if hi is not None:
            months = [_period(v) for v in raw.iloc[hi, 4:]]
            for _, r in raw.iloc[hi + 1:].iterrows():
                if r.iloc[:4].isna().any():
                    continue
                for mo, v in zip(months, pd.to_numeric(r.iloc[4:], errors="coerce")):
                    if pd.notna(mo) and pd.notna(v):
                        rows.append((_area(r.iloc[0]), str(r.iloc[1]).strip(), str(r.iloc[2]).strip(), str(r.iloc[3]).strip(), mo, float(v)))
    for sn in xl.sheet_names if not rows else []:
        area = sheet_area.get(sn.strip().lower())
        if not area:
            continue
        raw = xl.parse(sn, header=None, usecols=range(0, 13))
        months, block, brand = [], None, None
        for _, r in raw.iterrows():
            a, b = r.iloc[0], r.iloc[1]
            if str(a).strip().lower() == "newperiod2":
                months = [_month(v) if isinstance(v, (int, float, np.integer, np.floating)) and v == v and v > 190000 else pd.NaT for v in r.iloc[2:]]
                continue
            if str(a).strip().lower() == "brand":
                bl = str(b).strip().lower()
                block = bl if bl in ("cvm_atl", "tenure", "circle_90") else None
                brand = None
                continue
            if block not in ("cvm_atl", "tenure") or not months:
                continue
            if pd.notna(a) and str(a).strip() in ("3ID", "IM3"):
                brand = str(a).strip()
            elif pd.notna(a) and str(a).strip().lower() == "total":
                brand = None
            if brand is None or pd.isna(b):
                continue
            lab = re.sub(r"^\d+\.\s*", "", str(b).strip())
            lab = {"ATL3": "ATL", "BTL3": "BTL"}.get(lab, lab)
            if lab.lower() == "unknown":
                continue
            for mo, v in zip(months, r.iloc[2:]):
                if pd.notna(mo) and pd.notna(v):
                    rows.append((area, brand, "ATL/BTL" if block == "cvm_atl" else "Tenure", lab, mo, float(v)))
    if not rows:
        return None
    df = pd.DataFrame(rows, columns=["area", "brand", "block", "label", "month", "value"])
    return df.drop_duplicates(["area", "brand", "block", "label", "month"])


# ----------------------------------------------------------------------------- loader utama
def load_bundle(blobs: dict[str, bytes], mapping_override: dict | None = None, sheet_override: str | None = None) -> Bundle:
    """blobs: {nama_file: bytes}. Mengembalikan Bundle. Memunculkan ValueError bila perlu pemetaan manual."""
    notes, main, monthly, rgu, pack = [], None, None, None, None
    xls = {n: pd.ExcelFile(io.BytesIO(b), engine=ENGINE) for n, b in blobs.items() if n.lower().endswith((".xlsx", ".xlsm", ".xls"))}
    csvs = {n: b for n, b in blobs.items() if n.lower().endswith(".csv")}

    for n, xl in xls.items():
        if main is None:
            if sheet_override and sheet_override in xl.sheet_names and mapping_override:
                df = xl.parse(sheet_override)
                main = _canonicalize(df, mapping_override, notes)
                notes.append(f"Data utama dari '{n}' › sheet '{sheet_override}' (pemetaan manual).")
            else:
                cands = sheet_candidates(xl)
                pref = [s for s in cands if "long" in s.lower()] or list(cands)
                if pref:
                    sn = pref[0]
                    df = xl.parse(sn); m = guess_columns(df.columns)
                    main = _canonicalize(df, m, notes)
                    notes.append(f"Data utama: '{n}' › sheet '{sn}' ({len(main):,} baris).")
                else:
                    w = _parse_wide(xl, notes)
                    if w is not None:
                        main = _canonicalize(w, {c: c for c in w.columns}, notes)
        if monthly is None:
            monthly = parse_monthly(xl)
        if rgu is None:
            rgu = parse_rgu(xl)
        if pack is None:
            pack = parse_pack(xl)
    if main is None:
        for n, b in csvs.items():
            df = pd.read_csv(io.BytesIO(b))
            m = mapping_override or guess_columns(df.columns)
            if {"date", "kab", "operator", "base", "ga", "churn"} <= set(m):
                main = _canonicalize(df, m, notes); notes.append(f"Data utama dari CSV '{n}'."); break
    if main is None:
        raise ValueError("NEED_MAPPING")
    if monthly is not None: notes.append(f"Data bulanan pendukung (VLR/Revenue/Pack purchase): {monthly.metric.nunique()} metrik.")
    if rgu is not None: notes.append("Data RGU bulanan terdeteksi.")
    if pack is not None: notes.append("Data pack purchase ATL/BTL & tenure terdeteksi.")
    return Bundle(main, monthly, rgu, pack, notes, file_key(list(blobs.values())))




# ----------------------------------------------------------------------------- panel
FOCUS = ["INDOSAT", "HUTCHISON"]
VAL = ["base", "ga", "churn"]


def last_full_month(long: pd.DataFrame) -> pd.Period:
    """Bulan terakhir yang semua minggunya sudah ada (minggu berikutnya sudah masuk bulan lain)."""
    last = long.date.max()
    m = last.to_period("M")
    return m if (last + pd.Timedelta(days=7)).to_period("M") != m else m - 1


def build_panel(long: pd.DataFrame, focus=FOCUS) -> pd.DataFrame:
    """Panel mingguan per kabupaten: operator fokus + total pasar."""
    f = long[long.operator.isin(focus)].groupby(KEYS, as_index=False)[VAL].sum()
    m = long.groupby(KEYS, as_index=False)[VAL].sum().rename(columns={c: "mkt_" + c for c in VAL})
    return f.merge(m, on=KEYS, how="right").fillna(0.0).sort_values(KEYS).reset_index(drop=True)


def detect_break(long: pd.DataFrame, min_seg=8, min_jump=0.03) -> dict | None:
    """Cari perubahan skala data: base SEMUA operator melompat searah pada minggu yang sama lalu menetap."""
    b = long.groupby(["date", "operator"]).base.sum().unstack()
    b = b.loc[:, (b > 0).all()]
    tot = np.log(b.sum(axis=1))
    if len(tot) < 2 * min_seg + 2 or b.shape[1] < 2:
        return None
    best = None
    for i in range(min_seg, len(tot) - min_seg + 1):
        step = tot.iloc[i] - tot.iloc[i - 1]
        level = tot.iloc[i:i + min_seg].median() - tot.iloc[i - min_seg:i].median()
        per = np.log(b.iloc[i]) - np.log(b.iloc[i - 1])
        same = (np.sign(per) == np.sign(step)).all()
        if same and abs(step) >= min_jump and abs(level) >= min_jump and step * level > 0:
            if best is None or abs(step) > abs(best["step"]):
                best = {"date": tot.index[i], "step": float(step), "pct": float(np.exp(step) - 1), "idx": i}
    if best is None:
        return None
    d = best["date"]
    foc = long.operator.isin(FOCUS)
    fac = {}
    for nm, L in (("ioh", long[foc]), ("komp", long[~foc])):
        g = L.groupby("date")[VAL].sum()
        pre, post = g[g.index < d].tail(10), g[g.index >= d].head(10)
        fac[nm] = {"base": post.base.median() / pre.base.median()}
        for c in ("ga", "churn"):
            fac[nm][c] = (post[c] / post.base).median() / (pre[c] / pre.base).median()
    best["fac"] = fac
    best["factors"] = {"churn_rate": fac["ioh"]["churn"], "ga_rate": fac["ioh"]["ga"], "base": fac["ioh"]["base"]}
    return best


def clean_outliers(s: pd.Series, win=9, z=5.0) -> tuple[pd.Series, pd.Series]:
    """Filter Hampel; minggu yang melonjak sendirian diganti interpolasi."""
    med = s.rolling(win, center=True, min_periods=3).median()
    mad = (s - med).abs().rolling(win, center=True, min_periods=3).median() * 1.4826
    mad = np.maximum(mad, 0.03 * med.abs())
    m = (((s - med).abs() / mad) > z) | (s <= 0)
    out = s.mask(m).interpolate(limit_direction="both")
    return out, m
