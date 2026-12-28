"""Kalimat kesimpulan otomatis untuk dashboard."""
import pandas as pd

from .fmt import bulan, num, op, pct, pp, rentang, short


def pasar(B):
    m = B.months[B.months.grp == "IOH"].set_index("month")
    now = m.iloc[-1]
    yr = m.index[-1] - pd.DateOffset(years=1)
    r3 = m.iloc[max(-4, -len(m))]
    ref, lab = (m.loc[yr], f"dibanding {bulan(yr)}") if yr in m.index else (r3, "dibanding 3 bulan lalu")
    return dict(now=now, lab=lab, ref=ref.name, d_ms=(now.base_sh - ref.base_sh) * 100, d_soga=(now.ga_sh - ref.ga_sh) * 100,
                d_churn=(now.churn_sh - ref.churn_sh) * 100, month=m.index[-1])


def judul_pasar(B):
    p = pasar(B)
    a = "naik" if p["d_ms"] > .05 else "turun" if p["d_ms"] < -.05 else "bertahan"
    if p["d_soga"] < -.5 and a != "turun":
        return f"Share IOH {a}, tapi makin sedikit pelanggan baru yang memilih IOH"
    if p["d_churn"] > .5 and a == "turun":
        return "Share IOH turun karena makin banyak pelanggan yang pergi"
    return f"Share IOH {a} di {pct(p['now'].base_sh)}"


def utama(B):
    T = B.T
    if T["ekstra"] <= 0:
        return f"Laju sekarang sudah cukup untuk mencapai share {pct(T['share_target'])}"
    return f"Kurang {short(T['ekstra'])} pelanggan baru untuk mencapai share {pct(T['share_target'])}"


def temuan(B, merah="#E60012", hijau="#2E7D5B"):
    T, p = B.T, pasar(B)
    w = lambda ok: hijau if ok else merah
    o = [(pp(p["d_ms"]), "Market share", f"Sekarang {pct(p['now'].base_sh, 2)}, {p['lab']}.", w(p["d_ms"] >= 0)),
         (pp(p["d_soga"]), "Pangsa pelanggan baru", f"Dari semua pelanggan baru di pasar, {pct(p['now'].ga_sh, 0)} memilih IOH.", w(p["d_soga"] >= 0))]
    if B.R is not None:
        d = B.R.sort_values("ms_delta").iloc[0]
        if d.ms_delta < -.1:
            o.append((pp(d.ms_delta), f"Klaster {d.nama}", f"{int(d.n_kab)} kabupaten. Yang paling naik di sana {op(d.naik)}.", merah))
    r = B.q.get("rgu_stat", {}).get(("RGU90D", "Circle Java"))
    if r and r["from_peak"] < -.005:
        o.append((f"−{num(-r['from_peak'] * 100)}%", "Pelanggan aktif (RGU90D)", f"Dari {short(r['peak'])} ({bulan(r['peak_month'])}) menjadi {short(r['now'])}.", merah))
    else:
        o.append((pct(T["churn"] / T["total"], 0) if T["total"] else "–", "Hanya untuk menutup churn", f"Porsi pelanggan baru yang habis menggantikan pelanggan pergi.", merah))
    return o


SUMBER = "Sumber: data Facebook market share yang dinormalisasi. Dipakai untuk melihat arah dan prioritas, bukan target penjualan resmi."
