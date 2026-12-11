let catalogData = { categories: [], menus: [], promos: [] };
let activeCategory = "all";
let cart = [];

async function loadCatalog() {
  const res = await fetch("/api/public/catalog");
  catalogData = await res.json();
  renderCategories();
  renderPromos();
  renderMenus();
  renderCart();
}

function renderCategories() {
  const el = document.getElementById("category-pills");
  const pills = [{ slug: "all", name: "Semua" }].concat(
    catalogData.categories.filter((c) => c.slug !== "paket-hemat")
  );
  el.innerHTML = pills
    .map(
      (c) =>
        `<button class="pill-tab ${activeCategory === c.slug ? "active" : ""}" onclick="setCat('${c.slug}')">${c.name}</button>`
    )
    .join("");
}

function setCat(slug) {
  activeCategory = slug;
  renderCategories();
  renderMenus();
}

function renderPromos() {
  const grid = document.getElementById("promo-grid");
  if (!catalogData.promos.length) {
    grid.innerHTML = `<div class="card text-muted">Belum ada promo bundling aktif saat ini.</div>`;
    return;
  }
  grid.innerHTML = catalogData.promos
    .map((p) => {
      const comps = p.items.map((i) => `${i.menu_name} (${i.qty}x)`).join(" + ");
      const saving = Math.max(0, p.normal_total - p.bundle_price);
      const disabled = !p.is_stock_available;
      return `
      <div class="card card-promo">
        <div class="flex-between">
          <span class="badge" style="background:#f59e0b;color:#111827;">${p.is_kmeans_suggested ? "SMART BUNDLING K-MEANS" : "PAKET HEMAT"}</span>
          <span class="badge ${disabled ? "badge-slow" : "badge-best"}">${disabled ? "Stok Komponen Habis" : `Hemat ${formatRp(saving)}`}</span>
        </div>
        <h3 style="margin:0.5rem 0 0.25rem;color:#1e3a5f;">${p.title}</h3>
        <div class="text-muted" style="color:#78350f;">Isi: ${comps}</div>
        <div class="flex-between mt-2">
          <div>
            <span style="text-decoration:line-through;color:#94a3b8;font-size:0.85rem;">${formatRp(p.normal_total)}</span>
            <strong style="font-size:1.15rem;color:#b45309;margin-left:0.35rem;">${formatRp(p.bundle_price)}</strong>
          </div>
          <button class="btn btn-primary btn-sm" ${disabled ? "disabled" : ""} onclick="addPromoToCart(${p.id})">
            + Tambah Paket
          </button>
        </div>
      </div>`;
    })
    .join("");
}

function clusterBadge(lbl) {
  if (lbl === "Best Seller") return `<span class="badge badge-best">Favorit Gen Z</span>`;
  if (lbl === "Pendamping Stabil") return `<span class="badge badge-steady">Pelengkap</span>`;
  return "";
}

function renderMenus() {
  const grid = document.getElementById("menu-grid");
  const filtered = catalogData.menus.filter(
    (m) => activeCategory === "all" || m.category_slug === activeCategory
  );
  grid.innerHTML = filtered
    .map((m) => {
      const out = m.daily_stock <= 0;
      return `
      <div class="card">
        <div class="flex-between">
          <span class="text-muted" style="font-size:0.76rem;font-weight:700;">${m.sku_code} • ${m.category_name}</span>
          ${clusterBadge(m.current_cluster)}
        </div>
        <h3 style="margin:0.4rem 0 0.2rem;color:#1e3a5f;">${m.name}</h3>
        <p class="text-muted" style="margin:0 0 0.6rem;min-height:2.2rem;">${m.description || ""}</p>
        <div class="flex-between">
          <div>
            <strong style="font-size:1.05rem;color:#0f766e;">${formatRp(m.selling_price)}</strong>
            <div class="text-muted" style="font-size:0.78rem;">Stok hari ini: <strong>${m.daily_stock}</strong></div>
          </div>
          <button class="btn ${out ? "btn-outline" : "btn-teal"} btn-sm" ${out ? "disabled" : ""} onclick="pickMenu(${m.id})">
            ${out ? "Habis" : "+ Pesan"}
          </button>
        </div>
      </div>`;
    })
    .join("");
}

function pickMenu(menuId) {
  const m = catalogData.menus.find((x) => x.id === menuId);
  if (!m) return;
  if (!m.variants || m.variants.length === 0) {
    addMenuToCart(m, null);
    return;
  }
  document.getElementById("var-modal-title").textContent = `Pilih Varian: ${m.name}`;
  document.getElementById("var-modal-options").innerHTML = m.variants
    .map(
      (v) => `
      <button class="btn btn-outline" style="justify-content:space-between;" onclick="selectVariant(${m.id}, ${v.id})">
        <span>${v.variant_name}</span>
        <strong>${v.extra_price > 0 ? "+" + formatRp(v.extra_price) : "Gratis"}</strong>
      </button>`
    )
    .join("");
  document.getElementById("variant-modal").classList.add("open");
}

function closeVariantModal() {
  document.getElementById("variant-modal").classList.remove("open");
}

function selectVariant(menuId, variantId) {
  const m = catalogData.menus.find((x) => x.id === menuId);
  const v = m.variants.find((x) => x.id === variantId);
  closeVariantModal();
  addMenuToCart(m, v);
}

function addMenuToCart(menu, variant) {
  const key = `m-${menu.id}-${variant ? variant.id : 0}`;
  const price = Number(menu.selling_price) + (variant ? Number(variant.extra_price) : 0);
  const label = variant ? `${menu.name} (${variant.variant_name})` : menu.name;
  const existing = cart.find((c) => c.key === key);
  if (existing) {
    existing.qty += 1;
  } else {
    cart.push({
      key,
      type: "menu",
      menu_id: menu.id,
      variant_id: variant ? variant.id : null,
      promo_id: null,
      category_slug: menu.category_slug,
      name: label,
      price,
      qty: 1,
    });
  }
  renderCart();
}

function addPromoToCart(promoId) {
  const p = catalogData.promos.find((x) => x.id === promoId);
  if (!p) return;
  const key = `p-${p.id}`;
  const existing = cart.find((c) => c.key === key);
  if (existing) {
    existing.qty += 1;
  } else {
    cart.push({
      key,
      type: "promo",
      menu_id: null,
      variant_id: null,
      promo_id: p.id,
      category_slug: "paket-hemat",
      name: p.title,
      price: Number(p.bundle_price),
      qty: 1,
    });
  }
  renderCart();
}

function updateQty(key, delta) {
  const idx = cart.findIndex((c) => c.key === key);
  if (idx === -1) return;
  cart[idx].qty += delta;
  if (cart[idx].qty <= 0) cart.splice(idx, 1);
  renderCart();
}

function renderCart() {
  const box = document.getElementById("cart-items");
  const totalEl = document.getElementById("cart-total");
  const crossBox = document.getElementById("cross-sell-box");
  const crossList = document.getElementById("cross-sell-list");

  if (!cart.length) {
    box.innerHTML = `<p class="text-muted">Keranjang masih kosong. Pilih menu di sebelah kiri.</p>`;
    totalEl.textContent = "Rp0";
    crossBox.style.display = "none";
    return;
  }

  let total = 0;
  box.innerHTML = cart
    .map((item) => {
      total += item.price * item.qty;
      return `
      <div class="flex-between" style="padding:0.4rem 0;border-bottom:1px solid #f1f5f9;">
        <div style="font-size:0.86rem;">
          <strong>${item.name}</strong>
          <div class="text-muted" style="font-size:0.78rem;">${formatRp(item.price)} × ${item.qty}</div>
        </div>
        <div style="display:flex;align-items:center;gap:0.35rem;">
          <button class="btn btn-outline btn-sm" onclick="updateQty('${item.key}', -1)">-</button>
          <span style="font-weight:700;min-width:1.2rem;text-align:center;">${item.qty}</span>
          <button class="btn btn-outline btn-sm" onclick="updateQty('${item.key}', 1)">+</button>
        </div>
      </div>`;
    })
    .join("");
  totalEl.textContent = formatRp(total);

  // Cross-Selling Prompt: Only Jajanan selected and no Minuman yet
  const hasJajanan = cart.some((c) => c.category_slug === "jajanan");
  const hasMinuman = cart.some((c) => c.category_slug === "minuman");
  const drinks = catalogData.menus.filter((m) => m.category_slug === "minuman" && m.daily_stock > 0);
  if (hasJajanan && !hasMinuman && drinks.length > 0) {
    crossBox.style.display = "block";
    crossList.innerHTML = drinks
      .map(
        (d) =>
          `<button class="btn btn-outline btn-sm" onclick="pickMenu(${d.id})">+ ${d.name} (${formatRp(d.selling_price)})</button>`
      )
      .join("");
  } else {
    crossBox.style.display = "none";
  }
}

async function submitPublicOrder(channel) {
  const name = document.getElementById("cust-name").value.trim();
  const table = document.getElementById("table-input").value.trim() || "Meja-1";
  const payment = document.getElementById("pay-method").value;

  if (!name) {
    showToast("Mohon isi nama pemanggil terlebih dahulu.", true);
    return;
  }
  if (!cart.length) {
    showToast("Keranjang masih kosong.", true);
    return;
  }

  const payload = {
    customer_name: name,
    table_label: table,
    order_channel: channel,
    payment_method: payment,
    items: cart.map((c) => ({
      menu_id: c.menu_id,
      variant_id: c.variant_id,
      promo_id: c.promo_id,
      qty: c.qty,
    })),
  };

  const res = await fetch("/api/public/orders", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal mengirim pesanan", true);
    return;
  }

  cart = [];
  renderCart();
  await loadCatalog();
  await loadPublicQueue();

  document.getElementById("order-ticket-box").style.display = "block";
  document.getElementById("ticket-queue").textContent = `Antrean ${data.queue_number}`;
  document.getElementById("ticket-info").textContent = `Struk ${data.invoice_code} • Total ${formatRp(data.total_revenue)} (${data.payment_method.toUpperCase()})`;
  const waBtn = document.getElementById("ticket-wa-link");
  if (channel === "whatsapp" && data.whatsapp_url) {
    waBtn.href = data.whatsapp_url;
    waBtn.style.display = "inline-flex";
  } else {
    waBtn.style.display = "none";
  }
  showToast(`Pesanan masuk antrean ${data.queue_number}!`);
}

async function loadPublicQueue() {
  const res = await fetch("/api/public/queue");
  const data = await res.json();
  const el = document.getElementById("public-queue-list");
  if (!data.queue.length) {
    el.innerHTML = `<p class="text-muted">Belum ada antrean aktif hari ini.</p>`;
    return;
  }
  el.innerHTML = data.queue
    .map((q) => {
      const badgeCls =
        q.status === "pending" ? "badge-pending" : q.status === "processing" ? "badge-processing" : "badge-completed";
      const label =
        q.status === "pending" ? "Menunggu" : q.status === "processing" ? "Diproses" : "Siap / Selesai";
      return `
      <div class="card" style="padding:0.75rem;">
        <div class="flex-between">
          <strong style="font-size:1.1rem;color:#1e3a5f;">${q.queue_number}</strong>
          <span class="badge ${badgeCls}">${label}</span>
        </div>
        <div style="font-weight:600;margin-top:0.2rem;">${q.customer_name}</div>
        <div class="text-muted" style="font-size:0.75rem;">${q.invoice_code}</div>
      </div>`;
    })
    .join("");
}

function openQrModal() {
  document.getElementById("qr-modal").classList.add("open");
  renderQrPoster();
}

function renderQrPoster() {
  const tableVal = document.getElementById("qr-table-name").value.trim() || "Meja-1";
  const url = `${window.location.origin}/order?table=${encodeURIComponent(tableVal)}`;
  document.getElementById("qr-url-preview").textContent = url;
  document.getElementById("qr-svg-container").innerHTML = window.KedaiQR.renderQRSvg(url, 210);
}

loadCatalog();
loadPublicQueue();
setInterval(loadPublicQueue, 6000);
