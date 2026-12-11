"""K-Means Clustering (k=3) & Cross-Cluster Smart Bundling Engine."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from app.schemas import ClusterAnalyzeRequest, ClusterItemInput


def _min_max_normalize(matrix: np.ndarray) -> np.ndarray:
    """Scale each feature column to [0, 1], safely handling zero-variance columns."""
    mins = matrix.min(axis=0)
    maxs = matrix.max(axis=0)
    ranges = maxs - mins
    safe_ranges = np.where(ranges == 0, 1.0, ranges)
    normalized = (matrix - mins) / safe_ranges
    return np.where(ranges == 0, 0.0, normalized)


def _kmeans_fit(
    X: np.ndarray, k: int, max_iter: int = 100, n_init: int = 10, seed: int = 42
) -> tuple[np.ndarray, np.ndarray, float, list[dict[str, Any]]]:
    """Deterministic multi-start K-Means with Euclidean distance and centroid history tracking."""
    rng = np.random.default_rng(seed)
    n_samples = X.shape[0]
    best_inertia = float("inf")
    best_labels = np.zeros(n_samples, dtype=int)
    best_centroids = X[:k].copy()
    best_history: list[dict[str, Any]] = []

    for init_idx in range(n_init):
        if init_idx == 0:
            # Deterministic spread initialization (K-Means++ style)
            first_idx = int(np.argmax(np.sum(X, axis=1)))
            centroids = [X[first_idx].copy()]
            for _ in range(1, k):
                dists = np.min(
                    [np.sum((X - c) ** 2, axis=1) for c in centroids], axis=0
                )
                next_idx = int(np.argmax(dists))
                centroids.append(X[next_idx].copy())
            centroids = np.array(centroids, dtype=float)
        else:
            chosen = rng.choice(n_samples, size=k, replace=False)
            centroids = X[chosen].copy()

        history: list[dict[str, Any]] = [
            {"iteration": 0, "centroids": np.round(centroids, 4).tolist()}
        ]
        labels = np.zeros(n_samples, dtype=int)

        for it in range(1, max_iter + 1):
            # Euclidean distance matrix (n_samples, k)
            dists = np.sqrt(np.sum((X[:, np.newaxis, :] - centroids[np.newaxis, :, :]) ** 2, axis=2))
            new_labels = np.argmin(dists, axis=1)

            new_centroids = centroids.copy()
            for j in range(k):
                members = X[new_labels == j]
                if len(members) > 0:
                    new_centroids[j] = members.mean(axis=0)
                else:
                    # Reassign empty centroid to farthest sample
                    min_sample_dists = np.min(dists, axis=1)
                    farthest_idx = int(np.argmax(min_sample_dists))
                    new_centroids[j] = X[farthest_idx].copy()

            shift = float(np.linalg.norm(new_centroids - centroids))
            centroids = new_centroids
            labels = new_labels
            history.append({"iteration": it, "centroids": np.round(centroids, 4).tolist()})
            if shift < 1e-6:
                break

        inertia = float(sum(np.sum((X[labels == j] - centroids[j]) ** 2) for j in range(k)))
        if inertia < best_inertia:
            best_inertia = inertia
            best_labels = labels.copy()
            best_centroids = centroids.copy()
            best_history = history

    return best_labels, best_centroids, best_inertia, best_history


def compute_silhouette_score(X: np.ndarray, labels: np.ndarray) -> float:
    """Compute mean Silhouette Coefficient across all samples."""
    n = X.shape[0]
    unique_labels = np.unique(labels)
    if len(unique_labels) < 2 or len(unique_labels) >= n:
        return 0.0

    dist_matrix = np.sqrt(np.sum((X[:, np.newaxis, :] - X[np.newaxis, :, :]) ** 2, axis=2))
    scores: list[float] = []

    for i in range(n):
        own_cluster = labels[i]
        own_mask = labels == own_cluster
        own_count = int(np.sum(own_mask))

        if own_count <= 1:
            scores.append(0.0)
            continue

        a_i = float(np.sum(dist_matrix[i, own_mask]) / (own_count - 1))
        b_i = float("inf")
        for other_label in unique_labels:
            if other_label == own_cluster:
                continue
            other_mask = labels == other_label
            other_mean = float(np.mean(dist_matrix[i, other_mask]))
            if other_mean < b_i:
                b_i = other_mean

        denom = max(a_i, b_i)
        s_i = 0.0 if denom == 0 else (b_i - a_i) / denom
        scores.append(s_i)

    return float(np.mean(scores))


def compute_davies_bouldin_index(
    X: np.ndarray, labels: np.ndarray, centroids: np.ndarray
) -> float:
    """Compute Davies-Bouldin Index (lower values indicate better cluster separation)."""
    unique_labels = np.unique(labels)
    k = len(unique_labels)
    if k < 2:
        return 0.0

    scatters: dict[int, float] = {}
    for lbl in unique_labels:
        members = X[labels == lbl]
        if len(members) == 0:
            scatters[int(lbl)] = 0.0
        else:
            dists = np.linalg.norm(members - centroids[lbl], axis=1)
            scatters[int(lbl)] = float(np.mean(dists))

    db_values: list[float] = []
    for i in unique_labels:
        max_ratio = 0.0
        for j in unique_labels:
            if i == j:
                continue
            centroid_dist = float(np.linalg.norm(centroids[i] - centroids[j]))
            if centroid_dist <= 1e-12:
                ratio = 0.0
            else:
                ratio = (scatters[int(i)] + scatters[int(j)]) / centroid_dist
            if ratio > max_ratio:
                max_ratio = ratio
        db_values.append(max_ratio)

    return float(np.mean(db_values))


def _assign_cluster_labels(
    X_norm: np.ndarray, raw_labels: np.ndarray, k: int
) -> tuple[dict[int, int], dict[int, str]]:
    """Sort clusters by composite performance score so 0=Best Seller, 1=Pendamping Stabil, last=Slow-Moving."""
    scores: list[tuple[int, float]] = []
    for cid in range(k):
        members = X_norm[raw_labels == cid]
        if len(members) == 0:
            scores.append((cid, -1.0))
        else:
            # Weight volume and frequency higher, plus margin contribution
            perf = float(np.mean(members[:, 0] + members[:, 1] + 0.35 * members[:, 2]))
            scores.append((cid, perf))

    scores.sort(key=lambda x: x[1], reverse=True)
    remap: dict[int, int] = {}
    label_map: dict[int, str] = {}

    for rank, (orig_cid, _) in enumerate(scores):
        remap[orig_cid] = rank
        if rank == 0:
            label_map[rank] = "Best Seller"
        elif rank == len(scores) - 1:
            label_map[rank] = "Slow-Moving"
        else:
            label_map[rank] = "Pendamping Stabil"

    return remap, label_map


def _build_promo_recommendation(cluster_label: str, item: ClusterItemInput) -> str:
    if cluster_label == "Best Seller":
        return f"Pertahankan stok harian & jadikan jangkar paket bundling ({item.name})."
    if cluster_label == "Slow-Moving":
        return f"Pasangkan dalam Smart Bundling lintas klaster dengan menu Best Seller untuk mempercepat serapan stok ({item.name})."
    return f"Tampilkan sebagai saran pelengkap (cross-selling) pada keranjang pelanggan ({item.name})."


def _round_to_500(val: float) -> float:
    return float(round(val / 500.0) * 500.0)


def generate_smart_bundling(
    clustered_items: list[dict[str, Any]],
    co_occurrences: list[Any],
    max_recommendations: int = 5,
) -> list[dict[str, Any]]:
    """Generate cross-cluster bundling (Best Seller x Slow-Moving) with strict HPP safety & co-occurrence ranking."""
    co_map: dict[tuple[int, int], int] = {}
    for co in co_occurrences:
        a, b = sorted((co.menu_a, co.menu_b))
        co_map[(a, b)] = co_map.get((a, b), 0) + co.pair_count

    best_sellers = [c for c in clustered_items if c["cluster_label"] == "Best Seller"]
    slow_movers = [c for c in clustered_items if c["cluster_label"] == "Slow-Moving"]

    # Deduplicate by menu_id (when granularity='variant', pick highest-selling variant per menu)
    seen_best: dict[int, dict[str, Any]] = {}
    for b in sorted(best_sellers, key=lambda x: x["total_qty_sold"], reverse=True):
        seen_best.setdefault(b["menu_id"], b)

    seen_slow: dict[int, dict[str, Any]] = {}
    for s in sorted(slow_movers, key=lambda x: x["total_qty_sold"]):
        seen_slow.setdefault(s["menu_id"], s)

    recommendations: list[dict[str, Any]] = []
    for best in seen_best.values():
        for slow in seen_slow.values():
            if best["menu_id"] == slow["menu_id"]:
                continue

            normal_total = float(best["selling_price"] + slow["selling_price"])
            total_hpp = float(best["hpp_cost"] + slow["hpp_cost"])
            if normal_total <= total_hpp:
                continue

            # Target ~15% discount, clamped strictly above total_hpp
            target_discounted = _round_to_500(normal_total * 0.85)
            min_safe_price = total_hpp + 500.0 if normal_total >= total_hpp + 1000.0 else total_hpp + 100.0
            suggested_price = max(target_discounted, min_safe_price)
            if suggested_price >= normal_total:
                suggested_price = max(total_hpp + 100.0, normal_total - 500.0)
            if suggested_price <= total_hpp:
                continue

            estimated_profit = round(suggested_price - total_hpp, 2)
            pair_key = tuple(sorted((best["menu_id"], slow["menu_id"])))
            pair_count = co_map.get(pair_key, 0)

            recommendations.append(
                {
                    "title": f"Paket Hemat {best['name']} + {slow['name']}",
                    "menu_ids": [best["menu_id"], slow["menu_id"]],
                    "menu_names": [best["name"], slow["name"]],
                    "normal_total": round(normal_total, 2),
                    "suggested_bundle_price": round(suggested_price, 2),
                    "total_hpp": round(total_hpp, 2),
                    "estimated_profit": estimated_profit,
                    "co_occurrence_count": pair_count,
                }
            )

    recommendations.sort(
        key=lambda r: (r["co_occurrence_count"], r["estimated_profit"]), reverse=True
    )
    return recommendations[:max_recommendations]


def run_clustering_analysis(payload: ClusterAnalyzeRequest) -> dict[str, Any]:
    """Execute full K-Means pipeline with edge-case guards, Elbow WCSS, Silhouette, DBI, and Smart Bundling."""
    items = payload.items
    k = payload.k

    if len(items) == 0:
        return {
            "status": "insufficient_data",
            "message": "Dataset kosong: belum ada transaksi pada rentang tanggal terpilih.",
            "metrics": None,
            "clusters": [],
            "bundling_recommendations": [],
        }

    if len(items) < k:
        return {
            "status": "insufficient_data",
            "message": f"Jumlah item ({len(items)}) lebih sedikit dari jumlah klaster k ({k}). Tambah rentang tanggal atau gunakan granularitas varian.",
            "metrics": None,
            "clusters": [],
            "bundling_recommendations": [],
        }

    raw_matrix = np.array(
        [[it.total_qty_sold, it.trx_frequency, it.margin_ratio] for it in items],
        dtype=float,
    )
    X_norm = _min_max_normalize(raw_matrix)

    unique_rows = np.unique(X_norm, axis=0)
    if len(unique_rows) < k:
        return {
            "status": "insufficient_data",
            "message": f"Variasi nilai transaksi unik ({len(unique_rows)}) belum mencukupi untuk membentuk {k} klaster berbeda.",
            "metrics": None,
            "clusters": [],
            "bundling_recommendations": [],
        }

    raw_labels, centroids, inertia_sse, centroids_history = _kmeans_fit(X_norm, k=k)
    remap, label_map = _assign_cluster_labels(X_norm, raw_labels, k=k)

    remapped_labels = np.array([remap[int(lbl)] for lbl in raw_labels], dtype=int)
    remapped_centroids = np.zeros_like(centroids)
    for orig_id, new_id in remap.items():
        remapped_centroids[new_id] = centroids[orig_id]

    silhouette = compute_silhouette_score(X_norm, remapped_labels)
    dbi = compute_davies_bouldin_index(X_norm, remapped_labels, remapped_centroids)

    # Compute Elbow curve for k = 2 .. min(5, len(unique_rows))
    max_elbow_k = min(5, len(unique_rows))
    elbow_curve: list[dict[str, Any]] = []
    for ek in range(2, max_elbow_k + 1):
        _, _, ek_sse, _ = _kmeans_fit(X_norm, k=ek, n_init=6)
        elbow_curve.append({"k": ek, "sse": round(ek_sse, 4)})

    clusters_output: list[dict[str, Any]] = []
    bundling_input: list[dict[str, Any]] = []

    for idx, item in enumerate(items):
        c_idx = int(remapped_labels[idx])
        c_label = label_map[c_idx]
        rec_text = _build_promo_recommendation(c_label, item)

        clusters_output.append(
            {
                "menu_id": item.menu_id,
                "variant_id": item.variant_id,
                "name": item.name,
                "total_qty_sold": item.total_qty_sold,
                "trx_frequency": item.trx_frequency,
                "margin_ratio": round(item.margin_ratio, 2),
                "cluster_index": c_idx,
                "cluster_label": c_label,
                "promo_recommendation": rec_text,
            }
        )
        bundling_input.append(
            {
                "menu_id": item.menu_id,
                "variant_id": item.variant_id,
                "name": item.name,
                "total_qty_sold": item.total_qty_sold,
                "selling_price": item.selling_price,
                "hpp_cost": item.hpp_cost,
                "cluster_label": c_label,
            }
        )

    bundling_recs = generate_smart_bundling(bundling_input, payload.co_occurrences)

    return {
        "status": "success",
        "message": f"Klastering K-Means (k={k}) berhasil pada {len(items)} item.",
        "metrics": {
            "k_value": k,
            "silhouette_score": round(silhouette, 4),
            "davies_bouldin_index": round(dbi, 4),
            "inertia_sse": round(inertia_sse, 4),
            "elbow_curve": elbow_curve,
            "centroids_history": centroids_history,
        },
        "clusters": clusters_output,
        "bundling_recommendations": bundling_recs,
    }
