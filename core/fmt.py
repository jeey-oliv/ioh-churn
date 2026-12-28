"""Format angka gaya Indonesia."""
import math

BLN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def _ok(x):
    return x is not None and not (isinstance(x, float) and math.isnan(x))


def num(x, d=0):
    if not _ok(x):
        return "–"
    return f"{x:,.{d}f}".replace(",", "§").replace(".", ",").replace("§", ".")


def short(x, d=None):
    """1.234.567 -> '1,23 juta'"""
    if not _ok(x):
        return "–"
    a = abs(x)
    if a >= 1e12: return num(x / 1e12, 2 if d is None else d) + " triliun"
    if a >= 1e9: return num(x / 1e9, 2 if d is None else d) + " miliar"
    if a >= 999_500: return num(x / 1e6, 2 if d is None else d) + " juta"
    if a >= 1e4: return num(x / 1e3, 0 if d is None else d) + " ribu"
    return num(x)


def pct(x, d=1):
    return num(x * 100, d) + "%" if _ok(x) else "–"


def pp(x, d=2):
    """x dalam poin persen, dengan tanda."""
    return (("+" if x > 0 else "−" if x < 0 else "") + num(abs(x), d) + " poin") if _ok(x) else "–"


def sgn(x):
    return ("+" if x > 0 else "−" if x < 0 else "") + short(abs(x)) if _ok(x) else "–"


def bulan(ts, th=True):
    return BLN[ts.month - 1] + (f" {ts.year}" if th else "")


def rentang(ms):
    a, b = ms[0], ms[-1]
    return f"{bulan(a, a.year != b.year)}–{bulan(b)}"


def kab(s):
    return str(s).title()


def op(s):
    return {"TELKOMSEL": "Telkomsel", "XL": "XL/AXIS", "SMARTFREN": "Smartfren", "INDOSAT": "IM3", "HUTCHISON": "Tri"}.get(s, str(s).title())


_KECIL = {"di", "ke", "dari", "dan", "yang", "untuk", "pada", "dengan", "atau", "dalam", "oleh", "per", "tetapi", "tapi", "agar", "bila", "kalau", "serta",
          "of", "the", "a", "an", "and", "to", "in", "on", "for", "but", "with", "by", "vs", "at", "than", "from", "or", "is"} - {"is"}


def judul(t: str) -> str:
    """Huruf Kapital di Awal Kata; kata tugas tetap kecil, singkatan dan angka tidak diubah."""
    out, awal = [], True
    for w in str(t).split(" "):
        inti = w.strip("(),.:;?!\"'")
        if inti and (awal or inti.lower() not in _KECIL) and inti[0].islower():
            i = w.index(inti[0]); w = w[:i] + w[i].upper() + w[i + 1:]
            if "-" in w: w = "-".join(p[:1].upper() + p[1:] if p.lower() not in _KECIL else p for p in w.split("-"))
        elif inti and not awal and inti.lower() in _KECIL and inti != inti.upper():
            w = w.lower()
        elif inti and "-" in inti and inti[0].isupper() and not any(ch.isdigit() for ch in inti):
            w = "-".join(p[:1].upper() + p[1:] for p in w.split("-"))
        out.append(w)
        if inti: awal = w.endswith((":", "?", "."))
    return " ".join(out)
