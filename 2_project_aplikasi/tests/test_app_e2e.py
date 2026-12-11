"""End-to-End tests for Public QR Order, Atomic Stock Concurrency, RBAC, POS, Reports, & Analytics."""

from __future__ import annotations

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi import HTTPException, Response
from starlette.requests import Request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import config
from app.auth import require_roles
from app.database import get_connection, init_db
from app.routers.ml_api import api_analytics_latest, api_analytics_run
from app.routers.pages import (
    page_analytics,
    page_board,
    page_login,
    page_master,
    page_pos,
    page_reports,
    page_storefront,
)
from app.routers.pos_api import (
    api_create_expense,
    api_create_promo,
    api_login,
    api_pos_create_order,
    api_pos_list_orders,
    api_pos_update_status,
    api_reports_summary,
)
from app.routers.public_api import api_public_catalog, api_public_create_order, api_public_queue
from app.schemas import (
    ExpenseCycleCreateRequest,
    LoginRequest,
    OrderItemInput,
    OrderStatusUpdateRequest,
    PosOrderRequest,
    PromoCreateRequest,
    PromoItemInput,
    PublicOrderRequest,
    RunAnalyticsFromDbRequest,
)
from app.seed import seed_initial_data
from app.services import create_order_atomic, export_report_csv


def _init_temp_db(tmp_path: Path, with_demo_orders: bool = True) -> None:
    config.DB_PATH = tmp_path / "test_e2e.db"
    init_db(config.DB_PATH)
    seed_initial_data(force_demo_orders=with_demo_orders)


def _make_request(cookie_token: str | None = None) -> Request:
    headers = [(b"host", b"testserver")]
    if cookie_token:
        headers.append((b"cookie", f"{config.SESSION_COOKIE_NAME}={cookie_token}".encode("latin-1")))
    return Request({"type": "http", "method": "GET", "path": "/", "headers": headers})


def _login_and_get_cookie(email: str, password: str) -> str:
    resp = Response()
    api_login(LoginRequest(email=email, password=password), resp)
    set_cookie = resp.headers.get("set-cookie", "")
    prefix = f"{config.SESSION_COOKIE_NAME}="
    token = set_cookie.split(prefix, 1)[1].split(";", 1)[0]
    return token


def test_public_qr_order_no_login_and_bundling_stock_restore(tmp_path):
    _init_temp_db(tmp_path, with_demo_orders=False)

    catalog = api_public_catalog()
    assert len(catalog["menus"]) == 7
    assert len(catalog["promos"]) == 1

    cilok = next(m for m in catalog["menus"] if m["sku_code"] == "JJN-001")
    sosis_kocek = next(m for m in catalog["menus"] if m["sku_code"] == "JJN-004")
    promo = catalog["promos"][0]
    cilok_before = cilok["daily_stock"]
    sosis_before = sosis_kocek["daily_stock"]

    order = api_public_create_order(
        PublicOrderRequest(
            customer_name="Nadia",
            table_label="Meja-2",
            order_channel="web_qr",
            payment_method="qris",
            items=[
                OrderItemInput(menu_id=cilok["id"], variant_id=cilok["variants"][0]["id"], qty=1),
                OrderItemInput(promo_id=promo["id"], qty=1),
            ],
        )
    )
    assert order["queue_number"].startswith("A-")
    assert "wa.me" in order["whatsapp_url"]

    q_status = api_public_queue(invoice_code=order["invoice_code"])
    assert q_status["lookup"]["invoice_code"] == order["invoice_code"]

    cat_after = api_public_catalog()
    cilok_after = next(m for m in cat_after["menus"] if m["sku_code"] == "JJN-001")["daily_stock"]
    sosis_after = next(m for m in cat_after["menus"] if m["sku_code"] == "JJN-004")["daily_stock"]
    assert cilok_after == cilok_before - 2
    assert sosis_after == sosis_before - 1

    # Cancel order as cashier -> stock restored
    cashier_token = _login_and_get_cookie("kasir@kedaigenz.id", "kasir123")
    cashier_user = require_roles("owner", "cashier")(_make_request(cashier_token))
    api_pos_update_status(order["id"], OrderStatusUpdateRequest(status="cancelled"), cashier_user)

    cat_restored = api_public_catalog()
    assert next(m for m in cat_restored["menus"] if m["sku_code"] == "JJN-001")["daily_stock"] == cilok_before
    assert next(m for m in cat_restored["menus"] if m["sku_code"] == "JJN-004")["daily_stock"] == sosis_before


def test_concurrent_afternoon_rush_prevents_negative_stock(tmp_path):
    _init_temp_db(tmp_path, with_demo_orders=False)

    conn = get_connection()
    sosis = conn.execute("SELECT id FROM menus WHERE sku_code = 'JJN-003'").fetchone()
    conn.execute("UPDATE menus SET daily_stock = 2 WHERE id = ?", (sosis["id"],))
    conn.close()

    def attempt_buy(idx: int) -> str:
        try:
            create_order_atomic(
                customer_name=f"Buyer-{idx}",
                table_label="Meja-1",
                order_channel="web_qr",
                payment_method="cash",
                items=[OrderItemInput(menu_id=sosis["id"], qty=1)],
            )
            return "ok"
        except HTTPException as exc:
            return f"err:{exc.status_code}"

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(attempt_buy, range(6)))

    assert results.count("ok") == 2
    assert results.count("err:409") == 4

    conn = get_connection()
    remaining = conn.execute("SELECT daily_stock FROM menus WHERE id = ?", (sosis["id"],)).fetchone()[0]
    conn.close()
    assert remaining == 0


def test_rbac_pos_analytics_promos_and_reports(tmp_path):
    _init_temp_db(tmp_path, with_demo_orders=True)

    # Unauthenticated blocked
    with pytest.raises(HTTPException) as exc401:
        require_roles("owner", "cashier")(_make_request(None))
    assert exc401.value.status_code == 401

    # Cashier allowed on POS, blocked on Owner-only analytics
    cashier_token = _login_and_get_cookie("kasir@kedaigenz.id", "kasir123")
    cashier_req = _make_request(cashier_token)
    cashier_user = require_roles("owner", "cashier")(cashier_req)
    assert len(api_pos_list_orders(active_only=False, _user=cashier_user)["orders"]) >= 0

    with pytest.raises(HTTPException) as exc403:
        require_roles("owner")(cashier_req)
    assert exc403.value.status_code == 403

    # POS tap order
    es_teh = next(m for m in api_public_catalog()["menus"] if m["sku_code"] == "MNM-001")
    pos_order = api_pos_create_order(
        PosOrderRequest(
            customer_name="Walk-In",
            payment_method="cash",
            cash_received=10000,
            auto_complete=True,
            items=[OrderItemInput(menu_id=es_teh["id"], qty=2)],
        ),
        cashier_user,
    )
    assert pos_order["status"] == "completed"
    assert pos_order["change_amount"] == 4000

    # Owner analytics (menu and variant granularity)
    owner_token = _login_and_get_cookie("owner@kedaigenz.id", "owner123")
    owner_user = require_roles("owner")(_make_request(owner_token))

    an_menu = api_analytics_run(RunAnalyticsFromDbRequest(k_value=3, granularity="menu"), owner_user)
    assert an_menu["status"] == "success"
    assert len(an_menu["clusters"]) == 7
    assert an_menu["metrics"]["davies_bouldin_index"] >= 0

    an_var = api_analytics_run(RunAnalyticsFromDbRequest(k_value=3, granularity="variant"), owner_user)
    assert an_var["status"] == "success"
    assert len(an_var["clusters"]) > 7
    assert api_analytics_latest(owner_user)["latest_run"] is not None

    # Owner expense & promo creation with HPP safety check
    exp = api_create_expense(
        ExpenseCycleCreateRequest(purchase_date="2026-12-03", description="Belanja harian", total_spend=150000),
        owner_user,
    )
    assert exp["total_spend"] == 150000

    rec = an_menu["bundling_recommendations"][0]
    promo = api_create_promo(
        PromoCreateRequest(
            title=rec["title"],
            promo_type="bundling",
            bundle_price=rec["suggested_bundle_price"],
            start_date="2026-12-01",
            end_date="2026-12-31",
            is_kmeans_suggested=True,
            items=[PromoItemInput(menu_id=mid, qty=1) for mid in rec["menu_ids"]],
        ),
        owner_user,
    )
    assert promo["is_kmeans_suggested"] == 1

    # Financial summary & CSV export
    rep = api_reports_summary(start_date=None, end_date=None, _user=owner_user)
    assert rep["summary"]["total_orders"] > 100
    assert rep["summary"]["gross_profit"] > 0

    csv_text = export_report_csv()
    assert "invoice_code,queue_number" in csv_text

    # Render all HTML pages cleanly
    anon_req = _make_request(None)
    login_resp = page_login(anon_req)
    assert login_resp.status_code == 200
    assert "Login Back-Office" in login_resp.body.decode("utf-8")

    owner_req = _make_request(owner_token)
    assert page_login(owner_req).status_code == 302
    for page_fn in [page_storefront, page_pos, page_board, page_master, page_reports, page_analytics]:
        resp = page_fn(owner_req)
        assert resp.status_code == 200
        assert "Kedai Gen Z" in resp.body.decode("utf-8")
