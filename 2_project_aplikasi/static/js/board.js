async function loadBoardOrders() {
  const res = await fetch("/api/pos/orders");
  if (!res.ok) return;
  const data = await res.json();
  const orders = data.orders || [];

  const cols = {
    pending: document.getElementById("col-pending"),
    processing: document.getElementById("col-processing"),
    completed: document.getElementById("col-completed"),
  };
  Object.values(cols).forEach((el) => (el.innerHTML = ""));

  for (const o of orders) {
    if (!cols[o.status]) continue;
    const itemsHtml = o.items
      .map((i) => `<div>• ${i.item_name} × <strong>${i.qty}</strong></div>`)
      .join("");
    let actions = "";
    if (o.status === "pending") {
      actions = `
        <button class="btn btn-primary btn-sm" onclick="changeOrderStatus(${o.id}, 'processing')">Proses</button>
        <button class="btn btn-emerald btn-sm" onclick="changeOrderStatus(${o.id}, 'completed')">Selesaikan</button>
        <button class="btn btn-rose btn-sm" onclick="changeOrderStatus(${o.id}, 'cancelled')">Batal</button>
      `;
    } else if (o.status === "processing") {
      actions = `
        <button class="btn btn-emerald btn-sm" onclick="changeOrderStatus(${o.id}, 'completed')">Selesai & Bayar</button>
        <button class="btn btn-rose btn-sm" onclick="changeOrderStatus(${o.id}, 'cancelled')">Batal</button>
      `;
    }
    cols[o.status].innerHTML += `
      <div class="card" style="padding:0.8rem;border-left:4px solid ${o.order_channel === "web_qr" ? "#0f766e" : "#1e3a5f"};">
        <div class="flex-between">
          <strong style="font-size:1.1rem;color:#1e3a5f;">${o.queue_number}</strong>
          <span class="badge badge-steady">${o.order_channel.toUpperCase()}</span>
        </div>
        <div style="font-weight:700;margin-top:0.2rem;">${o.customer_name} <span class="text-muted">(${o.table_label || "-"})</span></div>
        <div class="text-muted" style="font-size:0.75rem;margin-bottom:0.4rem;">${o.invoice_code} • ${o.payment_method.toUpperCase()} • ${formatRp(o.total_revenue)}</div>
        <div style="font-size:0.84rem;margin-bottom:0.55rem;">${itemsHtml}</div>
        <div style="display:flex;gap:0.35rem;flex-wrap:wrap;">${actions}</div>
      </div>`;
  }
}

async function changeOrderStatus(orderId, newStatus) {
  const res = await fetch(`/api/pos/orders/${orderId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status: newStatus }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal mengubah status", true);
    return;
  }
  showToast(`Antrean ${data.queue_number} → ${newStatus.toUpperCase()}`);
  loadBoardOrders();
}

loadBoardOrders();
setInterval(loadBoardOrders, 5000);
