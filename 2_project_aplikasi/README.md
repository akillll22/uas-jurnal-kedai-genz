# Kedai Gen Z — Sistem Web Operasional & Promosi Terpadu (POS, Quick Order QR & K-Means)

Implementasi full-stack berbasis **Python FastAPI + SQLite + Web UI** sesuai analisis pada `Rencana Pengembangan Aplikasi Kedai Gen Z.docx`.

## Fitur Utama
- **50% Front-Office Promosi & Quick Order QR (`/` & `/order`)**:
  - Etalase Paket Promo & Smart Bundling (otomatis nonaktif jika stok komponen habis).
  - Katalog Menu digital berbasis SKU (`JJN-001`, `MNM-001`), stok harian *real-time*, dan pilihan varian rasa/level pedas.
  - Quick Order **tanpa login**, generator QR Code SVG meja/gerobak, penerusan ke WhatsApp, dan **Cross-Selling Prompt** minuman otomatis.
  - Papan Antrean Pelanggan Live.
- **50% Back-Office Penjualan Kasir POS & Manajemen**:
  - **Tap POS Kasir Cepat (`/pos`)**: pencarian SKU/nama, Tunai (hitung kembalian) & QRIS, struk transaksi, pemotongan stok atomik.
  - **Live Order Board (`/board`)**: antrean gabungan `web_qr`, `whatsapp`, dan `pos_kasir` dengan pemulihan stok otomatis jika dibatalkan.
  - **Master Produk & Siklus Modal (`/master`)**: CRUD menu, HPP, reset stok harian, catatan siklus belanja modal (`Rp100.000–Rp200.000`), dan manajemen promo.
  - **Laporan Keuangan & Ekspor CSV (`/reports`)**: omzet kotor, HPP terpakai, laba kotor, siklus belanja, dan unduh CSV.
- **Mesin Analitik K-Means & Smart Bundling (`/analytics` & `/api/cluster`)**:
  - Normalisasi Min-Max pada $X_1$ (qty terjual), $X_2$ (frekuensi struk), dan $X_3$ (rasio margin HPP).
  - Evaluasi **Elbow Method (WCSS)**, **Silhouette Score**, **Davies-Bouldin Index (DBI)**, serta log pergeseran centroid.
  - Generator **Smart Bundling** lintas klaster (*Best Seller* × *Slow-Moving*) dengan batas aman harga > total HPP, pembobotan *co-occurrence*, dan aktivasi promo 1-klik.
  - Validasi **Pydantic v2** (`HTTP 422`) dan penanganan dataset kosong/kurang dari `k`.

## Cara Menjalankan
### Cara Instan (1-Klik)
Klik dua kali file `Jalankan Kedai Gen Z.bat` di folder proyek (atau jalankan `python run_app.py`). Script akan otomatis menyalakan server dan langsung membuka `http://127.0.0.1:8000` di browser.

### Lewat Terminal Manual
```bash
cd "c:\Users\Lenovo\Documents\Mobile Programing\Blueprint\kedai-genz-app"
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Buka di browser: `http://127.0.0.1:8000`

### Akun Demo Back-Office (`/login`)
- **Owner (Akses Penuh)**: `owner@kedaigenz.id` / `owner123`
- **Kasir (POS & Antrean)**: `kasir@kedaigenz.id` / `kasir123`

## Menjalankan Pengujian Otomatis
```bash
pytest -v
```
