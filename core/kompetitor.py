"""Strategi kompetitor (undian, bonus, event, hadiah, dll.), BUKAN daftar harga.
Dua sumber: scraping web dan unggahan foto + caption. Disimpan di data/strategi_kompetitor.csv dan data/foto/."""
from __future__ import annotations

import email.utils
import os
import re
import time
import urllib.robotparser as rp
import uuid
import xml.etree.ElementTree as ET
from datetime import date, timedelta
from urllib.parse import quote_plus, urlparse

import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(HERE, "data", "strategi_kompetitor.csv")
SRC = os.path.join(HERE, "data", "sumber_web.csv")
FOTO = os.path.join(HERE, "data", "foto")
COLS = ["id", "asal", "operator", "merek", "jenis", "judul", "caption_en", "tanggal", "mulai", "selesai", "lokasi", "sumber", "url", "foto", "ppt"]
HARI = 60
MEREK = {"Telkomsel": "TELKOMSEL", "by.U": "TELKOMSEL", "XL": "XLSF", "AXIS": "XLSF", "Smartfren": "XLSF"}
UA = "IOH-Growth-Studio/2.0 (riset internal; akses rendah)"

# jenis: (Inggris, kata kunci, tanggapan IOH, tanggapan Inggris)
JENIS = {
    "Ajak Teman": ("Referral", r"ajak teman|referral|mengajak pelanggan|ajak pelanggan baru", "Beri imbalan bagi pelanggan yang mengajak teman", "Reward customers who bring a friend"),
    "Undian": ("Prize Draw", r"undian|diundi|grand ?prize|doorprize|hadiah utama|berhadiah (?:mobil|motor|umrah|umroh)", "Balas dengan hadiah langsung yang pasti didapat", "Answer with instant, guaranteed rewards"),
    "Hadiah Barang": ("Free Goods", r"beras|sembako|mi instan|mie|minyak goreng|merchandise|gratis (?:tumbler|payung|kaos|helm)|hadiah langsung", "Uji hadiah kebutuhan pokok di outlet prioritas", "Pilot staple-goods gifts at priority outlets"),
    "Bundling HP": ("Device Bundle", r"smartphone|ponsel|bundling|cicilan|handset|nubia|samsung|redmi|infinix", "Gandeng toko HP untuk paket perdana IOH", "Partner with phone shops on IOH starter bundles"),
    "Event & Booth": ("Event & Booth", r"\bbooth\b|festival|konser|roadshow|pameran|\bevent\b|nobar|bazar|gelar|turnamen|car free day|posko", "Hadir di titik keramaian yang sama", "Show up at the same crowd points"),
    "Program Poin": ("Loyalty Points", r"\bpoin\b|loyalty|stamp|tukar(?:kan)? poin", "Tonjolkan manfaat loyalitas pelanggan IOH", "Promote IOH loyalty benefits"),
    "Cashback": ("Cashback", r"cashback|gopay|\bdana\b|ovo|shopeepay|bonus pulsa|voucher", "Tawarkan cashback lewat dompet digital", "Offer cashback through e-wallets"),
    "Kerja Sama Merek": ("Brand Partnership", r"kerja ?sama|kolaborasi|gandeng|partner|indomaret|alfamart|solaria|cgv|astro|canva", "Gandeng merek lokal yang dekat dengan pelanggan", "Team up with well-loved local brands"),
    "Bonus Pembelian": ("Purchase Bonus", r"bonus|gratis|ekstra kuota|double kuota|free", "Siapkan bonus setara pada paket terlaris", "Match the bonus on best-selling packs"),
    "Komunitas & Sponsor": ("Community & Sponsorship", r"komunitas|sponsor|kampus|sekolah|umkm|esports?", "Dukung komunitas lokal di wilayah prioritas", "Back local communities in priority areas"),
    "Promo Lain": ("Other Promotion", r"promo|diskon|potongan|penawaran", "Siapkan penawaran tandingan yang mudah dipahami", "Prepare a simple counter-offer"),
}
BULAN = {b: i for i, g in enumerate(["jan januari january", "feb februari february", "mar maret march", "apr april", "mei may", "jun juni june", "jul juli july",
                                     "agu ags agustus aug august", "sep sept september", "okt oktober oct october", "nov november", "des desember dec december"], 1) for b in g.split()}
_B = "|".join(sorted(BULAN, key=len, reverse=True))
_HP = re.compile(r"harga paket|daftar harga|harga terbaru|cek pulsa|cara (?:cek|daftar|aktivasi|unreg|beli)|kode dial|saham|laba|rups|obligasi", re.I)


# ---------------------------------------------------------------- membaca teks
def tebak_merek(t: str) -> str | None:
    if re.search(r"\bby\.u\b", t, re.I): return "by.U"
    hit = [(m.start(), n) for n, p in (("Telkomsel", r"telkomsel|simpati"), ("AXIS", r"\baxis\b"), ("Smartfren", r"smartfren"), ("XL", r"\bxl\b|xlsmart|xl axiata"))
           if (m := re.search(p, t, re.I))]
    return min(hit)[1] if hit else None


def nama(merek: str) -> str:
    """Perusahaan dulu, mereknya di dalam kurung: 'XLSF (AXIS)', 'Telkomsel (by.U)'."""
    p = {"TELKOMSEL": "Telkomsel", "XLSF": "XLSF"}.get(MEREK.get(merek), merek)
    return p if p == merek else f"{p} ({merek})"


def tebak_jenis(t: str) -> str | None:
    return next((k for k, v in JENIS.items() if re.search(v[1], t, re.I)), None)


def _d(d, m, y):
    try:
        return pd.Timestamp(int(y), BULAN[m.lower()], int(d))
    except (ValueError, KeyError):
        return pd.NaT


def tebak_periode(t: str, terbit=None):
    """'1–31 Desember 2026', '6 Oktober - 31 Desember 2026', 'hingga 31 Desember 2026', 'mulai 9 Desember 2026'."""
    y0 = (terbit or pd.Timestamp.now()).year
    s = r"\s*(?:-|–|—|sampai(?: dengan)?|hingga|s\.?/?d\.?|to|until)\s*(?:tanggal\s*)?"
    m = re.search(rf"\b(\d{{1,2}})(?:\s+({_B})\.?)?(?:\s+(20\d\d))?{s}(\d{{1,2}})\s+({_B})\.?(?:\s+(20\d\d))?", t, re.I)
    if m:
        d1, m1, y1, d2, m2, y2 = m.groups()
        b = _d(d2, m2, y2 or y1 or y0)
        a = _d(d1, m1 or m2, y1 or y2 or y0)
        if pd.notna(a) and pd.notna(b) and a > b:
            a = a - pd.DateOffset(years=1) if y2 or not y1 else a
            if a > b: b = b + pd.DateOffset(years=1)
        return a, b
    m = re.search(rf"(?:hingga|sampai|berakhir|until)\s+(?:tanggal\s+)?(\d{{1,2}})\s+({_B})\.?(?:\s+(20\d\d))?", t, re.I)
    if m: return pd.NaT, _d(m[1], m[2], m[3] or y0)
    m = re.search(rf"(?:mulai|sejak|pada)\s+(?:tanggal\s+)?(\d{{1,2}})\s+({_B})\.?(?:\s+(20\d\d))?", t, re.I)
    if m: return _d(m[1], m[2], m[3] or y0), pd.NaT
    return pd.NaT, pd.NaT


def tebak_lokasi(t: str, kabs) -> str:
    up = " " + re.sub(r"[^A-Z ]", " ", t.upper()) + " "
    for k in sorted(kabs, key=len, reverse=True):
        if f" {k} " in up or (k.startswith("KOTA ") and len(k) > 8 and f" {k[5:]} " in up):
            return k
    return "NASIONAL"


# ---------------------------------------------------------------- penyimpanan
def load() -> pd.DataFrame:
    try:
        d = pd.read_csv(DB, dtype=str)
    except Exception:
        d = pd.DataFrame(columns=COLS)
    for c in COLS:
        if c not in d: d[c] = None
    for c in ("tanggal", "mulai", "selesai"):
        d[c] = pd.to_datetime(d[c], errors="coerce")
    d["ppt"] = d.ppt.astype(str).str.lower().isin(["true", "1"])
    d["operator"] = d.merek.map(MEREK)
    for c in ("judul", "caption_en", "sumber", "url", "foto", "jenis"):
        d[c] = d[c].fillna("")
    d["lokasi"] = d.lokasi.fillna("NASIONAL")
    return d.dropna(subset=["operator", "tanggal"])[COLS].reset_index(drop=True)


def write(d: pd.DataFrame):
    x = d[COLS].copy()
    for c in ("tanggal", "mulai", "selesai"):
        x[c] = pd.to_datetime(x[c], errors="coerce").dt.strftime("%Y-%m-%d")
    tmp = DB + ".tmp"
    x.to_csv(tmp, index=False)
    os.replace(tmp, DB)


def add(new: pd.DataFrame) -> int:
    old = load()
    n = new.copy()
    for c in COLS:
        if c not in n: n[c] = None
    n["id"] = [uuid.uuid4().hex[:10] for _ in range(len(n))]
    n["operator"] = n.merek.map(MEREK)
    k = lambda d: d.url.fillna("").where(d.url.fillna("") != "", d.judul.fillna("") + d.caption_en.fillna("") + d.foto.fillna("")).astype(str) + "|" + d.merek.astype(str)
    n = n[~k(n).isin(set(k(old)))]
    if len(n):
        write(pd.concat([old, n[COLS]], ignore_index=True) if len(old) else n)
    return len(n)


def hapus(i: str):
    d = load()
    for f in d[d.id == i].foto:
        p = os.path.join(FOTO, os.path.basename(f)) if f else ""
        if p and os.path.exists(p): os.remove(p)
    write(d[d.id != i])


def simpan_foto(blob: bytes) -> str:
    """Perkecil, tegakkan sesuai orientasi kamera, dan buang metadata."""
    import io
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(blob))).convert("RGB")
    im.thumbnail((1600, 1600))
    os.makedirs(FOTO, exist_ok=True)
    nm = uuid.uuid4().hex[:12] + ".jpg"
    im.save(os.path.join(FOTO, nm), quality=86)
    return nm


def path_foto(f):
    p = os.path.join(FOTO, os.path.basename(str(f))) if f else ""
    return p if p and os.path.exists(p) else None


def terbaru(d: pd.DataFrame, hari=HARI, now=None) -> pd.DataFrame:
    """Yang terlihat atau masih berjalan dalam 2 bulan terakhir, plus statusnya."""
    now = pd.Timestamp(now or date.today())
    if d.empty: return d.assign(status=[])
    lim = now - pd.Timedelta(days=hari)
    x = d[((d.tanggal >= lim) | (d.selesai >= lim)) & (d.tanggal <= now + pd.Timedelta(days=1))].copy()
    x["status"] = ["Selesai" if pd.notna(b) and b < now else "Akan Datang" if pd.notna(a) and a > now else "Berjalan" if pd.notna(b) else "Terpantau"
                   for a, b in zip(x.mulai, x.selesai)]
    return x.sort_values("tanggal", ascending=False).reset_index(drop=True)


def relevan(d: pd.DataFrame, operator: str, kabs=(), n=1) -> pd.DataFrame:
    """Strategi satu operator; yang lokasinya cocok didahulukan, lalu yang masih berjalan, lalu yang terbaru."""
    if d.empty: return d
    x = d[(d.operator == operator) & (d.lokasi.isin(list(kabs) + ["NASIONAL", "CIRCLE JAVA"])) & (d.status != "Selesai")].copy()
    x["_l"] = x.lokasi.isin(list(kabs)); x["_s"] = x.status == "Berjalan"
    return x.sort_values(["_l", "ppt", "_s", "tanggal"], ascending=False).head(n).drop(columns=["_l", "_s"])


def caption(r) -> str:
    """Teks Inggris untuk PPT; bila kosong disusun dari label supaya PPT tetap berbahasa Inggris."""
    return r.caption_en or f"{r.merek} {JENIS.get(r.jenis, ('Promotion',))[0].lower()}"


# ---------------------------------------------------------------- scraping
def sources() -> pd.DataFrame:
    try:
        d = pd.read_csv(SRC)
        d["aktif"] = d.aktif.astype(bool)
        return d
    except Exception:
        return pd.DataFrame(columns=["aktif", "jenis", "isi"])


_robots: dict = {}


def _allowed(url):
    import requests
    p = urlparse(url); host = f"{p.scheme}://{p.netloc}"
    if host not in _robots:
        r = rp.RobotFileParser()
        try:
            t = requests.get(host + "/robots.txt", headers={"User-Agent": UA}, timeout=10)
            r.parse(t.text.splitlines() if t.status_code == 200 else [])
        except Exception:
            r.parse([])
        _robots[host] = r
    return _robots[host].can_fetch(UA, url)


def _get(url):
    import requests
    try:
        r = requests.get(url, headers={"User-Agent": UA, "Accept-Language": "id"}, timeout=25)
    except Exception as e:
        return None, f"Tidak bisa terhubung ({type(e).__name__})."
    return (r, "") if r.status_code == 200 else (None, f"Situs menjawab kode {r.status_code}.")


FEED = "https://news.google.com/rss/search?q={q}&hl=id&gl=ID&ceid=ID:id"


def baca_feed(xml: bytes, kabs=(), now=None, hari=HARI) -> pd.DataFrame:
    """RSS berita -> strategi. Artikel lama, daftar harga, dan berita tanpa unsur promo dibuang."""
    now = pd.Timestamp(now or date.today()); rows = []
    for it in ET.fromstring(xml).iter("item"):
        g = lambda k: (it.findtext(k) or "").strip()
        ttl, src = g("title"), g("source")
        if src and ttl.endswith(" - " + src): ttl = ttl[: -len(src) - 3]
        desc = re.sub(r"<[^>]+>|&nbsp;", " ", g("description"))
        try:
            pub = pd.Timestamp(email.utils.parsedate_to_datetime(g("pubDate"))).tz_localize(None).normalize()
        except Exception:
            continue
        if pub < now - pd.Timedelta(days=hari) or pub > now + pd.Timedelta(days=1): continue
        rows.append(_row(ttl, f"{ttl}. {desc}", pub, src, g("link"), kabs))
    return pd.DataFrame([r for r in rows if r], columns=COLS)


def _row(ttl, teks, tgl, src, url, kabs, merek=None):
    mk, jn = tebak_merek(ttl) or merek or tebak_merek(teks), tebak_jenis(ttl) or tebak_jenis(teks)
    if not mk or not jn or _HP.search(ttl): return None
    a, b = tebak_periode(teks, tgl)
    return dict(asal="Web", operator=MEREK[mk], merek=mk, jenis=jn, judul=ttl[:160], caption_en="", tanggal=tgl, mulai=a, selesai=b,
                lokasi=tebak_lokasi(ttl, kabs), sumber=src, url=url, foto="", ppt=False)


def baca_halaman(html: str, url: str, kabs=(), now=None) -> pd.DataFrame:
    """Satu halaman promo atau artikel -> satu strategi."""
    from bs4 import BeautifulSoup
    s = BeautifulSoup(html, "html.parser")
    meta = lambda *n: next((t["content"] for k in n for t in s.find_all("meta", attrs={"property": k}) + s.find_all("meta", attrs={"name": k}) if t.get("content")), "")
    ttl = meta("og:title") or (s.title.get_text(strip=True) if s.title else "") or (s.h1.get_text(" ", strip=True) if s.h1 else "")
    pub = pd.to_datetime(meta("article:published_time", "publishdate", "date"), errors="coerce", utc=True)
    pub = pd.Timestamp(now or date.today()) if pd.isna(pub) else pub.tz_localize(None).normalize()
    for t in s(["script", "style", "nav", "footer", "aside"]): t.decompose()
    body = re.sub(r"\s+", " ", (s.find("article") or s.body or s).get_text(" ", strip=True))[:6000]
    r = _row(ttl.strip(), f"{ttl}. {meta('og:description', 'description')} {body}", pub, urlparse(url).netloc.replace("www.", ""), url, kabs, tebak_merek(url))
    return pd.DataFrame([r] if r else [], columns=COLS)


def scrape(src: pd.DataFrame, kabs=(), progress=None):
    out, log = [], []
    S = src[src.aktif.astype(bool)].reset_index(drop=True)
    for i, s in S.iterrows():
        if progress: progress((i + .3) / len(S), f"Mencari: {s.isi[:60]}")
        n, st = 0, ""
        berita = s.jenis == "Kata kunci berita"
        url = FEED.format(q=quote_plus(f"{s.isi} when:{HARI}d")) if berita else str(s.isi).strip()
        if not berita and not url.lower().startswith(("http://", "https://")):
            st = "Alamat harus diawali http:// atau https://"
        elif not berita and not _allowed(url):
            st = "Situs tidak mengizinkan pengambilan otomatis."
        else:
            r, st = _get(url)
            if r is not None:
                try:
                    d = baca_feed(r.content, kabs) if berita else baca_halaman(r.text, url, kabs)
                    n = len(d)
                    if n: out.append(d)
                    else: st = "Terbuka, tapi tidak ada strategi baru yang terbaca."
                except ET.ParseError:
                    st = "Jawaban tidak bisa dibaca sebagai berita."
        log.append((s.isi, "Berhasil" if n else "Kosong", n, st))
        time.sleep(1.2)
    d = pd.concat(out, ignore_index=True) if out else pd.DataFrame(columns=COLS)
    if len(d):
        d["_k"] = d.merek + d.judul.str.lower().str.replace(r"[^a-z0-9]", "", regex=True).str[:45]
        d = d.sort_values("tanggal", ascending=False).drop_duplicates("_k").drop(columns="_k").reset_index(drop=True)
    return d, pd.DataFrame(log, columns=["Sumber", "Hasil", "Ditemukan", "Keterangan"])
