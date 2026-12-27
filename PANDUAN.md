# Panduan IOH Growth Studio

Dashboard untuk membaca market share, churn, dan kebutuhan pelanggan baru IOH di Circle Java, lalu mengubahnya menjadi strategi per klaster dan PPT.

## Menjalankan di Windows
1. Pasang Python 3.11 atau lebih baru dari python.org. Saat memasang, centang **Add python.exe to PATH**.
2. Ekstrak folder ini, lalu klik dua kali **JALANKAN.bat**. Pertama kali butuh internet untuk mengunduh komponen.
3. Browser terbuka sendiri. Kalau tidak, buka `http://localhost:8501`.
4. Untuk berhenti, tutup jendela hitamnya.

Mac atau Linux: `pip install -r requirements.txt`, lalu `streamlit run app.py`.

## Memakai data baru
Unggah lewat panel kiri. Kalau punya dua file, unggah **sekaligus**.

| File | Status | Isi |
|---|---|---|
| Market share (`ms_soga_churn…xlsx`) | Wajib | Base, pelanggan baru, dan churn mingguan tiap operator per kabupaten |
| RGU dan pembelian paket | Opsional | Dari Power BI. Pakai `template/template_rgu.xlsx` |

- Bulan lengkap terakhir dicari otomatis, dan target dihitung untuk 3 bulan sesudahnya.
- Kalau file RGU tidak ada, bagian itu dilewati di dashboard dan PPT.
- Kalau nama kolomnya berbeda, dashboard meminta Anda mencocokkannya.
- Buka **Data yang terbaca** di panel kiri untuk melihat apa saja yang dihitung.
- Untuk mengganti data bawaan, ganti file di folder `data`.

## Memperbarui harga kompetitor
Halaman **Kompetitor** punya tiga cara:
1. **Ambil dari web.** Cocok untuk artikel dan halaman biasa. Situs operator sering perlu mode `browser`.
2. **Tempel teks.** Salin daftar paket dari aplikasi atau situs, lalu tempel. Ini yang paling andal.
3. **Unggah file** dengan kolom `merek, paket, harga, kuota_gb, hari`.

Mode `browser` perlu dipasang sekali. Buka Command Prompt di folder ini:
```
.venv\Scripts\python.exe -m pip install playwright
.venv\Scripts\python.exe -m playwright install chromium
```
Harga bawaan tercatat 27 September 2026 dari pemberitaan dan agen. Perbarui sebelum dipakai.

## Logo dan template
- Simpan logo resmi sebagai `assets/logo.png` supaya muncul di dashboard.
- PPT memakai `template/ioh_template.pptx` dan font Indosat. Di komputer tanpa font itu, PowerPoint memakai font pengganti.

## Membaca angkanya
- Data market share berasal dari Facebook dan sudah dinormalisasi. Pakai untuk **arah dan prioritas**, bukan target penjualan resmi.
- Angka pelanggan baru di sini tidak sama dengan GrossAdd di Power BI.
- Naiknya share kompetitor tidak membuktikan pelanggan IOH pindah ke sana.
- Strategi adalah usulan awal. Uji di beberapa kabupaten dengan kabupaten pembanding.

## Mengubah aturan
| Yang diubah | Lokasi |
|---|---|
| Peran klaster, bobot, dan aksi | `core/strategy.py` |
| Rumus kebutuhan pelanggan baru | `core/target.py` |
| Cara prediksi | `core/forecast.py` |
| Isi slide | `core/ppt.py` |

Folder ini berisi data internal. Jangan diunggah ke tempat publik.
