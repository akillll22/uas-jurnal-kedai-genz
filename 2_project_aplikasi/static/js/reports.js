async function loadReport() {
  const s = document.getElementById("rep-start").value;
  const e = document.getElementById("rep-end").value;
  const res = await fetch(`/api/reports/summary?start_date=${s}&end_date=${e}`);
  if (!res.ok) return;
  const data = await res.json();
  const sum = data.summary;

  document.getElementById("rep-kpis").innerHTML = `
    <div class="card"><div class="kpi-label">Total Transaksi Selesai</div><div class="kpi-val">${sum.total_orders}</div></div>
    <div class="card"><div class="kpi-label">Omzet Kotor</div><div class="kpi-val">${formatRp(sum.gross_revenue)}</div></div>
    <div class="card"><div class="kpi-label">Total Modal HPP Terpakai</div><div class="kpi-val">${formatRp(sum.total_hpp)}</div></div>
    <div class="card"><div class="kpi-label">Laba Kotor (Omzet - HPP)</div><div class="kpi-val" style="color:#059669;">${formatRp(sum.gross_profit)}</div></div>
  `;

  document.getElementById("rep-daily-tbody").innerHTML = data.daily_rows
    .map(
      (r) => `
      <tr>
        <td>${r.trx_date}</td>
        <td>${r.trx_count}</td>
        <td>${formatRp(r.revenue)}</td>
        <td>${formatRp(r.hpp)}</td>
        <td><strong>${formatRp(r.profit)}</strong></td>
      </tr>`
    )
    .join("");

  document.getElementById("rep-channels").innerHTML =
    data.channel_breakdown
      .map(
        (c) => `
        <div class="flex-between" style="padding:0.55rem 0;border-bottom:1px solid #f1f5f9;">
          <strong>${c.order_channel.toUpperCase()}</strong>
          <span>${c.trx_count} struk • <strong>${formatRp(c.revenue)}</strong></span>
        </div>`
      )
      .join("") +
    `<div class="mt-2 card" style="background:#f8fafc;">
      <div class="text-muted">Total Belanja Siklus Bahan Baku (Periode Ini)</div>
      <strong style="font-size:1.1rem;color:#be123c;">${formatRp(sum.total_expense_cycles)}</strong>
      <div class="text-muted mt-1">Arus Kas Bersih (Omzet − Belanja Bahan): <strong>${formatRp(sum.cashflow_net)}</strong></div>
    </div>`;
}

function downloadCsv() {
  const s = document.getElementById("rep-start").value;
  const e = document.getElementById("rep-end").value;
  window.location.href = `/api/reports/export.csv?start_date=${s}&end_date=${e}`;
}

loadReport();
