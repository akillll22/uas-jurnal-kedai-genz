"""Public Front-Office API: Digital Catalog, Smart Bundling Storefront, Quick Order QR (No Login), & Queue Status."""

from __future__ import annotations

import urllib.parse
from fastapi import APIRouter

from app import config
from app.schemas import PublicOrderRequest
from app.services import create_order_atomic, get_public_catalog, get_public_queue_status

router = APIRouter(prefix="/api/public", tags=["Front-Office Public"])


@router.get("/catalog")
def api_public_catalog():
    return get_public_catalog()


@router.post("/orders", status_code=201)
def api_public_create_order(req: PublicOrderRequest):
    order = create_order_atomic(
        customer_name=req.customer_name,
        table_label=req.table_label,
        order_channel=req.order_channel,
        payment_method=req.payment_method,
        items=req.items,
        cash_received=0.0,
        initial_status="pending",
    )

    lines_summary = "\n".join(
        f"- {it['item_name']} x{it['qty']} (Rp{int(it['unit_price'] * it['qty']):,})"
        for it in order["items"]
    )
    wa_text = (
        f"Halo Kedai Gen Z! Saya pesan via Quick Order:\n"
        f"No. Antrean: {order['queue_number']} ({order['invoice_code']})\n"
        f"Nama: {order['customer_name']} | {order['table_label']}\n"
        f"Pesanan:\n{lines_summary}\n"
        f"Total: Rp{int(order['total_revenue']):,} ({order['payment_method'].upper()})"
    )
    order["whatsapp_url"] = (
        f"https://wa.me/{config.WHATSAPP_MERCHANT_NUMBER}?text={urllib.parse.quote(wa_text)}"
    )
    return order


@router.get("/queue")
def api_public_queue(invoice_code: str | None = None):
    return get_public_queue_status(invoice_code=invoice_code)
