"""HTML Page Routes serving Front-Office and Back-Office interfaces."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.auth import get_current_user
from app.templates.layout import render_layout
from app.templates.views import (
    analytics_view,
    board_view,
    login_view,
    master_view,
    pos_view,
    reports_view,
    storefront_view,
)

router = APIRouter(tags=["Web Pages"])


@router.get("/", response_class=HTMLResponse)
@router.get("/order", response_class=HTMLResponse)
def page_storefront(request: Request, table: str = "Meja-1"):
    user = get_current_user(request)
    return HTMLResponse(
        render_layout(
            "Etalase & Quick Order QR",
            storefront_view(table_label=table),
            active_nav="store",
            user=user,
            scripts=["/static/js/qrcode_gen.js", "/static/js/storefront.js"],
        )
    )


@router.get("/login", response_class=HTMLResponse)
def page_login(request: Request):
    user = get_current_user(request)
    if user:
        return RedirectResponse(url="/pos", status_code=302)
    return HTMLResponse(
        render_layout("Login Back-Office", login_view(), active_nav="login", user=None)
    )


@router.get("/pos", response_class=HTMLResponse)
def page_pos(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    return HTMLResponse(
        render_layout(
            "Kasir POS Cepat",
            pos_view(),
            active_nav="pos",
            user=user,
            scripts=["/static/js/pos.js"],
        )
    )


@router.get("/board", response_class=HTMLResponse)
def page_board(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    return HTMLResponse(
        render_layout(
            "Live Order Board",
            board_view(),
            active_nav="board",
            user=user,
            scripts=["/static/js/board.js"],
        )
    )


@router.get("/master", response_class=HTMLResponse)
def page_master(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    if user["role"] != "owner":
        return RedirectResponse(url="/pos", status_code=302)
    return HTMLResponse(
        render_layout(
            "Master Produk & Siklus Modal",
            master_view(),
            active_nav="master",
            user=user,
            scripts=["/static/js/master.js"],
        )
    )


@router.get("/reports", response_class=HTMLResponse)
def page_reports(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    if user["role"] != "owner":
        return RedirectResponse(url="/pos", status_code=302)
    return HTMLResponse(
        render_layout(
            "Laporan Keuangan & CSV",
            reports_view(),
            active_nav="reports",
            user=user,
            scripts=["/static/js/reports.js"],
        )
    )


@router.get("/analytics", response_class=HTMLResponse)
def page_analytics(request: Request):
    user = get_current_user(request)
    if not user:
        return RedirectResponse(url="/login", status_code=302)
    if user["role"] != "owner":
        return RedirectResponse(url="/pos", status_code=302)
    return HTMLResponse(
        render_layout(
            "Analitik K-Means & Validasi Ilmiah",
            analytics_view(),
            active_nav="analytics",
            user=user,
            scripts=["/static/js/analytics.js"],
        )
    )
