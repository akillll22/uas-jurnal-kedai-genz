"""Core business services: Atomic Orders/Stock, POS, Catalog, Reports, and K-Means Persistence."""

from __future__ import annotations

import csv
import io
import json
from datetime import datetime, timedelta
from typing import Any

from fastapi import HTTPException, status

from app.database import atomic_transaction, get_connection
from app.ml_engine import run_clustering_analysis
from app.schemas import (
    ClusterAnalyzeRequest,
    ClusterItemInput,
    ClusterPeriod,
    CoOccurrenceInput,
    OrderItemInput,
    OrderStatusUpdateRequest,
)


def _today_str() -> str:
    return datetime.now().strftime("%Y-%m-%d")


def _now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def get_public_catalog() -> dict[str, Any]:
    """Return categories, active menus with variants & stock, and active bundling promos."""
    conn = get_connection()
    try:
        categories = [
            dict(r)
            for r in conn.execute("SELECT id, name, slug FROM categories ORDER BY id").fetchall()
        ]
        menus = [
            dict(r)
            for r in conn.execute(
                """
                SELECT m.*, c.name AS category_name, c.slug AS category_slug
                FROM menus m
                JOIN categories c ON c.id = m.category_id
                WHERE m.is_active = 1
                ORDER BY m.category_id, m.sku_code
                """
            ).fetchall()
        ]
        variants_rows = conn.execute(
            "SELECT id, menu_id, variant_name, extra_price FROM menu_variants ORDER BY id"
        ).fetchall()
        variants_map: dict[int, list[dict[str, Any]]] = {}
        for v in variants_rows:
            variants_map.setdefault(v["menu_id"], []).append(dict(v))

        for m in menus:
            m["variants"] = variants_map.get(m["id"], [])
            m["margin_ratio"] = round(
                ((m["selling_price"] - m["hpp_cost"]) / m["selling_price"]) * 100.0, 2
            ) if m["selling_price"] > 0 else 0.0

        today = _today_str()
        promos = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM promos
                WHERE is_active = 1 AND start_date <= ? AND end_date >= ?
                ORDER BY is_kmeans_suggested DESC, id DESC
                """,
                (today, today),
            ).fetchall()
        ]
        for p in promos:
            p_items = [
                dict(pi)
                for pi in conn.execute(
                    """
                    SELECT pi.menu_id, pi.qty, m.name AS menu_name, m.selling_price,
                           m.hpp_cost, m.daily_stock, m.is_active AS menu_active
                    FROM promo_items pi
                    JOIN menus m ON m.id = pi.menu_id
                    WHERE pi.promo_id = ?
                    """,
                    (p["id"],),
                ).fetchall()
            ]
            p["items"] = p_items
            p["normal_total"] = sum(it["selling_price"] * it["qty"] for it in p_items)
            p["total_hpp"] = sum(it["hpp_cost"] * it["qty"] for it in p_items)
            p["is_stock_available"] = bool(p_items) and all(
                it["menu_active"] == 1 and it["daily_stock"] >= it["qty"] for it in p_items
            )

        return {
            "categories": categories,
            "menus": menus,
            "promos": promos,
        }
    finally:
        conn.close()


def _next_invoice_and_queue(conn) -> tuple[str, str]:
    now = datetime.now()
    date_prefix = now.strftime("%Y%m%d")
    day_iso = now.strftime("%Y-%m-%d")

    count_today = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE substr(created_at, 1, 10) = ?",
        (day_iso,),
    ).fetchone()[0]

    seq = int(count_today) + 1
    while True:
        inv_code = f"INV-{date_prefix}-{seq:03d}"
        exists = conn.execute(
            "SELECT 1 FROM orders WHERE invoice_code = ?", (inv_code,)
        ).fetchone()
        if not exists:
            break
        seq += 1
    queue_number = f"A-{seq:03d}"
    return inv_code, queue_number


def create_order_atomic(
    customer_name: str,
    table_label: str | None,
    order_channel: str,
    payment_method: str,
    items: list[OrderItemInput],
    cash_received: float = 0.0,
    initial_status: str = "pending",
) -> dict[str, Any]:
    """Create an order inside an immediate write transaction, validating and deducting daily_stock atomically."""
    conn = get_connection()
    try:
        with atomic_transaction(conn):
            needed_stock: dict[int, int] = {}
            resolved_lines: list[dict[str, Any]] = []
            total_revenue = 0.0
            total_hpp = 0.0

            for item in items:
                if item.menu_id is not None:
                    menu = conn.execute(
                        "SELECT * FROM menus WHERE id = ? AND is_active = 1", (item.menu_id,)
                    ).fetchone()
                    if not menu:
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail=f"Menu ID {item.menu_id} tidak ditemukan atau nonaktif.",
                        )

                    extra_price = 0.0
                    variant_label = ""
                    if item.variant_id is not None:
                        var_row = conn.execute(
                            "SELECT * FROM menu_variants WHERE id = ? AND menu_id = ?",
                            (item.variant_id, item.menu_id),
                        ).fetchone()
                        if not var_row:
                            raise HTTPException(
                                status_code=status.HTTP_400_BAD_REQUEST,
                                detail=f"Varian ID {item.variant_id} tidak valid untuk menu {menu['name']}.",
                            )
                        extra_price = float(var_row["extra_price"])
                        variant_label = f" ({var_row['variant_name']})"

                    needed_stock[menu["id"]] = needed_stock.get(menu["id"], 0) + item.qty
                    unit_price = float(menu["selling_price"]) + extra_price
                    unit_hpp = float(menu["hpp_cost"])
                    total_revenue += unit_price * item.qty
                    total_hpp += unit_hpp * item.qty
                    resolved_lines.append(
                        {
                            "menu_id": menu["id"],
                            "variant_id": item.variant_id,
                            "promo_id": None,
                            "item_name": f"{menu['name']}{variant_label}",
                            "qty": item.qty,
                            "unit_price": unit_price,
                            "unit_hpp": unit_hpp,
                        }
                    )

                elif item.promo_id is not None:
                    promo = conn.execute(
                        "SELECT * FROM promos WHERE id = ? AND is_active = 1", (item.promo_id,)
                    ).fetchone()
                    if not promo:
                        raise HTTPException(
                            status_code=status.HTTP_404_NOT_FOUND,
                            detail=f"Paket promo ID {item.promo_id} tidak ditemukan atau nonaktif.",
                        )
                    p_items = conn.execute(
                        """
                        SELECT pi.menu_id, pi.qty, m.name, m.hpp_cost, m.is_active
                        FROM promo_items pi
                        JOIN menus m ON m.id = pi.menu_id
                        WHERE pi.promo_id = ?
                        """,
                        (item.promo_id,),
                    ).fetchall()
                    if not p_items:
                        raise HTTPException(
                            status_code=status.HTTP_400_BAD_REQUEST,
                            detail=f"Paket promo '{promo['title']}' belum memiliki komponen menu.",
                        )

                    unit_hpp = 0.0
                    for pi in p_items:
                        if pi["is_active"] != 1:
                            raise HTTPException(
                                status_code=status.HTTP_409_CONFLICT,
                                detail=f"Komponen promo '{pi['name']}' sedang nonaktif.",
                            )
                        comp_qty = int(pi["qty"]) * item.qty
                        needed_stock[pi["menu_id"]] = needed_stock.get(pi["menu_id"], 0) + comp_qty
                        unit_hpp += float(pi["hpp_cost"]) * int(pi["qty"])

                    unit_price = float(promo["bundle_price"])
                    total_revenue += unit_price * item.qty
                    total_hpp += unit_hpp * item.qty
                    resolved_lines.append(
                        {
                            "menu_id": None,
                            "variant_id": None,
                            "promo_id": promo["id"],
                            "item_name": promo["title"],
                            "qty": item.qty,
                            "unit_price": unit_price,
                            "unit_hpp": unit_hpp,
                        }
                    )

            # Atomic stock verification & deduction
            for mid, req_qty in needed_stock.items():
                row = conn.execute(
                    "SELECT id, name, daily_stock FROM menus WHERE id = ?", (mid,)
                ).fetchone()
                if not row or int(row["daily_stock"]) < req_qty:
                    avail = int(row["daily_stock"]) if row else 0
                    mname = row["name"] if row else f"Menu #{mid}"
                    raise HTTPException(
                        status_code=status.HTTP_409_CONFLICT,
                        detail=f"Stok harian '{mname}' tidak mencukupi (tersisa {avail}, diminta {req_qty}).",
                    )

            for mid, req_qty in needed_stock.items():
                conn.execute(
                    "UPDATE menus SET daily_stock = daily_stock - ? WHERE id = ?",
                    (req_qty, mid),
                )

            # Cash calculation
            actual_cash_received = float(cash_received)
            change_amount = 0.0
            if payment_method == "cash" and initial_status == "completed":
                if actual_cash_received == 0:
                    actual_cash_received = total_revenue
                elif actual_cash_received < total_revenue:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Uang tunai (Rp{actual_cash_received:,.0f}) kurang dari total (Rp{total_revenue:,.0f}).",
                    )
                change_amount = actual_cash_received - total_revenue
            elif payment_method == "qris":
                actual_cash_received = total_revenue if initial_status == "completed" else 0.0
                change_amount = 0.0

            inv_code, queue_number = _next_invoice_and_queue(conn)
            created_at = _now_str()

            cur = conn.execute(
                """
                INSERT INTO orders (
                    invoice_code, queue_number, customer_name, table_label, order_channel,
                    status, payment_method, cash_received, change_amount,
                    total_revenue, total_hpp, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    inv_code,
                    queue_number,
                    customer_name.strip(),
                    table_label or ("Kasir" if order_channel == "pos_kasir" else "Meja QR"),
                    order_channel,
                    initial_status,
                    payment_method,
                    actual_cash_received,
                    change_amount,
                    total_revenue,
                    total_hpp,
                    created_at,
                ),
            )
            order_id = cur.lastrowid

            for line in resolved_lines:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, menu_id, variant_id, promo_id, item_name, qty, unit_price, unit_hpp
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        line["menu_id"],
                        line["variant_id"],
                        line["promo_id"],
                        line["item_name"],
                        line["qty"],
                        line["unit_price"],
                        line["unit_hpp"],
                    ),
                )

            order_row = dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
            order_row["items"] = resolved_lines
            return order_row
    finally:
        conn.close()


def get_live_orders(include_completed_today: bool = True) -> list[dict[str, Any]]:
    """Return queue orders for Live Order Board (today's orders + any active pending/processing)."""
    conn = get_connection()
    try:
        today = _today_str()
        if include_completed_today:
            rows = conn.execute(
                """
                SELECT * FROM orders
                WHERE status IN ('pending', 'processing')
                   OR substr(created_at, 1, 10) = ?
                ORDER BY
                    CASE status
                        WHEN 'pending' THEN 1
                        WHEN 'processing' THEN 2
                        WHEN 'completed' THEN 3
                        ELSE 4
                    END,
                    id DESC
                LIMIT 100
                """,
                (today,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT * FROM orders
                WHERE status IN ('pending', 'processing')
                ORDER BY id ASC
                """
            ).fetchall()

        orders = [dict(r) for r in rows]
        for o in orders:
            o["items"] = [
                dict(it)
                for it in conn.execute(
                    "SELECT * FROM order_items WHERE order_id = ?", (o["id"],)
                ).fetchall()
            ]
        return orders
    finally:
        conn.close()


def get_public_queue_status(invoice_code: str | None = None) -> dict[str, Any]:
    """Return active public queue numbers and optional specific invoice lookup."""
    conn = get_connection()
    try:
        today = _today_str()
        active = [
            dict(r)
            for r in conn.execute(
                """
                SELECT invoice_code, queue_number, customer_name, status, order_channel, created_at
                FROM orders
                WHERE status IN ('pending', 'processing')
                   OR (status = 'completed' AND substr(created_at, 1, 10) = ?)
                ORDER BY id DESC
                LIMIT 20
                """,
                (today,),
            ).fetchall()
        ]
        lookup = None
        if invoice_code:
            row = conn.execute(
                """
                SELECT invoice_code, queue_number, customer_name, status, payment_method, total_revenue, created_at
                FROM orders WHERE invoice_code = ?
                """,
                (invoice_code,),
            ).fetchone()
            if row:
                lookup = dict(row)
        return {"queue": active, "lookup": lookup}
    finally:
        conn.close()


def update_order_status_atomic(order_id: int, req: OrderStatusUpdateRequest) -> dict[str, Any]:
    """Update order status; restore daily_stock atomically if cancelled."""
    conn = get_connection()
    try:
        with atomic_transaction(conn):
            order = conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
            if not order:
                raise HTTPException(status_code=404, detail="Pesanan tidak ditemukan.")

            if order["status"] == "cancelled" and req.status != "cancelled":
                raise HTTPException(
                    status_code=400,
                    detail="Pesanan yang sudah dibatalkan tidak dapat diaktifkan kembali.",
                )

            # Restore stock if transitioning into cancelled
            if order["status"] != "cancelled" and req.status == "cancelled":
                items = conn.execute(
                    "SELECT * FROM order_items WHERE order_id = ?", (order_id,)
                ).fetchall()
                for it in items:
                    if it["menu_id"] is not None:
                        conn.execute(
                            "UPDATE menus SET daily_stock = daily_stock + ? WHERE id = ?",
                            (it["qty"], it["menu_id"]),
                        )
                    elif it["promo_id"] is not None:
                        p_comps = conn.execute(
                            "SELECT menu_id, qty FROM promo_items WHERE promo_id = ?",
                            (it["promo_id"],),
                        ).fetchall()
                        for pc in p_comps:
                            conn.execute(
                                "UPDATE menus SET daily_stock = daily_stock + ? WHERE id = ?",
                                (int(pc["qty"]) * int(it["qty"]), pc["menu_id"]),
                            )

            new_payment = req.payment_method or order["payment_method"]
            cash_rec = float(order["cash_received"])
            change_amt = float(order["change_amount"])
            total_rev = float(order["total_revenue"])

            if req.status == "completed":
                if new_payment == "cash":
                    given = float(req.cash_received) if req.cash_received is not None else cash_rec
                    if given == 0:
                        given = total_rev
                    elif given < total_rev:
                        raise HTTPException(
                            status_code=400,
                            detail=f"Uang tunai (Rp{given:,.0f}) kurang dari total (Rp{total_rev:,.0f}).",
                        )
                    cash_rec = given
                    change_amt = given - total_rev
                else:
                    cash_rec = total_rev
                    change_amt = 0.0

            conn.execute(
                """
                UPDATE orders
                SET status = ?, payment_method = ?, cash_received = ?, change_amount = ?
                WHERE id = ?
                """,
                (req.status, new_payment, cash_rec, change_amt, order_id),
            )
            updated = dict(conn.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone())
            updated["items"] = [
                dict(it)
                for it in conn.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            ]
            return updated
    finally:
        conn.close()


def get_financial_report(start_date: str | None = None, end_date: str | None = None) -> dict[str, Any]:
    """Summarize gross revenue, HPP, net profit, expense cycles, and daily breakdown."""
    today = datetime.now().date()
    s_date = start_date or (today - timedelta(days=30)).isoformat()
    e_date = end_date or today.isoformat()

    conn = get_connection()
    try:
        summary = dict(
            conn.execute(
                """
                SELECT
                    COUNT(*) AS total_orders,
                    COALESCE(SUM(total_revenue), 0) AS gross_revenue,
                    COALESCE(SUM(total_hpp), 0) AS total_hpp,
                    COALESCE(SUM(total_revenue - total_hpp), 0) AS gross_profit
                FROM orders
                WHERE status = 'completed'
                  AND substr(created_at, 1, 10) BETWEEN ? AND ?
                """,
                (s_date, e_date),
            ).fetchone()
        )
        expenses_total = conn.execute(
            """
            SELECT COALESCE(SUM(total_spend), 0)
            FROM expense_cycles
            WHERE purchase_date BETWEEN ? AND ?
            """,
            (s_date, e_date),
        ).fetchone()[0]

        channel_breakdown = [
            dict(r)
            for r in conn.execute(
                """
                SELECT order_channel, COUNT(*) AS trx_count, COALESCE(SUM(total_revenue), 0) AS revenue
                FROM orders
                WHERE status = 'completed'
                  AND substr(created_at, 1, 10) BETWEEN ? AND ?
                GROUP BY order_channel
                """,
                (s_date, e_date),
            ).fetchall()
        ]

        daily_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT
                    substr(created_at, 1, 10) AS trx_date,
                    COUNT(*) AS trx_count,
                    COALESCE(SUM(total_revenue), 0) AS revenue,
                    COALESCE(SUM(total_hpp), 0) AS hpp,
                    COALESCE(SUM(total_revenue - total_hpp), 0) AS profit
                FROM orders
                WHERE status = 'completed'
                  AND substr(created_at, 1, 10) BETWEEN ? AND ?
                GROUP BY substr(created_at, 1, 10)
                ORDER BY trx_date DESC
                """,
                (s_date, e_date),
            ).fetchall()
        ]

        expense_rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM expense_cycles
                WHERE purchase_date BETWEEN ? AND ?
                ORDER BY purchase_date DESC, id DESC
                """,
                (s_date, e_date),
            ).fetchall()
        ]

        return {
            "period": {"start": s_date, "end": e_date},
            "summary": {
                "total_orders": int(summary["total_orders"]),
                "gross_revenue": float(summary["gross_revenue"]),
                "total_hpp": float(summary["total_hpp"]),
                "gross_profit": float(summary["gross_profit"]),
                "total_expense_cycles": float(expenses_total),
                "cashflow_net": float(summary["gross_revenue"]) - float(expenses_total),
            },
            "channel_breakdown": channel_breakdown,
            "daily_rows": daily_rows,
            "expenses": expense_rows,
        }
    finally:
        conn.close()


def export_report_csv(start_date: str | None = None, end_date: str | None = None) -> str:
    """Generate CSV dataset of completed transactions & item details for audit/research."""
    today = datetime.now().date()
    s_date = start_date or (today - timedelta(days=30)).isoformat()
    e_date = end_date or today.isoformat()

    conn = get_connection()
    try:
        rows = conn.execute(
            """
            SELECT
                o.invoice_code, o.queue_number, o.created_at, o.customer_name,
                o.order_channel, o.payment_method, o.status,
                oi.item_name, oi.qty, oi.unit_price, oi.unit_hpp,
                (oi.qty * oi.unit_price) AS line_revenue,
                (oi.qty * oi.unit_hpp) AS line_hpp,
                (oi.qty * (oi.unit_price - oi.unit_hpp)) AS line_profit
            FROM orders o
            JOIN order_items oi ON oi.order_id = o.id
            WHERE o.status = 'completed'
              AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
            ORDER BY o.created_at DESC, o.id DESC
            """,
            (s_date, e_date),
        ).fetchall()

        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "invoice_code", "queue_number", "created_at", "customer_name",
            "order_channel", "payment_method", "status", "item_name",
            "qty", "unit_price", "unit_hpp", "line_revenue", "line_hpp", "line_profit",
        ])
        for r in rows:
            writer.writerow(list(r))
        return buf.getvalue()
    finally:
        conn.close()


def aggregate_and_run_clustering(
    period_start: str | None = None,
    period_end: str | None = None,
    k_value: int = 3,
    granularity: str = "menu",
) -> dict[str, Any]:
    """Aggregate completed sales & co-occurrences from MySQL/SQLite, run K-Means, and persist results."""
    today = datetime.now().date()
    s_date = period_start or (today - timedelta(days=30)).isoformat()
    e_date = period_end or today.isoformat()

    conn = get_connection()
    try:
        items_input: list[ClusterItemInput] = []
        if granularity == "variant":
            rows = conn.execute(
                """
                SELECT
                    m.id AS menu_id,
                    mv.id AS variant_id,
                    (m.name || ' - ' || mv.variant_name) AS item_name,
                    (m.selling_price + mv.extra_price) AS selling_price,
                    m.hpp_cost,
                    COALESCE(SUM(CASE WHEN o.id IS NOT NULL THEN oi.qty ELSE 0 END), 0) AS total_qty_sold,
                    COUNT(DISTINCT CASE WHEN o.id IS NOT NULL THEN o.id END) AS trx_frequency
                FROM menu_variants mv
                JOIN menus m ON m.id = mv.menu_id
                LEFT JOIN order_items oi ON oi.variant_id = mv.id
                LEFT JOIN orders o ON o.id = oi.order_id
                    AND o.status = 'completed'
                    AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
                WHERE m.is_active = 1
                GROUP BY mv.id
                ORDER BY m.id, mv.id
                """,
                (s_date, e_date),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT
                    m.id AS menu_id,
                    NULL AS variant_id,
                    m.name AS item_name,
                    m.selling_price,
                    m.hpp_cost,
                    COALESCE(SUM(CASE WHEN o.id IS NOT NULL THEN oi.qty ELSE 0 END), 0) AS total_qty_sold,
                    COUNT(DISTINCT CASE WHEN o.id IS NOT NULL THEN o.id END) AS trx_frequency
                FROM menus m
                LEFT JOIN order_items oi ON oi.menu_id = m.id
                LEFT JOIN orders o ON o.id = oi.order_id
                    AND o.status = 'completed'
                    AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
                WHERE m.is_active = 1
                GROUP BY m.id
                ORDER BY m.id
                """,
                (s_date, e_date),
            ).fetchall()

        total_sales_sum = sum(int(r["total_qty_sold"]) for r in rows)
        if total_sales_sum > 0:
            for r in rows:
                sell = float(r["selling_price"])
                hpp = float(r["hpp_cost"])
                margin_ratio = ((sell - hpp) / sell) * 100.0 if sell > 0 else 0.0
                items_input.append(
                    ClusterItemInput(
                        menu_id=r["menu_id"],
                        variant_id=r["variant_id"],
                        name=r["item_name"],
                        total_qty_sold=int(r["total_qty_sold"]),
                        trx_frequency=int(r["trx_frequency"]),
                        margin_ratio=round(margin_ratio, 2),
                        selling_price=sell,
                        hpp_cost=hpp,
                    )
                )

        # Compute menu co-occurrences within completed orders in the date range
        co_rows = conn.execute(
            """
            SELECT a.menu_id AS menu_a, b.menu_id AS menu_b, COUNT(DISTINCT a.order_id) AS pair_count
            FROM order_items a
            JOIN order_items b ON a.order_id = b.order_id AND a.menu_id < b.menu_id
            JOIN orders o ON o.id = a.order_id
            WHERE o.status = 'completed'
              AND substr(o.created_at, 1, 10) BETWEEN ? AND ?
              AND a.menu_id IS NOT NULL AND b.menu_id IS NOT NULL
            GROUP BY a.menu_id, b.menu_id
            """,
            (s_date, e_date),
        ).fetchall()
        co_inputs = [
            CoOccurrenceInput(menu_a=r["menu_a"], menu_b=r["menu_b"], pair_count=r["pair_count"])
            for r in co_rows
        ]

        req = ClusterAnalyzeRequest(
            k=k_value,
            granularity=granularity,
            period=ClusterPeriod(start=s_date, end=e_date),
            items=items_input,
            co_occurrences=co_inputs,
        )
        result = run_clustering_analysis(req)

        if result["status"] == "success":
            metrics = result["metrics"]
            with atomic_transaction(conn):
                cur = conn.execute(
                    """
                    INSERT INTO kmeans_runs (
                        run_date, period_start, period_end, k_value, granularity_level,
                        silhouette_score, davies_bouldin_index, inertia_sse,
                        elbow_curve_json, centroids_json
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        _now_str(),
                        s_date,
                        e_date,
                        k_value,
                        granularity,
                        metrics["silhouette_score"],
                        metrics["davies_bouldin_index"],
                        metrics["inertia_sse"],
                        json.dumps(metrics["elbow_curve"]),
                        json.dumps(metrics["centroids_history"]),
                    ),
                )
                run_id = cur.lastrowid

                for cl in result["clusters"]:
                    conn.execute(
                        """
                        INSERT INTO kmeans_results (
                            run_id, menu_id, variant_id, item_label,
                            total_qty_sold, trx_frequency, margin_ratio,
                            cluster_index, cluster_label, promo_recommendation
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            run_id,
                            cl["menu_id"],
                            cl["variant_id"],
                            cl["name"],
                            cl["total_qty_sold"],
                            cl["trx_frequency"],
                            cl["margin_ratio"],
                            cl["cluster_index"],
                            cl["cluster_label"],
                            cl["promo_recommendation"],
                        ),
                    )
                    if granularity == "menu":
                        conn.execute(
                            "UPDATE menus SET current_cluster = ? WHERE id = ?",
                            (cl["cluster_label"], cl["menu_id"]),
                        )

                result["run_id"] = run_id

        result["period"] = {"start": s_date, "end": e_date}
        result["granularity"] = granularity
        return result
    finally:
        conn.close()


def get_latest_clustering_run() -> dict[str, Any] | None:
    """Retrieve the latest persisted K-Means run and its results (fallback when ML isn't freshly run)."""
    conn = get_connection()
    try:
        run = conn.execute("SELECT * FROM kmeans_runs ORDER BY id DESC LIMIT 1").fetchone()
        if not run:
            return None
        run_dict = dict(run)
        results = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM kmeans_results WHERE run_id = ? ORDER BY cluster_index, total_qty_sold DESC",
                (run_dict["id"],),
            ).fetchall()
        ]
        run_dict["elbow_curve"] = json.loads(run_dict["elbow_curve_json"] or "[]")
        run_dict["centroids_history"] = json.loads(run_dict["centroids_json"] or "[]")
        run_dict["clusters"] = results
        return run_dict
    finally:
        conn.close()
