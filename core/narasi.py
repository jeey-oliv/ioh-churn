"""Kalimat kesimpulan otomatis, dipakai bersama oleh dashboard dan PPT."""
import pandas as pd

from .fmt import bulan, kab, num, op, pct, pp, rentang, sgn, short


def pasar(B):
    """Perubahan share, pangsa pelanggan baru, dan pangsa churn IOH: vs tahun lalu (atau 3 bulan bila data pendek)."""
    m = B.months[B.months.grp == "IOH"].set_index("month")
    now = m.iloc[-1]
    yr = m.index[-1] - pd.DateOffset(years=1)
    ref, lab = (m.loc[yr], f"dibanding {bulan(yr)}") if yr in m.index else (m.iloc[max(-4, -len(m))], "dibanding 3 bulan sebelumnya")
    r3 = m.iloc[max(-4, -len(m))]
    return dict(now=now, lab=lab, ref=ref.name, d_ms=(now.base_sh - ref.base_sh) * 100, d_soga=(now.ga_sh - ref.ga_sh) * 100,
                d_churn=(now.churn_sh - ref.churn_sh) * 100, d3_ms=(now.base_sh - r3.base_sh) * 100, month=m.index[-1])


def judul_pasar(B):
    p = pasar(B)
    a = "naik" if p["d_ms"] > .05 else "turun" if p["d_ms"] < -.05 else "bertahan"
    if p["d_soga"] < -.5 and a != "turun":
        return f"Share IOH {a}, tetapi pangsa pelanggan barunya melemah"
    if p["d_churn"] > .5 and a == "turun":
        return "Share IOH turun seiring naiknya pangsa churn"
    return f"Share IOH {a} di {pct(p['now'].base_sh)}"


def utama(B):
    T = B.T
    if T["ekstra"] <= 0:
        return f"Laju sekarang sudah cukup untuk mencapai share {pct(T['share_target'])}"
    return f"Untuk mencapai share {pct(T['share_target'])}, IOH perlu {short(T['ekstra'])} pelanggan baru di atas laju sekarang"


def temuan(B) -> list[tuple[str, str]]:
    T, p, out = B.T, pasar(B), []
    out.append((judul_pasar(B), f"Share {pct(p['now'].base_sh)} ({pp(p['d_ms'])} {p['lab']}). Pangsa pelanggan baru {pp(p['d_soga'])}, pangsa churn {pp(p['d_churn'])}."))
    arah = "turun" if T["share_tanpa_aksi"] < T["share"] else "naik"
    out.append((f"Tanpa perubahan, share cenderung {arah} ke {pct(T['share_tanpa_aksi'])}",
                f"Pada laju sekarang, {short(T['laju'])} pelanggan baru masuk selama {rentang(B.hz)}, sementara {short(T['churn'])} diperlukan hanya untuk menutup churn."))
    if B.R is not None:
        d = B.R.sort_values("ms_delta").iloc[0]
        if d.ms_delta < -.3:
            out.append((f"{d.nama} kehilangan share paling besar", f"{int(d.n_kab)} kabupaten, share {pp(d.ms_delta)} dalam {B.W} minggu. Yang paling naik di sana: {op(d.naik)} ({pp(d.naik_pp)})."))
    r = B.q.get("rgu_stat", {}).get(("RGU90D", "Circle Java"))
    if r and r["from_peak"] < -.02:
        out.append((f"Pelanggan aktif (RGU90D) turun {pct(-r['from_peak'], 0)} dari puncaknya",
                    f"Dari {short(r['peak'])} pada {bulan(r['peak_month'])} menjadi {short(r['now'])} pada {bulan(r['month'])}."))
    elif B.q.get("pasif"):
        out.append(("Pelanggan baru makin jarang membeli paket", "Pembelian paket oleh pelanggan 0–1 bulan turun tajam."))
    return out


SUMBER = "Sumber: data Facebook market share yang dinormalisasi. Angka menunjukkan arah dan prioritas, bukan target penjualan resmi."
