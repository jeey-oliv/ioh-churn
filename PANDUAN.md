# Panduan IOH Growth Studio

Dashboard untuk membaca market share, churn, dan kebutuhan pelanggan baru IOH di Circle Java, lalu mengubahnya menjadi strategi per klaster dan PPT.

## Menjalankan di Windows
1. Pasang Python 3.11 atau lebih baru dari python.org. Saat memasang, centang **Add python.exe to PATH**.
2. Ekstrak folder ini, lalu klik dua kali **JALANKAN.bat**. Pertama kali butuh internet untuk mengunduh komponen.
3. Browser terbuka sendiri. Kalau tidak, buka `http://localhost:8501`.
4. Untuk berhenti, tutup jendela hitamnya.

Mac atau Linux: `pip install -r requirements.txt`, lalu `streamlit run app.py`.

## Memakai Data Baru
Buka menu **Beranda**, lalu unggah file. Kalau punya dua file, pilih **sekaligus**. Setelah terbaca, dashboard pindah ke Ringkasan dan semua menu dihitung ulang.

| File | Status | Isi |
|---|---|---|
| Market share (`ms_soga_churn…xlsx`) | Wajib | Pelanggan, pelanggan baru, dan churn mingguan tiap operator per kabupaten |
| RGU dan pembelian paket | Opsional | Dari Power BI. Pakai `template/template_rgu.xlsx` |

- Bulan lengkap terakhir dicari otomatis, dan target dihitung untuk 3 bulan sesudahnya.
- Tanpa unggahan, dashboard memakai data contoh dan menandainya.
- Data yang tidak ada dilewati, di dashboard maupun PPT.

## Pengelompokan Operator
Satu perusahaan dihitung sebagai satu operator, otomatis saat file dibaca:
- **IOH**: IM3 dan Tri
- **XLSF**: XL, AXIS, dan Smartfren
- **Telkomsel**: Telkomsel dan by.U. Kalau by.U tidak ada di data, yang dipakai Telkomsel saja.

Aturannya ada di `PERUSAHAAN` dalam `core/data.py`.

## Nama Klaster
Kuat & Aman, Kuat tapi Turun, Sedang & Turun, Sedang & Stabil, Lemah & Bocor, Lemah tapi Berpeluang. "Kuat" berarti share IOH mendekati atau di atas rata-rata circle. Nama bisa diubah di `core/strategy.py`.

## Susunan Tiap Menu
Bagian atas berisi kesimpulan untuk semua orang. Penjelasan statistiknya ada di bawah, di **Bagaimana Angka Ini Didapat?**

## Mencatat Strategi Kompetitor
Menu **Kompetitor** mencatat cara kompetitor menarik pelanggan: undian, bonus, hadiah barang, event, dan sejenisnya. Daftar harga tidak dibahas di sini.
1. **Scraping Web.** Klik *Cari Strategi Terbaru*, periksa hasilnya, centang yang benar, lalu simpan. Kata kuncinya bisa diatur.
2. **Unggah Foto.** Pilih foto, tulis caption dalam bahasa Inggris, lalu isi operator, jenis, lokasi, dan tanggal.

Centang **Masukkan ke PPT** untuk memilih yang tampil di presentasi: maksimal 6 strategi dan 4 foto. Lokasi yang diisi membuat temuan muncul di Profil Kabupaten. Yang lebih lama dari 2 bulan disembunyikan, kecuali masih berjalan.

Catatan tersimpan di `data/strategi_kompetitor.csv` dan `data/foto`. Salin keduanya untuk cadangan.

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
| Jenis strategi kompetitor dan tanggapannya | `core/kompetitor.py` |
| Isi slide | `core/ppt.py` |

Folder ini berisi data internal. Jangan diunggah ke tempat publik.

Folder `arsip_market_finding` berisi pembaca harga paket dari versi sebelumnya, disimpan untuk dashboard Market Finding nanti. Dashboard ini tidak memakainya.
