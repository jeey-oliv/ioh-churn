"""Harga paket kompetitor: ambil dari web, tempel teks, atau unggah file. Disimpan di data/harga_paket.csv."""
from __future__ import annotations

import os
import re
import time
import urllib.robotparser as rp
from datetime import date
from urllib.parse import urlparse

import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(HERE, "data", "harga_paket.csv")
SRC = os.path.join(HERE, "data", "sumber_web.csv")
COLS = ["tanggal", "operator", "merek", "paket", "harga", "kuota_gb", "hari", "sumber", "url"]
UA = "IOH-Growth-Studio/1.0 (riset harga internal; akses rendah)"
MEREK = {"TELKOMSEL": "TELKOMSEL", "SIMPATI": "TELKOMSEL", "BY.U": "TELKOMSEL", "XL": "XL", "AXIS": "XL", "SMARTFREN": "SMARTFREN",
         "IM3": "IOH", "INDOSAT": "IOH", "TRI": "IOH", "3": "IOH"}
LABEL = {"TELKOMSEL": "Telkomsel", "XL": "XL", "AXIS": "AXIS", "SMARTFREN": "Smartfren", "IM3": "IM3", "INDOSAT": "IM3", "TRI": "Tri",
         "SIMPATI": "Telkomsel", "BY.U": "by.U"}
BAND = [(0, 50_000, "sampai Rp50 ribu"), (50_000, 100_000, "Rp50–100 ribu"), (100_000, 10 ** 9, "di atas Rp100 ribu")]


# ---------------------------------------------------------------- membaca teks
_RP = re.compile(r"(?:rp\.?\s*)(\d{1,3}(?:[.,]\d{3})+|\d+)(?:[.,]\d{2}\b)?\s*(rb|ribu|k|jt|juta)?\b", re.I)
_GB = re.compile(r"(\d+(?:[.,]\d+)?)\s*(gb|tb)\b", re.I)
_HARI = re.compile(r"(\d{1,3})\s*(?:hari|days?)\b", re.I)
_BLN = re.compile(r"(\d{1,2})\s*bulan\b", re.I)


def _price(m):
    raw = m.group(1)
    v = float(re.sub(r"[.,]", "", raw))
    u = (m.group(2) or "").lower()
    return v * (1e3 if u in ("rb", "ribu", "k") else 1e6 if u in ("jt", "juta") else 1)


def _days(t):
    m = _HARI.search(t)
    if m: return int(m.group(1))
    m = _BLN.search(t)
    return int(m.group(1)) * 30 if m else None


def parse_text(text: str, merek: str | None = None, hari: int | None = None) -> pd.DataFrame:
    """Cari pasangan kuota + harga. Baris judul berisi nama operator mengganti merek; 'masa aktif 30 hari' mengganti masa berlaku."""
    lines = [re.sub(r"\s+", " ", x).strip(" -•*#|\t") for x in text.replace("\u00a0", " ").splitlines()]
    lines = [x for x in lines if x]
    rows, cur, day = [], merek, hari
    names = sorted(LABEL, key=len, reverse=True)
    buf = []
    for ln in lines:
        up = ln.upper()
        gbs, rps = list(_GB.finditer(ln)), list(_RP.finditer(ln))
        if len(ln) <= 28 and not gbs and not rps:
            hit = next((n for n in names if re.fullmatch(rf"(PAKET |HARGA )*{re.escape(n)}( TERBARU| PRABAYAR)*:?", up)), None)
            if hit and merek is None:
                cur, day, buf = hit, hari, []
                continue
        d = _days(ln)
        if d and not (gbs and rps):
            if len(ln) > 40 and re.search(r"masa (aktif|berlaku)", ln, re.I):
                day = d                                      # kalimat pengantar berlaku untuk daftar di bawahnya
        if gbs and rps and len(ln) <= 260:
            q = float(gbs[0].group(1).replace(",", ".")) * (1000 if gbs[0].group(2).lower() == "tb" else 1)
            cut = min(gbs[0].start(), rps[0].start())
            nm = ln[:cut].strip(" :-–|") or (ln.split(":")[0] if ":" in ln else gbs[0].group(0))
            rows.append((cur, nm if len(nm) > 2 else gbs[0].group(0), _price(rps[-1]), q, d or day))
            buf = []
            continue
        buf = (buf + [ln])[-5:]                              # kartu paket: kuota, masa aktif, harga di baris terpisah
        blob = " | ".join(buf)
        g, r = list(_GB.finditer(blob)), list(_RP.finditer(blob))
        if g and r and all(len(x) <= 60 for x in buf):
            q = float(g[-1].group(1).replace(",", ".")) * (1000 if g[-1].group(2).lower() == "tb" else 1)
            ttl = next((x for x in buf if not _GB.search(x) and not _RP.search(x) and not _HARI.search(x)), g[-1].group(0))
            rows.append((cur, ttl, _price(r[-1]), q, _days(blob) or day))
            buf = []
    df = pd.DataFrame(rows, columns=["merek", "paket", "harga", "kuota_gb", "hari"])
    df = df[(df.harga.between(1_000, 2_000_000)) & (df.kuota_gb.between(.1, 2000))]
    df["merek"] = df.merek.map(lambda x: LABEL.get(str(x).upper(), x))
    df["paket"] = [p[:70] if re.search(r"\d\s*(gb|tb)|\d+k\b|\d+xl\b", p, re.I) or not len(p) else f"{p[:60]} {q:g} GB" for p, q in zip(df.paket, df.kuota_gb)]
    return df.drop_duplicates(["merek", "harga", "kuota_gb"]).reset_index(drop=True)


# ---------------------------------------------------------------- penyimpanan
def load() -> pd.DataFrame:
    try:
        d = pd.read_csv(DB)
    except Exception:
        return pd.DataFrame(columns=COLS)
    for c in COLS:
        if c not in d: d[c] = None
    d["tanggal"] = pd.to_datetime(d.tanggal, errors="coerce")
    for c in ("harga", "kuota_gb", "hari"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.dropna(subset=["harga", "kuota_gb"])[COLS]


def normalize(df: pd.DataFrame, sumber: str, url="", tanggal=None) -> pd.DataFrame:
    d = df.copy()
    d.columns = [str(c).strip().lower() for c in d.columns]
    d = d.rename(columns={"kuota": "kuota_gb", "masa_hari": "hari", "masa aktif": "hari", "provider": "merek", "brand": "merek"})
    for c in ("merek", "paket", "harga", "kuota_gb"):
        if c not in d: raise ValueError(f"Kolom '{c}' tidak ada. Kolom wajib: merek, paket, harga, kuota_gb.")
    d["merek"] = d.merek.map(lambda x: LABEL.get(str(x).strip().upper(), str(x).strip()))
    d["operator"] = d.merek.map(lambda x: MEREK.get(str(x).upper()))
    if d.operator.isna().any():
        raise ValueError("Merek tidak dikenal: " + ", ".join(sorted(set(d[d.operator.isna()].merek.astype(str)))))
    if "hari" not in d: d["hari"] = None
    if "tanggal" not in d: d["tanggal"] = pd.NaT
    d["tanggal"] = pd.to_datetime(d.tanggal, errors="coerce").fillna(pd.Timestamp(tanggal or date.today()))
    if "sumber" not in d: d["sumber"] = sumber
    d["sumber"] = d.sumber.fillna(sumber)
    if "url" not in d: d["url"] = url
    for c in ("harga", "kuota_gb", "hari"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    return d.dropna(subset=["harga", "kuota_gb"])[COLS]


def save(new: pd.DataFrame) -> int:
    old = load()
    d = pd.concat([old, new], ignore_index=True) if len(old) else new
    d = d.drop_duplicates(["tanggal", "merek", "harga", "kuota_gb", "hari"], keep="last").sort_values(["merek", "tanggal", "harga"])
    d.to_csv(DB, index=False)
    return len(d) - len(old)


def current(d: pd.DataFrame) -> pd.DataFrame:
    """Daftar terbaru tiap merek (semua paket pada tanggal pencatatan terakhir merek itu)."""
    if d.empty: return d
    return d[d.tanggal == d.groupby("merek").tanggal.transform("max")].copy()


def changes(d: pd.DataFrame) -> pd.DataFrame:
    """Bandingkan dua pencatatan terakhir tiap merek."""
    rows = []
    for mk, g in d.groupby("merek"):
        t = sorted(g.tanggal.dropna().unique())
        if len(t) < 2: continue
        a, b = (g[g.tanggal == x].drop_duplicates("paket").set_index("paket") for x in t[-2:])
        for p in b.index:
            if p not in a.index: rows.append((mk, p, "Baru", None, b.harga[p]))
            elif a.harga[p] != b.harga[p]: rows.append((mk, p, "Harga naik" if b.harga[p] > a.harga[p] else "Harga turun", a.harga[p], b.harga[p]))
            elif a.kuota_gb[p] != b.kuota_gb[p]: rows.append((mk, p, "Kuota berubah", a.harga[p], b.harga[p]))
        rows += [(mk, p, "Tidak terlihat lagi", a.harga[p], None) for p in a.index if p not in b.index]
    return pd.DataFrame(rows, columns=["Merek", "Paket", "Perubahan", "Harga lama", "Harga baru"])


# ---------------------------------------------------------------- perbandingan
def bands(d: pd.DataFrame) -> pd.DataFrame:
    """Paket bulanan (28–31 hari) dengan harga per GB termurah, per operator dan kelas harga."""
    c = current(d)
    c = c[c.tanggal >= c.tanggal.max() - pd.Timedelta(days=180)]          # catatan lama tidak ikut dibandingkan
    c = c[c.hari.between(28, 31)].copy()
    if c.empty: return pd.DataFrame()
    c["per_gb"] = c.harga / c.kuota_gb
    c["kelas"] = pd.cut(c.harga, [b[0] for b in BAND] + [10 ** 9], labels=[b[2] for b in BAND])
    return c.loc[c.groupby(["kelas", "operator"], observed=True).per_gb.idxmin()].reset_index(drop=True)


def gap_text(d: pd.DataFrame, lawan: str) -> tuple | None:
    """(kalimat, rasio) celah harga IOH vs satu operator di kelas harga dengan selisih terbesar."""
    from .fmt import num
    b = bands(d)
    if b.empty: return None
    x = b[b.operator == lawan].merge(b[b.operator == "IOH"], on="kelas", suffixes=("", "_i"))
    if x.empty: return None
    x["rasio"] = x.per_gb_i / x.per_gb
    r = x.loc[(x.rasio - 1).abs().idxmax()]
    f = lambda m, p, q: f"{m} {num(q)} GB Rp{num(p)}"
    a, i = f(r.merek, r.harga, r.kuota_gb), f(r.merek_i, r.harga_i, r.kuota_gb_i)
    who = "lebih murah per GB dari" if r.rasio > 1.05 else "lebih mahal per GB dari" if r.rasio < .95 else "setara per GB dengan"
    return f"Di kelas {r.kelas}, {a} {who} {i}.", float(r.rasio)


# ---------------------------------------------------------------- ambil dari web
def sources() -> pd.DataFrame:
    try:
        return pd.read_csv(SRC)
    except Exception:
        return pd.DataFrame(columns=["aktif", "merek", "url", "mode"])


_robots, _hit = {}, {}


def _allowed(url):
    p = urlparse(url)
    host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        import requests
        r = rp.RobotFileParser()
        try:
            t = requests.get(host + "/robots.txt", headers={"User-Agent": UA}, timeout=10)
            r.parse(t.text.splitlines() if t.status_code == 200 else [])
        except Exception:
            r.parse([])
        _robots[host] = r
    return _robots[host].can_fetch(UA, url)


def html_to_text(html: str) -> str:
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "html.parser")
    for t in s(["script", "style", "noscript", "nav", "footer"]):
        t.decompose()
    return s.get_text("\n", strip=True)


def fetch(url: str, mode="http") -> tuple[str, str]:
    import requests
    if not str(url).lower().startswith(("http://", "https://")):
        return "", "Alamat harus diawali http:// atau https://"
    if not _allowed(url):
        return "", "Situs melarang pengambilan otomatis (robots.txt). Pakai tempel teks."
    host = urlparse(url).netloc
    time.sleep(max(0, 2 - (time.time() - _hit.get(host, 0))))
    _hit[host] = time.time()
    if mode == "browser":
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            return "", "Mode browser perlu Playwright. Lihat panduan, atau pakai tempel teks."
        try:
            with sync_playwright() as pw:
                b = pw.chromium.launch()
                pg = b.new_page(user_agent=UA)
                pg.goto(url, wait_until="networkidle", timeout=40_000)
                t = pg.inner_text("body"); b.close()
            return t, "ok"
        except Exception as e:
            return "", f"Browser gagal membuka halaman ({type(e).__name__})."
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "id"}, timeout=25)
        if r.status_code != 200:
            return "", f"Situs menjawab kode {r.status_code}."
        r.encoding = r.apparent_encoding or r.encoding
        return html_to_text(r.text), "ok"
    except Exception as e:
        return "", f"Tidak bisa terhubung ({type(e).__name__})."


def scrape(src: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    log, found = [], []
    for _, s in src[src.aktif.astype(bool)].iterrows():
        mk = None if str(s.merek).strip().lower() in ("campuran", "nan", "") else str(s.merek)
        txt, st = fetch(s.url, s["mode"])
        n = 0
        if txt:
            d = parse_text(txt, mk)
            d = d[d.merek.notna()]
            n = len(d)
            if n:
                try:
                    found.append(normalize(d, urlparse(s.url).netloc, s.url))
                except ValueError as e:
                    st, n = str(e), 0
            else:
                st = "Halaman terbuka, tapi tidak ada harga yang terbaca. Coba mode browser atau tempel teks."
        log.append((s.merek, s.url, "Berhasil" if n else "Gagal", n, "" if n else st))
    return (pd.concat(found, ignore_index=True) if found else pd.DataFrame(columns=COLS)), pd.DataFrame(log, columns=["Merek", "Alamat", "Status", "Paket terbaca", "Keterangan"])
