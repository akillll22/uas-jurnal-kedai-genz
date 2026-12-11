"""Back-Office API: Authentication, Tap POS, Live Order Board, Master Data, Expense Cycles, & CSV Reports."""

from __future__ import annotations

from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Response, status
from fastapi.responses import StreamingResponse

from app import config
from app.auth import get_current_user, require_roles, sign_session_token, verify_password
from app.database import atomic_transaction, get_connection
from app.schemas import (
    ExpenseCycleCreateRequest,
    LoginRequest,
    MenuCreateRequest,
    MenuUpdateRequest,
    OrderStatusUpdateRequest,
    PosOrderRequest,
    PromoCreateRequest,
    VariantCreateRequest,
)
from app.services import (
    create_order_atomic,
    export_report_csv,
    get_financial_report,
    get_live_orders,
    get_public_catalog,
    update_order_status_atomic,
)

router = APIRouter(prefix="/api", tags=["Back-Office POS & Management"])


# ---------------------------------------------------------------------------
# Auth Endpoints
# ---------------------------------------------------------------------------
@router.post("/auth/login")
def api_login(req: LoginRequest, response: Response):
    conn = get_connection()
    try:
        user = conn.execute(
            "SELECT * FROM users WHERE email = ? AND is_active = 1", (req.email.strip().lower(),)
        ).fetchone()
        if not user or not verify_password(req.password, user["password_hash"]):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Email atau kata sandi salah.",
            )
        user_dict = {
            "id": user["id"],
            "name": user["name"],
            "email": user["email"],
            "role": user["role"],
        }
        token = sign_session_token(user_dict)
        response.set_cookie(
            key=config.SESSION_COOKIE_NAME,
            value=token,
            httponly=True,
            samesite="lax",
            max_age=config.SESSION_MAX_AGE_SECONDS,
        )
        return {"user": user_dict}
    finally:
        conn.close()


@router.post("/auth/logout")
def api_logout(response: Response):
    response.delete_cookie(config.SESSION_COOKIE_NAME)
    return {"status": "logged_out"}


@router.get("/auth/me")
def api_me(user=Depends(get_current_user)):
    return {"user": user}


# ---------------------------------------------------------------------------
# POS & Live Order Board
# ---------------------------------------------------------------------------
@router.get("/pos/orders")
def api_pos_list_orders(
    active_only: bool = False,
    _user=Depends(require_roles("owner", "cashier")),
):
    return {"orders": get_live_orders(include_completed_today=not active_only)}


@router.post("/pos/orders", status_code=201)
def api_pos_create_order(
    req: PosOrderRequest,
    _user=Depends(require_roles("owner", "cashier")),
):
    initial_status = "completed" if req.auto_complete else "pending"
    return create_order_atomic(
        customer_name=req.customer_name,
        table_label="Kasir POS",
        order_channel=req.order_channel,
        payment_method=req.payment_method,
        items=req.items,
        cash_received=req.cash_received,
        initial_status=initial_status,
    )


@router.patch("/pos/orders/{order_id}/status")
def api_pos_update_status(
    order_id: int,
    req: OrderStatusUpdateRequest,
    _user=Depends(require_roles("owner", "cashier")),
):
    return update_order_status_atomic(order_id, req)


# ---------------------------------------------------------------------------
# Master Data: Menus, Variants, Stock, Expenses, Promos
# ---------------------------------------------------------------------------
@router.get("/master/overview")
def api_master_overview(_user=Depends(require_roles("owner", "cashier"))):
    conn = get_connection()
    try:
        categories = [dict(r) for r in conn.execute("SELECT * FROM categories ORDER BY id").fetchall()]
        menus = [
            dict(r)
            for r in conn.execute(
                """
                SELECT m.*, c.name AS category_name
                FROM menus m
                JOIN categories c ON c.id = m.category_id
                ORDER BY m.category_id, m.sku_code
                """
            ).fetchall()
        ]
        variants = [dict(r) for r in conn.execute("SELECT * FROM menu_variants ORDER BY menu_id, id").fetchall()]
        vmap: dict[int, list[dict]] = {}
        for v in variants:
            vmap.setdefault(v["menu_id"], []).append(v)
        for m in menus:
            m["variants"] = vmap.get(m["id"], [])
            m["margin_ratio"] = round(
                ((m["selling_price"] - m["hpp_cost"]) / m["selling_price"]) * 100.0, 2
            ) if m["selling_price"] > 0 else 0.0

        promos = [dict(r) for r in conn.execute("SELECT * FROM promos ORDER BY id DESC").fetchall()]
        for p in promos:
            p["items"] = [
                dict(pi)
                for pi in conn.execute(
                    """
                    SELECT pi.*, m.name AS menu_name, m.hpp_cost, m.selling_price
                    FROM promo_items pi
                    JOIN menus m ON m.id = pi.menu_id
                    WHERE pi.promo_id = ?
                    """,
                    (p["id"],),
                ).fetchall()
            ]
        expenses = [
            dict(r)
            for r in conn.execute("SELECT * FROM expense_cycles ORDER BY purchase_date DESC, id DESC").fetchall()
        ]
        return {
            "categories": categories,
            "menus": menus,
            "promos": promos,
            "expenses": expenses,
        }
    finally:
        conn.close()


@router.post("/master/menus", status_code=201)
def api_create_menu(req: MenuCreateRequest, _user=Depends(require_roles("owner"))):
    if req.hpp_cost >= req.selling_price:
        raise HTTPException(
            status_code=400,
            detail="Harga jual harus lebih besar dari HPP agar tidak merugi.",
        )
    conn = get_connection()
    try:
        with atomic_transaction(conn):
            exists = conn.execute("SELECT 1 FROM menus WHERE sku_code = ?", (req.sku_code.strip().upper(),)).fetchone()
            if exists:
                raise HTTPException(status_code=409, detail="Kode SKU sudah terdaftar.")
            default_stock = req.default_daily_stock if req.default_daily_stock is not None else req.daily_stock
            cur = conn.execute(
                """
                INSERT INTO menus (
                    category_id, sku_code, name, description, selling_price, hpp_cost,
                    daily_stock, default_daily_stock, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    req.category_id,
                    req.sku_code.strip().upper(),
                    req.name.strip(),
                    req.description or "",
                    req.selling_price,
                    req.hpp_cost,
                    req.daily_stock,
                    default_stock,
                    1 if req.is_active else 0,
                ),
            )
            menu_id = cur.lastrowid
            for vname in req.variants:
                cleaned = vname.strip()
                if cleaned:
                    conn.execute(
                        "INSERT INTO menu_variants (menu_id, variant_name, extra_price) VALUES (?, ?, 0)",
                        (menu_id, cleaned),
                    )
            return dict(conn.execute("SELECT * FROM menus WHERE id = ?", (menu_id,)).fetchone())
    finally:
        conn.close()


@router.patch("/master/menus/{menu_id}")
def api_update_menu(menu_id: int, req: MenuUpdateRequest, _user=Depends(require_roles("owner"))):
    conn = get_connection()
    try:
        existing = conn.execute("SELECT * FROM menus WHERE id = ?", (menu_id,)).fetchone()
        if not existing:
            raise HTTPException(status_code=404, detail="Menu tidak ditemukan.")

        new_sell = req.selling_price if req.selling_price is not None else existing["selling_price"]
        new_hpp = req.hpp_cost if req.hpp_cost is not None else existing["hpp_cost"]
        if new_hpp >= new_sell:
            raise HTTPException(status_code=400, detail="Harga jual harus lebih besar dari HPP.")

        with atomic_transaction(conn):
            conn.execute(
                """
                UPDATE menus SET
                    category_id = ?, name = ?, description = ?,
                    selling_price = ?, hpp_cost = ?,
                    daily_stock = ?, default_daily_stock = ?, is_active = ?
                WHERE id = ?
                """,
                (
                    req.category_id if req.category_id is not None else existing["category_id"],
                    req.name.strip() if req.name is not None else existing["name"],
                    req.description if req.description is not None else existing["description"],
                    new_sell,
                    new_hpp,
                    req.daily_stock if req.daily_stock is not None else existing["daily_stock"],
                    req.default_daily_stock if req.default_daily_stock is not None else existing["default_daily_stock"],
                    (1 if req.is_active else 0) if req.is_active is not None else existing["is_active"],
                    menu_id,
                ),
            )
            return dict(conn.execute("SELECT * FROM menus WHERE id = ?", (menu_id,)).fetchone())
    finally:
        conn.close()


@router.post("/master/menus/reset-stock")
def api_reset_daily_stock(_user=Depends(require_roles("owner", "cashier"))):
    conn = get_connection()
    try:
        with atomic_transaction(conn):
            conn.execute("UPDATE menus SET daily_stock = default_daily_stock WHERE is_active = 1")
        return {"status": "ok", "message": "Stok harian seluruh menu aktif telah direset ke kuota standar."}
    finally:
        conn.close()


@router.post("/master/variants", status_code=201)
def api_create_variant(req: VariantCreateRequest, _user=Depends(require_roles("owner"))):
    conn = get_connection()
    try:
        menu = conn.execute("SELECT id FROM menus WHERE id = ?", (req.menu_id,)).fetchone()
        if not menu:
            raise HTTPException(status_code=404, detail="Menu tidak ditemukan.")
        with atomic_transaction(conn):
            cur = conn.execute(
                "INSERT INTO menu_variants (menu_id, variant_name, extra_price) VALUES (?, ?, ?)",
                (req.menu_id, req.variant_name.strip(), req.extra_price),
            )
            return dict(conn.execute("SELECT * FROM menu_variants WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@router.post("/master/expenses", status_code=201)
def api_create_expense(req: ExpenseCycleCreateRequest, _user=Depends(require_roles("owner"))):
    conn = get_connection()
    try:
        with atomic_transaction(conn):
            cur = conn.execute(
                "INSERT INTO expense_cycles (purchase_date, description, total_spend) VALUES (?, ?, ?)",
                (req.purchase_date, req.description.strip(), req.total_spend),
            )
            return dict(conn.execute("SELECT * FROM expense_cycles WHERE id = ?", (cur.lastrowid,)).fetchone())
    finally:
        conn.close()


@router.post("/master/promos", status_code=201)
def api_create_promo(req: PromoCreateRequest, _user=Depends(require_roles("owner"))):
    conn = get_connection()
    try:
        total_hpp = 0.0
        for pi in req.items:
            m = conn.execute("SELECT hpp_cost FROM menus WHERE id = ?", (pi.menu_id,)).fetchone()
            if not m:
                raise HTTPException(status_code=404, detail=f"Menu ID {pi.menu_id} tidak ditemukan.")
            total_hpp += float(m["hpp_cost"]) * pi.qty

        if req.bundle_price <= total_hpp:
            raise HTTPException(
                status_code=400,
                detail=f"Harga paket (Rp{req.bundle_price:,.0f}) harus lebih tinggi dari total HPP gabungan (Rp{total_hpp:,.0f}).",
            )

        with atomic_transaction(conn):
            cur = conn.execute(
                """
                INSERT INTO promos (title, promo_type, bundle_price, start_date, end_date, is_kmeans_suggested, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    req.title.strip(),
                    req.promo_type,
                    req.bundle_price,
                    req.start_date,
                    req.end_date,
                    1 if req.is_kmeans_suggested else 0,
                    1 if req.is_active else 0,
                ),
            )
            promo_id = cur.lastrowid
            for pi in req.items:
                conn.execute(
                    "INSERT INTO promo_items (promo_id, menu_id, qty) VALUES (?, ?, ?)",
                    (promo_id, pi.menu_id, pi.qty),
                )
            return dict(conn.execute("SELECT * FROM promos WHERE id = ?", (promo_id,)).fetchone())
    finally:
        conn.close()


@router.patch("/master/promos/{promo_id}/toggle")
def api_toggle_promo(promo_id: int, _user=Depends(require_roles("owner"))):
    conn = get_connection()
    try:
        row = conn.execute("SELECT * FROM promos WHERE id = ?", (promo_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Promo tidak ditemukan.")
        new_active = 0 if row["is_active"] == 1 else 1
        with atomic_transaction(conn):
            conn.execute("UPDATE promos SET is_active = ? WHERE id = ?", (new_active, promo_id))
        return {"id": promo_id, "is_active": new_active}
    finally:
        conn.close()


# ---------------------------------------------------------------------------
# Financial Reports & CSV Export
# ---------------------------------------------------------------------------
@router.get("/reports/summary")
def api_reports_summary(
    start_date: str | None = None,
    end_date: str | None = None,
    _user=Depends(require_roles("owner")),
):
    return get_financial_report(start_date=start_date, end_date=end_date)


@router.get("/reports/export.csv")
def api_reports_export_csv(
    start_date: str | None = None,
    end_date: str | None = None,
    _user=Depends(require_roles("owner")),
):
    csv_text = export_report_csv(start_date=start_date, end_date=end_date)
    filename = f"laporan_kedai_genz_{datetime.now().strftime('%Y%m%d')}.csv"
    return StreamingResponse(
        iter([csv_text]),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
