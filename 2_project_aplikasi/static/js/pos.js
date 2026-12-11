let posCatalog = { categories: [], menus: [], promos: [] };
let posCat = "all";
let posCart = [];

async function loadPosCatalog() {
  const res = await fetch("/api/public/catalog");
  posCatalog = await res.json();
  renderPosCats();
  renderPosCatalog();
}

function renderPosCats() {
  const pills = [{ slug: "all", name: "Semua" }].concat(
    posCatalog.categories.filter((c) => c.slug !== "paket-hemat")
  );
  document.getElementById("pos-cats").innerHTML = pills
    .map(
      (c) =>
        `<button class="pill-tab ${posCat === c.slug ? "active" : ""}" onclick="setPosCat('${c.slug}')">${c.name}</button>`
    )
    .join("");
}

function setPosCat(slug) {
  posCat = slug;
  renderPosCats();
  renderPosCatalog();
}

function renderPosCatalog() {
  const q = (document.getElementById("pos-search").value || "").toLowerCase();
  const filtered = posCatalog.menus.filter(
    (m) =>
      (posCat === "all" || m.category_slug === posCat) &&
      (m.name.toLowerCase().includes(q) || m.sku_code.toLowerCase().includes(q))
  );

  document.getElementById("pos-menu-grid").innerHTML = filtered
    .map((m) => {
      const out = m.daily_stock <= 0;
      return `
      <div class="card" style="cursor:${out ? "not-allowed" : "pointer"};opacity:${out ? 0.6 : 1};" onclick="${out ? "" : `posPickMenu(${m.id})`}">
        <div class="flex-between">
          <span class="text-muted" style="font-size:0.75rem;">${m.sku_code}</span>
          <span class="badge ${out ? "badge-slow" : "badge-best"}">Stok: ${m.daily_stock}</span>
        </div>
        <div style="font-weight:700;color:#1e3a5f;margin:0.25rem 0;">${m.name}</div>
        <div style="font-weight:800;color:#0f766e;">${formatRp(m.selling_price)}</div>
      </div>`;
    })
    .join("");

  document.getElementById("pos-promo-grid").innerHTML = posCatalog.promos
    .map((p) => {
      const dis = !p.is_stock_available;
      return `
      <div class="card card-promo">
        <div class="flex-between">
          <strong style="color:#1e3a5f;">${p.title}</strong>
          <button class="btn btn-primary btn-sm" ${dis ? "disabled" : ""} onclick="posAddPromo(${p.id})">+ Tap</button>
        </div>
        <div class="text-muted">${formatRp(p.bundle_price)} (Normal ${formatRp(p.normal_total)})</div>
      </div>`;
    })
    .join("");
}

function posPickMenu(menuId) {
  const m = posCatalog.menus.find((x) => x.id === menuId);
  if (!m) return;
  if (!m.variants || m.variants.length === 0) {
    posAddMenu(m, null);
    return;
  }
  document.getElementById("pos-var-title").textContent = `Varian: ${m.name}`;
  document.getElementById("pos-var-options").innerHTML = m.variants
    .map(
      (v) => `
      <button class="btn btn-outline" style="justify-content:space-between;" onclick="posSelectVariant(${m.id}, ${v.id})">
        <span>${v.variant_name}</span>
        <strong>${v.extra_price > 0 ? "+" + formatRp(v.extra_price) : "Standar"}</strong>
      </button>`
    )
    .join("");
  document.getElementById("pos-var-modal").classList.add("open");
}

function posSelectVariant(menuId, variantId) {
  const m = posCatalog.menus.find((x) => x.id === menuId);
  const v = m.variants.find((x) => x.id === variantId);
  document.getElementById("pos-var-modal").classList.remove("open");
  posAddMenu(m, v);
}

function posAddMenu(m, v) {
  const key = `m-${m.id}-${v ? v.id : 0}`;
  const price = Number(m.selling_price) + (v ? Number(v.extra_price) : 0);
  const name = v ? `${m.name} (${v.variant_name})` : m.name;
  const found = posCart.find((c) => c.key === key);
  if (found) found.qty += 1;
  else posCart.push({ key, menu_id: m.id, variant_id: v ? v.id : null, promo_id: null, name, price, qty: 1 });
  renderPosCart();
}

function posAddPromo(promoId) {
  const p = posCatalog.promos.find((x) => x.id === promoId);
  if (!p) return;
  const key = `p-${p.id}`;
  const found = posCart.find((c) => c.key === key);
  if (found) found.qty += 1;
  else posCart.push({ key, menu_id: null, variant_id: null, promo_id: p.id, name: p.title, price: Number(p.bundle_price), qty: 1 });
  renderPosCart();
}

function posUpdateQty(key, delta) {
  const idx = posCart.findIndex((c) => c.key === key);
  if (idx === -1) return;
  posCart[idx].qty += delta;
  if (posCart[idx].qty <= 0) posCart.splice(idx, 1);
  renderPosCart();
}

function posCartTotal() {
  return posCart.reduce((acc, c) => acc + c.price * c.qty, 0);
}

function renderPosCart() {
  const list = document.getElementById("pos-cart-list");
  if (!posCart.length) {
    list.innerHTML = `<p class="text-muted">Tap menu di sebelah kiri untuk menambahkan ke struk.</p>`;
  } else {
    list.innerHTML = posCart
      .map(
        (c) => `
        <div class="flex-between" style="padding:0.35rem 0;border-bottom:1px solid #f1f5f9;">
          <div style="font-size:0.85rem;">
            <strong>${c.name}</strong>
            <div class="text-muted">${formatRp(c.price)} × ${c.qty}</div>
          </div>
          <div style="display:flex;gap:0.3rem;align-items:center;">
            <button class="btn btn-outline btn-sm" onclick="posUpdateQty('${c.key}', -1)">-</button>
            <strong>${c.qty}</strong>
            <button class="btn btn-outline btn-sm" onclick="posUpdateQty('${c.key}', 1)">+</button>
          </div>
        </div>`
      )
      .join("");
  }
  document.getElementById("pos-total").textContent = formatRp(posCartTotal());
  updateChangeDisplay();
}

function toggleCashInput() {
  const pm = document.getElementById("pos-payment").value;
  document.getElementById("cash-box").style.display = pm === "cash" ? "block" : "none";
}

function setExactCash() {
  document.getElementById("pos-cash-received").value = posCartTotal();
  updateChangeDisplay();
}

function setCashNominal(amount) {
  document.getElementById("pos-cash-received").value = amount;
  updateChangeDisplay();
}

function updateChangeDisplay() {
  const total = posCartTotal();
  const given = Number(document.getElementById("pos-cash-received").value || 0);
  const change = given === 0 ? 0 : Math.max(0, given - total);
  document.getElementById("pos-change").textContent = formatRp(change);
}

async function submitPosOrder(autoComplete) {
  if (!posCart.length) {
    showToast("Keranjang kasir masih kosong.", true);
    return;
  }
  const pm = document.getElementById("pos-payment").value;
  const cashRec = Number(document.getElementById("pos-cash-received").value || 0);
  const cust = document.getElementById("pos-cust").value.trim() || "Pelanggan Walk-In";

  const res = await fetch("/api/pos/orders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      customer_name: cust,
      order_channel: "pos_kasir",
      payment_method: pm,
      cash_received: cashRec,
      auto_complete: autoComplete,
      items: posCart.map((c) => ({
        menu_id: c.menu_id,
        variant_id: c.variant_id,
        promo_id: c.promo_id,
        qty: c.qty,
      })),
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal mencatat transaksi", true);
    return;
  }

  posCart = [];
  document.getElementById("pos-cash-received").value = 0;
  renderPosCart();
  await loadPosCatalog();

  const lines = data.items
    .map((it) => `${it.item_name} x${it.qty}  ${formatRp(it.unit_price * it.qty)}`)
    .join("\n");
  document.getElementById("receipt-content").textContent =
    `KEDAI GEN Z\n` +
    `Struk: ${data.invoice_code}\n` +
    `Antrean: ${data.queue_number} | ${data.customer_name}\n` +
    `Waktu: ${data.created_at}\n` +
    `------------------------------------\n` +
    `${lines}\n` +
    `------------------------------------\n` +
    `Total      : ${formatRp(data.total_revenue)}\n` +
    `Bayar (${data.payment_method.toUpperCase()}): ${formatRp(data.cash_received)}\n` +
    `Kembalian  : ${formatRp(data.change_amount)}\n` +
    `Status     : ${data.status.toUpperCase()}`;
  document.getElementById("receipt-modal").classList.add("open");
  showToast(`Transaksi ${data.invoice_code} berhasil!`);
}

loadPosCatalog();
