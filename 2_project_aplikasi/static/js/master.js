let masterState = { categories: [], menus: [], promos: [], expenses: [] };

async function loadMasterOverview() {
  const res = await fetch("/api/master/overview");
  if (!res.ok) return;
  masterState = await res.json();

  // Populate category & promo dropdowns
  document.getElementById("new-menu-cat").innerHTML = masterState.categories
    .filter((c) => c.slug !== "paket-hemat")
    .map((c) => `<option value="${c.id}">${c.name}</option>`)
    .join("");

  const menuOpts = masterState.menus
    .map((m) => `<option value="${m.id}">${m.name} (${formatRp(m.selling_price)} / HPP ${formatRp(m.hpp_cost)})</option>`)
    .join("");
  document.getElementById("p-m1").innerHTML = menuOpts;
  document.getElementById("p-m2").innerHTML = menuOpts;

  // Render menu table
  document.getElementById("master-menu-tbody").innerHTML = masterState.menus
    .map(
      (m) => `
      <tr>
        <td><code>${m.sku_code}</code></td>
        <td><strong>${m.name}</strong></td>
        <td>${m.category_name}</td>
        <td>${formatRp(m.selling_price)}</td>
        <td>${formatRp(m.hpp_cost)}</td>
        <td>${m.margin_ratio}%</td>
        <td>${m.current_cluster || "-"}</td>
        <td><input id="stk-${m.id}" type="number" class="input" style="width:78px;padding:0.25rem 0.4rem;" value="${m.daily_stock}" /></td>
        <td><button class="btn btn-primary btn-sm" onclick="saveMenuStock(${m.id})">Simpan Stok</button></td>
      </tr>`
    )
    .join("");

  // Render promos
  document.getElementById("master-promo-list").innerHTML = masterState.promos
    .map(
      (p) => `
      <div class="flex-between" style="padding:0.45rem 0;border-bottom:1px solid #f1f5f9;">
        <div>
          <strong>${p.title}</strong> (${formatRp(p.bundle_price)})
          <div class="text-muted">${p.start_date} s/d ${p.end_date}</div>
        </div>
        <button class="btn btn-sm ${p.is_active ? "btn-emerald" : "btn-outline"}" onclick="togglePromo(${p.id})">
          ${p.is_active ? "Aktif" : "Nonaktif"}
        </button>
      </div>`
    )
    .join("");

  // Render expenses
  document.getElementById("master-expense-tbody").innerHTML = masterState.expenses
    .map(
      (e) => `
      <tr>
        <td>${e.purchase_date}</td>
        <td>${e.description}</td>
        <td><strong>${formatRp(e.total_spend)}</strong></td>
      </tr>`
    )
    .join("");
}

async function saveMenuStock(menuId) {
  const val = Number(document.getElementById(`stk-${menuId}`).value);
  const res = await fetch(`/api/master/menus/${menuId}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ daily_stock: val }),
  });
  if (!res.ok) {
    showToast("Gagal memperbarui stok", true);
    return;
  }
  showToast("Stok menu diperbarui.");
  loadMasterOverview();
}

async function resetDailyStock() {
  const res = await fetch("/api/master/menus/reset-stock", { method: "POST" });
  const data = await res.json();
  showToast(data.message || "Stok direset");
  loadMasterOverview();
}

async function createMenu() {
  const varsRaw = document.getElementById("new-menu-vars").value;
  const variants = varsRaw ? varsRaw.split(",").map((s) => s.trim()).filter(Boolean) : [];
  const res = await fetch("/api/master/menus", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      category_id: Number(document.getElementById("new-menu-cat").value),
      sku_code: document.getElementById("new-menu-sku").value,
      name: document.getElementById("new-menu-name").value,
      selling_price: Number(document.getElementById("new-menu-sell").value),
      hpp_cost: Number(document.getElementById("new-menu-hpp").value),
      daily_stock: Number(document.getElementById("new-menu-stock").value),
      variants,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal menambah menu", true);
    return;
  }
  showToast(`Menu ${data.name} ditambahkan!`);
  loadMasterOverview();
}

async function createExpense() {
  const res = await fetch("/api/master/expenses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      purchase_date: document.getElementById("exp-date").value,
      total_spend: Number(document.getElementById("exp-spend").value),
      description: document.getElementById("exp-desc").value,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal menyimpan belanja modal", true);
    return;
  }
  showToast("Catatan belanja modal disimpan.");
  loadMasterOverview();
}

async function createManualPromo() {
  const m1 = Number(document.getElementById("p-m1").value);
  const m2 = Number(document.getElementById("p-m2").value);
  const items = m1 === m2 ? [{ menu_id: m1, qty: 2 }] : [{ menu_id: m1, qty: 1 }, { menu_id: m2, qty: 1 }];
  const res = await fetch("/api/master/promos", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: document.getElementById("p-title").value,
      promo_type: "bundling",
      bundle_price: Number(document.getElementById("p-price").value),
      start_date: document.getElementById("p-start").value,
      end_date: document.getElementById("p-end").value,
      is_kmeans_suggested: false,
      items,
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal menerbitkan promo", true);
    return;
  }
  showToast("Promo baru diterbitkan!");
  loadMasterOverview();
}

async function togglePromo(promoId) {
  await fetch(`/api/master/promos/${promoId}/toggle`, { method: "PATCH" });
  loadMasterOverview();
}

loadMasterOverview();
