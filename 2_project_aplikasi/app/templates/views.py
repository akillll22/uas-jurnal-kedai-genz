"""HTML page body builders for Front-Office and Back-Office views."""

from __future__ import annotations

from datetime import datetime, timedelta


def storefront_view(table_label: str = "Meja-1") -> str:
    return f"""
<div class="card card-promo mb-2">
  <div class="flex-between" style="flex-wrap:wrap;gap:1rem;">
    <div>
      <span class="badge" style="background:#1e3a5f;color:#fff;">50% PROMOSI DIGITAL • QUICK ORDER QR</span>
      <h1 style="margin:0.4rem 0 0.2rem;font-size:1.45rem;color:#1e3a5f;">Jajanan & Minuman Kedai Gen Z</h1>
      <p class="text-muted" style="margin:0;color:#78350f;">
        Pesan cepat tanpa login! Pilih paket bundling hemat atau menu favoritmu, lalu dapatkan Nomor Antrean Digital.
      </p>
    </div>
    <div style="display:flex;gap:0.5rem;flex-wrap:wrap;">
      <button class="btn btn-primary" onclick="openQrModal()">QR Meja / Cetak</button>
      <a class="btn btn-outline" href="#antrean-live">Pantau Antrean</a>
    </div>
  </div>
</div>

<section class="mb-2">
  <div class="flex-between mb-2">
    <h2 style="margin:0;font-size:1.15rem;color:#1e3a5f;">Etalase Paket Promo & Smart Bundling</h2>
    <span class="text-muted">Rekomendasi berbasis K-Means</span>
  </div>
  <div id="promo-grid" class="grid grid-2"></div>
</section>

<div class="pos-layout mt-2">
  <div>
    <div class="flex-between mb-2" style="flex-wrap:wrap;">
      <h2 style="margin:0;font-size:1.15rem;color:#1e3a5f;">Katalog Menu</h2>
      <div id="category-pills" class="pill-tabs" style="margin:0;"></div>
    </div>
    <div id="menu-grid" class="grid grid-2"></div>
  </div>

  <aside class="card" style="position:sticky;top:4.6rem;">
    <div class="flex-between mb-2">
      <h3 style="margin:0;color:#1e3a5f;">Keranjang Quick Order</h3>
      <span class="badge badge-steady" id="table-badge">{table_label}</span>
    </div>

    <div class="mb-2">
      <label for="cust-name">Nama Pemanggil *</label>
      <input id="cust-name" class="input" placeholder="Contoh: Raka / Meja 2" />
    </div>
    <div class="mb-2">
      <label for="table-input">Meja / Keterangan</label>
      <input id="table-input" class="input" value="{table_label}" />
    </div>

    <div id="cart-items" style="max-height:240px;overflow-y:auto;margin-bottom:0.75rem;">
      <p class="text-muted">Keranjang masih kosong. Pilih menu di sebelah kiri.</p>
    </div>

    <div id="cross-sell-box" class="card" style="display:none;background:#f0fdf4;border:1px solid #86efac;margin-bottom:0.75rem;padding:0.75rem;">
      <div style="font-weight:700;font-size:0.86rem;color:#166534;">Saran Pelengkap Minuman Segar!</div>
      <div class="text-muted" style="font-size:0.8rem;margin-bottom:0.45rem;">Biar makin nikmat makan jajanan, tambah minuman yuk:</div>
      <div id="cross-sell-list" style="display:flex;flex-wrap:wrap;gap:0.4rem;"></div>
    </div>

    <div class="mb-2">
      <label for="pay-method">Metode Pembayaran di Kasir</label>
      <select id="pay-method">
        <option value="cash">Tunai (Cash)</option>
        <option value="qris">QRIS</option>
      </select>
    </div>

    <div class="flex-between" style="font-size:1.08rem;font-weight:800;margin:0.75rem 0;">
      <span>Total Bayar</span>
      <span id="cart-total">Rp0</span>
    </div>

    <button id="btn-submit-order" class="btn btn-teal" style="width:100%;" onclick="submitPublicOrder('web_qr')">
      Kirim Pesanan & Ambil Antrean
    </button>
    <button id="btn-submit-wa" class="btn btn-outline mt-1" style="width:100%;" onclick="submitPublicOrder('whatsapp')">
      Pesan & Lanjutkan via WhatsApp
    </button>

    <div id="order-ticket-box" class="card mt-2" style="display:none;background:#eff6ff;border-color:#60a5fa;">
      <div style="font-weight:700;color:#1e3a5f;">Pesanan Terkirim!</div>
      <div style="font-size:1.6rem;font-weight:900;color:#0f766e;" id="ticket-queue">A-001</div>
      <div class="text-muted" id="ticket-info"></div>
      <a id="ticket-wa-link" href="#" target="_blank" class="btn btn-emerald btn-sm mt-1" style="display:none;width:100%;">Buka Chat WhatsApp</a>
    </div>
  </aside>
</div>

<section id="antrean-live" class="card mt-3">
  <div class="flex-between mb-2">
    <h3 style="margin:0;color:#1e3a5f;">Papan Antrean Pelanggan (Live)</h3>
    <button class="btn btn-outline btn-sm" onclick="loadPublicQueue()">Muat Ulang</button>
  </div>
  <div id="public-queue-list" class="grid grid-4"></div>
</section>

<div id="variant-modal" class="modal-backdrop">
  <div class="modal-box">
    <h3 id="var-modal-title" style="margin-top:0;color:#1e3a5f;">Pilih Varian</h3>
    <div id="var-modal-options" class="grid"></div>
    <div class="mt-2" style="text-align:right;">
      <button class="btn btn-outline" onclick="closeVariantModal()">Tutup</button>
    </div>
  </div>
</div>

<div id="qr-modal" class="modal-backdrop">
  <div class="modal-box" style="text-align:center;">
    <h3 style="margin-top:0;color:#1e3a5f;">QR Code Quick Order Meja</h3>
    <div class="mb-2" style="text-align:left;">
      <label for="qr-table-name">Label Meja / Gerobak</label>
      <input id="qr-table-name" class="input" value="{table_label}" oninput="renderQrPoster()" />
    </div>
    <div id="qr-svg-container" style="margin:0.75rem auto;"></div>
    <p id="qr-url-preview" class="text-muted" style="word-break:break-all;font-size:0.78rem;"></p>
    <div style="display:flex;gap:0.5rem;justify-content:center;" class="mt-2">
      <button class="btn btn-primary btn-sm" onclick="window.print()">Cetak QR</button>
      <button class="btn btn-outline btn-sm" onclick="document.getElementById('qr-modal').classList.remove('open')">Tutup</button>
    </div>
  </div>
</div>
"""


def login_view() -> str:
    return """
<div style="max-width:430px;margin:2.5rem auto;">
  <div class="card">
    <h2 style="margin-top:0;color:#1e3a5f;">Login Back-Office Kedai Gen Z</h2>
    <p class="text-muted">Masuk sebagai Owner atau Kasir untuk mengakses Tap POS, Antrean Live, Modal Belanja, dan Analitik K-Means.</p>
    <div class="mb-2">
      <label for="login-email">Email</label>
      <input id="login-email" type="email" class="input" placeholder="owner@kedaigenz.id" />
    </div>
    <div class="mb-2">
      <label for="login-password">Kata Sandi</label>
      <input id="login-password" type="password" class="input" placeholder="••••••••" />
    </div>
    <button class="btn btn-primary" style="width:100%;" onclick="doLogin()">Masuk ke Sistem</button>

    <div class="card mt-3" style="background:#f8fafc;font-size:0.83rem;">
      <strong>Akun Demo Siap Pakai:</strong>
      <div>• Owner (Akses Penuh): <code>owner@kedaigenz.id</code> / <code>owner123</code></div>
      <div>• Kasir (POS & Antrean): <code>kasir@kedaigenz.id</code> / <code>kasir123</code></div>
      <div style="display:flex;gap:0.4rem;margin-top:0.5rem;">
        <button class="btn btn-outline btn-sm" onclick="fillLogin('owner@kedaigenz.id','owner123')">Isi Owner</button>
        <button class="btn btn-outline btn-sm" onclick="fillLogin('kasir@kedaigenz.id','kasir123')">Isi Kasir</button>
      </div>
    </div>
  </div>
</div>
<script>
  function fillLogin(email, pass) {
    document.getElementById("login-email").value = email;
    document.getElementById("login-password").value = pass;
  }
  async function doLogin() {
    const email = document.getElementById("login-email").value;
    const password = document.getElementById("login-password").value;
    const res = await fetch("/api/auth/login", {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({ email, password })
    });
    const data = await res.json();
    if (!res.ok) {
      showToast(data.detail || "Login gagal", true);
      return;
    }
    window.location.href = "/pos";
  }
</script>
"""


def pos_view() -> str:
    return """
<div class="flex-between mb-2" style="flex-wrap:wrap;">
  <div>
    <h1 style="margin:0;font-size:1.35rem;color:#1e3a5f;">Kasir Web Cepat (ATM Kasir Pintar)</h1>
    <span class="text-muted">50% Modul Penjualan & Kasir POS • Pemotongan Stok Atomik</span>
  </div>
  <div style="display:flex;gap:0.5rem;">
    <input id="pos-search" class="input" style="width:220px;" placeholder="Cari nama atau SKU (JJN-001)..." oninput="renderPosCatalog()" />
    <a href="/board" class="btn btn-outline">Lihat Antrean Live</a>
  </div>
</div>

<div class="pos-layout">
  <div>
    <div id="pos-cats" class="pill-tabs"></div>
    <h3 style="margin:0.25rem 0 0.5rem;font-size:1rem;color:#1e3a5f;">Menu & Varian Cepat</h3>
    <div id="pos-menu-grid" class="grid grid-3"></div>
    <h3 style="margin:1rem 0 0.5rem;font-size:1rem;color:#1e3a5f;">Paket Promo Bundling Aktif</h3>
    <div id="pos-promo-grid" class="grid grid-2"></div>
  </div>

  <aside class="card" style="position:sticky;top:4.6rem;">
    <h3 style="margin-top:0;color:#1e3a5f;">Struk Transaksi Kasir</h3>
    <div class="mb-2">
      <label for="pos-cust">Nama Pembeli</label>
      <input id="pos-cust" class="input" value="Pelanggan Walk-In" />
    </div>

    <div id="pos-cart-list" style="max-height:230px;overflow-y:auto;margin-bottom:0.75rem;">
      <p class="text-muted">Tap menu di sebelah kiri untuk menambahkan ke struk.</p>
    </div>

    <div class="mb-2">
      <label for="pos-payment">Metode Bayar</label>
      <select id="pos-payment" onchange="toggleCashInput()">
        <option value="cash">Tunai (Cash)</option>
        <option value="qris">QRIS</option>
      </select>
    </div>

    <div id="cash-box" class="mb-2">
      <label for="pos-cash-received">Uang Diterima (Rp)</label>
      <input id="pos-cash-received" type="number" class="input" value="0" oninput="updateChangeDisplay()" />
      <div style="display:flex;flex-wrap:wrap;gap:0.35rem;margin-top:0.35rem;">
        <button class="btn btn-outline btn-sm" onclick="setExactCash()">Uang Pas</button>
        <button class="btn btn-outline btn-sm" onclick="setCashNominal(10000)">10rb</button>
        <button class="btn btn-outline btn-sm" onclick="setCashNominal(20000)">20rb</button>
        <button class="btn btn-outline btn-sm" onclick="setCashNominal(50000)">50rb</button>
      </div>
      <div class="flex-between mt-1" style="font-size:0.9rem;">
        <span>Kembalian:</span>
        <strong id="pos-change" style="color:#0f766e;">Rp0</strong>
      </div>
    </div>

    <div class="flex-between" style="font-size:1.15rem;font-weight:800;margin:0.75rem 0;">
      <span>Total</span>
      <span id="pos-total">Rp0</span>
    </div>

    <button class="btn btn-emerald" style="width:100%;" onclick="submitPosOrder(true)">Bayar & Selesaikan Transaksi</button>
    <button class="btn btn-outline mt-1" style="width:100%;" onclick="submitPosOrder(false)">Kirim ke Antrean Dapur (Pending)</button>
  </aside>
</div>

<div id="pos-var-modal" class="modal-backdrop">
  <div class="modal-box">
    <h3 id="pos-var-title" style="margin-top:0;">Pilih Varian</h3>
    <div id="pos-var-options" class="grid"></div>
    <div class="mt-2" style="text-align:right;">
      <button class="btn btn-outline" onclick="document.getElementById('pos-var-modal').classList.remove('open')">Tutup</button>
    </div>
  </div>
</div>

<div id="receipt-modal" class="modal-backdrop">
  <div class="modal-box">
    <h3 style="margin-top:0;color:#1e3a5f;">Struk Transaksi Kedai Gen Z</h3>
    <pre id="receipt-content" style="background:#f8fafc;padding:0.85rem;border-radius:8px;font-size:0.82rem;white-space:pre-wrap;"></pre>
    <div style="display:flex;gap:0.5rem;justify-content:flex-end;">
      <button class="btn btn-primary btn-sm" onclick="window.print()">Cetak Struk</button>
      <button class="btn btn-outline btn-sm" onclick="document.getElementById('receipt-modal').classList.remove('open')">Tutup</button>
    </div>
  </div>
</div>
"""


def board_view() -> str:
    return """
<div class="flex-between mb-2" style="flex-wrap:wrap;">
  <div>
    <h1 style="margin:0;font-size:1.35rem;color:#1e3a5f;">Papan Manajemen Antrean Sore (Live Order Board)</h1>
    <span class="text-muted">Gabungan pesanan Web QR, WhatsApp, dan Walk-In POS • Auto-refresh setiap 5 detik</span>
  </div>
  <button class="btn btn-primary btn-sm" onclick="loadBoardOrders()">Refresh Sekarang</button>
</div>

<div class="grid grid-3">
  <div class="card">
    <h3 style="margin-top:0;color:#92400e;">Menunggu (Pending)</h3>
    <div id="col-pending" class="grid"></div>
  </div>
  <div class="card">
    <h3 style="margin-top:0;color:#075985;">Diproses (Processing)</h3>
    <div id="col-processing" class="grid"></div>
  </div>
  <div class="card">
    <h3 style="margin-top:0;color:#166534;">Selesai Hari Ini (Completed)</h3>
    <div id="col-completed" class="grid"></div>
  </div>
</div>
"""


def master_view() -> str:
    today = datetime.now().date().isoformat()
    end_30 = (datetime.now().date() + timedelta(days=30)).isoformat()
    return f"""
<div class="flex-between mb-2" style="flex-wrap:wrap;">
  <div>
    <h1 style="margin:0;font-size:1.35rem;color:#1e3a5f;">Manajemen Master Produk, Stok Harian & Siklus Modal</h1>
    <span class="text-muted">Pengelolaan SKU, HPP per porsi, batas kuota harian, dan catatan belanja Rp100.000–Rp200.000</span>
  </div>
  <button class="btn btn-amber" onclick="resetDailyStock()">Reset Semua Stok Harian ke Kuota Default</button>
</div>

<div class="grid grid-2">
  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Tambah Menu Baru</h3>
    <div class="grid grid-2">
      <div><label>Kategori</label><select id="new-menu-cat"></select></div>
      <div><label>Kode SKU</label><input id="new-menu-sku" class="input" placeholder="JJN-005" /></div>
      <div><label>Nama Menu</label><input id="new-menu-name" class="input" placeholder="Tahu Walik" /></div>
      <div><label>Harga Jual (Rp)</label><input id="new-menu-sell" type="number" class="input" value="5000" /></div>
      <div><label>HPP Modal (Rp)</label><input id="new-menu-hpp" type="number" class="input" value="2800" /></div>
      <div><label>Stok Harian</label><input id="new-menu-stock" type="number" class="input" value="20" /></div>
    </div>
    <div class="mt-1">
      <label>Varian (pisahkan koma)</label>
      <input id="new-menu-vars" class="input" placeholder="Original, Pedas Gurih" />
    </div>
    <button class="btn btn-primary mt-2" onclick="createMenu()">Simpan Menu Baru</button>
  </div>

  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Catat Siklus Belanja Bahan Baku</h3>
    <div class="grid grid-2">
      <div><label>Tanggal Belanja</label><input id="exp-date" type="date" class="input" value="{today}" /></div>
      <div><label>Total Modal Keluar (Rp)</label><input id="exp-spend" type="number" class="input" value="150000" /></div>
    </div>
    <div class="mt-1">
      <label>Rincian Belanja (tepung, cabai, sosis, kemasan)</label>
      <textarea id="exp-desc" rows="2" placeholder="Belanja tepung kanji, sosis Okey, cabai, cup..."></textarea>
    </div>
    <button class="btn btn-teal mt-2" onclick="createExpense()">Simpan Catatan Belanja</button>
  </div>
</div>

<div class="card mt-3">
  <h3 style="margin-top:0;color:#1e3a5f;">Daftar Master Menu, HPP & Stok Harian</h3>
  <div style="overflow-x:auto;">
    <table>
      <thead>
        <tr>
          <th>SKU</th><th>Nama Menu</th><th>Kategori</th><th>Harga Jual</th><th>HPP</th><th>Margin</th><th>Klaster</th><th>Stok Harian</th><th>Aksi</th>
        </tr>
      </thead>
      <tbody id="master-menu-tbody"></tbody>
    </table>
  </div>
</div>

<div class="grid grid-2 mt-3">
  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Etalase Promo & Paket Bundling</h3>
    <div id="master-promo-list"></div>
    <hr style="border:none;border-top:1px solid #e2e8f0;margin:0.9rem 0;" />
    <h4 style="margin:0 0 0.5rem;">Buat Paket Promo Manual</h4>
    <div class="grid grid-2">
      <div><label>Judul Paket</label><input id="p-title" class="input" placeholder="Paket Malam Jumat" /></div>
      <div><label>Harga Paket (Rp)</label><input id="p-price" type="number" class="input" value="8500" /></div>
      <div><label>Menu 1</label><select id="p-m1"></select></div>
      <div><label>Menu 2</label><select id="p-m2"></select></div>
      <div><label>Mulai</label><input id="p-start" type="date" class="input" value="{today}" /></div>
      <div><label>Berakhir</label><input id="p-end" type="date" class="input" value="{end_30}" /></div>
    </div>
    <button class="btn btn-amber mt-2" onclick="createManualPromo()">Terbitkan Promo Manual</button>
  </div>

  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Riwayat Siklus Belanja Modal</h3>
    <div style="overflow-x:auto;">
      <table>
        <thead><tr><th>Tanggal</th><th>Rincian</th><th>Total Belanja</th></tr></thead>
        <tbody id="master-expense-tbody"></tbody>
      </table>
    </div>
  </div>
</div>
"""


def reports_view() -> str:
    today = datetime.now().date().isoformat()
    start_30 = (datetime.now().date() - timedelta(days=30)).isoformat()
    return f"""
<div class="flex-between mb-2" style="flex-wrap:wrap;">
  <div>
    <h1 style="margin:0;font-size:1.35rem;color:#1e3a5f;">Laporan Keuangan, HPP & Ekspor Dataset</h1>
    <span class="text-muted">Ringkasan omzet kotor, akumulasi modal HPP, laba bersih, dan siklus belanja bahan baku</span>
  </div>
  <div style="display:flex;gap:0.5rem;flex-wrap:wrap;align-items:end;">
    <div><label>Dari</label><input id="rep-start" type="date" class="input" value="{start_30}" /></div>
    <div><label>Sampai</label><input id="rep-end" type="date" class="input" value="{today}" /></div>
    <button class="btn btn-primary" onclick="loadReport()">Tampilkan</button>
    <button class="btn btn-emerald" onclick="downloadCsv()">Unduh CSV</button>
  </div>
</div>

<div id="rep-kpis" class="grid grid-4 mb-2"></div>

<div class="grid grid-2">
  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Rekap Penjualan Harian</h3>
    <div style="overflow-x:auto;max-height:360px;">
      <table>
        <thead><tr><th>Tanggal</th><th>Transaksi</th><th>Omzet</th><th>HPP</th><th>Laba Kotor</th></tr></thead>
        <tbody id="rep-daily-tbody"></tbody>
      </table>
    </div>
  </div>
  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Proporsi Saluran Order (Channel)</h3>
    <div id="rep-channels"></div>
  </div>
</div>
"""


def analytics_view() -> str:
    today = datetime.now().date().isoformat()
    start_30 = (datetime.now().date() - timedelta(days=30)).isoformat()
    return f"""
<div class="flex-between mb-2" style="flex-wrap:wrap;">
  <div>
    <h1 style="margin:0;font-size:1.35rem;color:#1e3a5f;">Dasbor Analitik K-Means & Validasi Ilmiah</h1>
    <span class="text-muted">Segmentasi performa menu (Penjualan, Frekuensi Struk, Margin HPP) + Smart Bundling Lintas Klaster</span>
  </div>
</div>

<div class="card mb-2">
  <div class="grid grid-4" style="align-items:end;">
    <div>
      <label for="an-start">Tanggal Mulai (Disarankan Min. 30 Hari)</label>
      <input id="an-start" type="date" class="input" value="{start_30}" />
    </div>
    <div>
      <label for="an-end">Tanggal Akhir</label>
      <input id="an-end" type="date" class="input" value="{today}" />
    </div>
    <div>
      <label for="an-gran">Granularitas Analisis</label>
      <select id="an-gran">
        <option value="menu">Per Menu Inti (7+ Item)</option>
        <option value="variant">Per Varian Rasa / Level Pedas</option>
      </select>
    </div>
    <div>
      <button class="btn btn-primary" style="width:100%;" onclick="runKMeansAnalysis()">Jalankan Analisis Klaster (k=3)</button>
    </div>
  </div>
</div>

<div id="an-status-banner" class="card mb-2" style="display:none;background:#fef3c7;border-color:#f59e0b;"></div>

<div id="an-kpis" class="grid grid-4 mb-2"></div>

<div class="grid grid-2 mb-2">
  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Grafik Elbow Method (WCSS / Inertia)</h3>
    <canvas id="elbow-canvas" width="520" height="250" style="width:100%;height:auto;"></canvas>
    <p class="text-muted" style="margin:0.4rem 0 0;">Membuktikan pemilihan optimal k = 3 berdasarkan penurunan SSE.</p>
  </div>
  <div class="card">
    <h3 style="margin-top:0;color:#1e3a5f;">Peta Klaster: Total Terjual vs Margin HPP (%)</h3>
    <canvas id="scatter-canvas" width="520" height="250" style="width:100%;height:auto;"></canvas>
    <p class="text-muted" style="margin:0.4rem 0 0;">Hijau: Best Seller • Biru: Pendamping Stabil • Merah: Slow-Moving</p>
  </div>
</div>

<div class="card mb-2">
  <h3 style="margin-top:0;color:#1e3a5f;">Rekomendasi Smart Bundling Lintas Klaster (Best Seller × Slow-Moving)</h3>
  <div id="bundling-cards" class="grid grid-2"></div>
</div>

<div class="card mb-2">
  <h3 style="margin-top:0;color:#1e3a5f;">Tabel Pemetaan Klaster Menu</h3>
  <div style="overflow-x:auto;">
    <table>
      <thead>
        <tr>
          <th>Menu / Item</th><th>Qty Terjual (X₁)</th><th>Frekuensi Struk (X₂)</th><th>Margin HPP (X₃)</th><th>Klaster</th><th>Rekomendasi Aksi</th>
        </tr>
      </thead>
      <tbody id="an-cluster-tbody"></tbody>
    </table>
  </div>
</div>

<div class="card">
  <h3 style="margin-top:0;color:#1e3a5f;">Log Pergeseran Centroid Tiap Iterasi (Normalisasi Min-Max)</h3>
  <div id="centroids-log" style="max-height:220px;overflow-y:auto;font-family:Consolas,monospace;font-size:0.82rem;"></div>
</div>
"""
