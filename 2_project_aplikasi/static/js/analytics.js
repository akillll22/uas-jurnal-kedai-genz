let lastPeriodStart = "";
let lastPeriodEnd = "";

async function runKMeansAnalysis() {
  const period_start = document.getElementById("an-start").value;
  const period_end = document.getElementById("an-end").value;
  const granularity = document.getElementById("an-gran").value;
  lastPeriodStart = period_start;
  lastPeriodEnd = period_end;

  const res = await fetch("/api/analytics/run", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ period_start, period_end, k_value: 3, granularity }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal menjalankan analisis", true);
    return;
  }

  const banner = document.getElementById("an-status-banner");
  if (data.status !== "success") {
    banner.style.display = "block";
    banner.textContent = data.message;
    document.getElementById("an-kpis").innerHTML = "";
    document.getElementById("an-cluster-tbody").innerHTML = "";
    document.getElementById("bundling-cards").innerHTML = "";
    return;
  }

  banner.style.display = "none";
  renderAnalyticsView(data);
  showToast("Analisis K-Means & Validasi Ilmiah selesai!");
}

async function loadLatestAnalytics() {
  const res = await fetch("/api/analytics/latest");
  if (!res.ok) return;
  const data = await res.json();
  if (data.latest_run) {
    const lr = data.latest_run;
    renderAnalyticsView({
      metrics: {
        k_value: lr.k_value,
        silhouette_score: lr.silhouette_score,
        davies_bouldin_index: lr.davies_bouldin_index,
        inertia_sse: lr.inertia_sse,
        elbow_curve: lr.elbow_curve,
        centroids_history: lr.centroids_history,
      },
      clusters: lr.clusters.map((c) => ({
        name: c.item_label,
        total_qty_sold: c.total_qty_sold,
        trx_frequency: c.trx_frequency,
        margin_ratio: c.margin_ratio,
        cluster_index: c.cluster_index,
        cluster_label: c.cluster_label,
        promo_recommendation: c.promo_recommendation,
      })),
      bundling_recommendations: [],
    });
  } else {
    runKMeansAnalysis();
  }
}

function renderAnalyticsView(data) {
  const m = data.metrics;
  document.getElementById("an-kpis").innerHTML = `
    <div class="card"><div class="kpi-label">Nilai k Klaster</div><div class="kpi-val">${m.k_value}</div></div>
    <div class="card"><div class="kpi-label">Silhouette Score (−1 s/d +1)</div><div class="kpi-val" style="color:#059669;">${m.silhouette_score}</div></div>
    <div class="card"><div class="kpi-label">Davies-Bouldin Index (DBI)</div><div class="kpi-val" style="color:#1e3a5f;">${m.davies_bouldin_index}</div></div>
    <div class="card"><div class="kpi-label">Inertia / WCSS</div><div class="kpi-val">${m.inertia_sse}</div></div>
  `;

  drawElbowChart(m.elbow_curve || []);
  drawScatterChart(data.clusters || []);

  document.getElementById("an-cluster-tbody").innerHTML = (data.clusters || [])
    .map((c) => {
      const badge =
        c.cluster_label === "Best Seller"
          ? "badge-best"
          : c.cluster_label === "Pendamping Stabil"
          ? "badge-steady"
          : "badge-slow";
      return `
      <tr>
        <td><strong>${c.name}</strong></td>
        <td>${c.total_qty_sold}</td>
        <td>${c.trx_frequency}</td>
        <td>${c.margin_ratio}%</td>
        <td><span class="badge ${badge}">Klaster ${c.cluster_index}: ${c.cluster_label}</span></td>
        <td style="font-size:0.82rem;">${c.promo_recommendation}</td>
      </tr>`;
    })
    .join("");

  const bGrid = document.getElementById("bundling-cards");
  const recs = data.bundling_recommendations || [];
  if (!recs.length) {
    bGrid.innerHTML = `<div class="text-muted">Jalankan ulang klastering pada periode data di atas untuk menghasilkan rekomendasi bundling baru.</div>`;
  } else {
    bGrid.innerHTML = recs
      .map(
        (r, idx) => `
        <div class="card card-promo">
          <div class="flex-between">
            <span class="badge" style="background:#1e3a5f;color:#fff;">Co-Occurrence: ${r.co_occurrence_count} struk</span>
            <span class="badge badge-best">Profit: +${formatRp(r.estimated_profit)}</span>
          </div>
          <h4 style="margin:0.45rem 0 0.25rem;color:#1e3a5f;">${r.title}</h4>
          <div style="font-size:0.86rem;">
            Harga Normal: <span style="text-decoration:line-through;">${formatRp(r.normal_total)}</span> →
            <strong>Saran Paket: ${formatRp(r.suggested_bundle_price)}</strong>
          </div>
          <div class="text-muted" style="font-size:0.8rem;">Total HPP Gabungan: ${formatRp(r.total_hpp)} (Batas Aman Terpenuhi)</div>
          <button class="btn btn-primary btn-sm mt-2" onclick='publishBundling(${JSON.stringify(r)})'>
            Terbitkan Promo 1-Klik ke Etalase
          </button>
        </div>`
      )
      .join("");
  }

  document.getElementById("centroids-log").innerHTML = (m.centroids_history || [])
    .map(
      (step) =>
        `<div>Iterasi ${step.iteration}: ${JSON.stringify(step.centroids)}</div>`
    )
    .join("");
}

async function publishBundling(rec) {
  const start = lastPeriodEnd || new Date().toISOString().slice(0, 10);
  const endDateObj = new Date(start);
  endDateObj.setDate(endDateObj.getDate() + 30);
  const end = endDateObj.toISOString().slice(0, 10);

  const res = await fetch("/api/master/promos", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      title: rec.title,
      promo_type: "bundling",
      bundle_price: rec.suggested_bundle_price,
      start_date: start,
      end_date: end,
      is_kmeans_suggested: true,
      is_active: true,
      items: rec.menu_ids.map((id) => ({ menu_id: id, qty: 1 })),
    }),
  });
  const data = await res.json();
  if (!res.ok) {
    showToast(data.detail || "Gagal menerbitkan promo", true);
    return;
  }
  showToast(`Promo '${data.title}' berhasil tayang di etalase depan!`);
}

function drawElbowChart(points) {
  const canvas = document.getElementById("elbow-canvas");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!points.length) return;

  const pad = { l: 55, r: 25, t: 20, b: 35 };
  const w = canvas.width - pad.l - pad.r;
  const h = canvas.height - pad.t - pad.b;

  const maxSse = Math.max(...points.map((p) => p.sse), 0.1);
  ctx.strokeStyle = "#cbd5e1";
  ctx.beginPath();
  ctx.moveTo(pad.l, pad.t);
  ctx.lineTo(pad.l, pad.t + h);
  ctx.lineTo(pad.l + w, pad.t + h);
  ctx.stroke();

  ctx.strokeStyle = "#1e3a5f";
  ctx.lineWidth = 2.5;
  ctx.beginPath();
  points.forEach((pt, idx) => {
    const x = pad.l + (points.length === 1 ? w / 2 : (idx / (points.length - 1)) * w);
    const y = pad.t + h - (pt.sse / maxSse) * (h * 0.85);
    if (idx === 0) ctx.moveTo(x, y);
    else ctx.lineTo(x, y);
  });
  ctx.stroke();

  points.forEach((pt, idx) => {
    const x = pad.l + (points.length === 1 ? w / 2 : (idx / (points.length - 1)) * w);
    const y = pad.t + h - (pt.sse / maxSse) * (h * 0.85);
    ctx.fillStyle = pt.k === 3 ? "#f59e0b" : "#0f766e";
    ctx.beginPath();
    ctx.arc(x, y, pt.k === 3 ? 6.5 : 4.5, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = "#0f172a";
    ctx.font = "12px Segoe UI";
    ctx.textAlign = "center";
    ctx.fillText(`k=${pt.k}`, x, pad.t + h + 18);
    ctx.fillText(pt.sse.toFixed(2), x, y - 10);
  });
}

function drawScatterChart(clusters) {
  const canvas = document.getElementById("scatter-canvas");
  const ctx = canvas.getContext("2d");
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  if (!clusters.length) return;

  const pad = { l: 50, r: 25, t: 20, b: 35 };
  const w = canvas.width - pad.l - pad.r;
  const h = canvas.height - pad.t - pad.b;

  const maxQty = Math.max(...clusters.map((c) => c.total_qty_sold), 10);
  const maxMargin = Math.max(...clusters.map((c) => c.margin_ratio), 60);

  ctx.strokeStyle = "#cbd5e1";
  ctx.beginPath();
  ctx.moveTo(pad.l, pad.t);
  ctx.lineTo(pad.l, pad.t + h);
  ctx.lineTo(pad.l + w, pad.t + h);
  ctx.stroke();

  clusters.forEach((c) => {
    const x = pad.l + (c.total_qty_sold / maxQty) * (w * 0.9);
    const y = pad.t + h - (c.margin_ratio / maxMargin) * (h * 0.85);
    ctx.fillStyle =
      c.cluster_label === "Best Seller"
        ? "#059669"
        : c.cluster_label === "Pendamping Stabil"
        ? "#2563eb"
        : "#e11d48";
    ctx.beginPath();
    ctx.arc(x, y, 7, 0, Math.PI * 2);
    ctx.fill();

    ctx.fillStyle = "#0f172a";
    ctx.font = "11px Segoe UI";
    ctx.textAlign = "left";
    ctx.fillText(c.name.slice(0, 14), x + 9, y + 4);
  });
}

loadLatestAnalytics();
