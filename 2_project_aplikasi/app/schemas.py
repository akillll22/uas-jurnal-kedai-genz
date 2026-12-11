"""Pydantic v2 request and response schemas for Operational POS, QR Order, and ML Clustering API."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field, model_validator


# ---------------------------------------------------------------------------
# Auth Schemas
# ---------------------------------------------------------------------------
class LoginRequest(BaseModel):
    email: str = Field(..., min_length=3, max_length=120)
    password: str = Field(..., min_length=3, max_length=120)


# ---------------------------------------------------------------------------
# Order & Checkout Schemas
# ---------------------------------------------------------------------------
class OrderItemInput(BaseModel):
    menu_id: int | None = Field(default=None, gt=0)
    variant_id: int | None = Field(default=None, gt=0)
    promo_id: int | None = Field(default=None, gt=0)
    qty: int = Field(..., gt=0, le=200)

    @model_validator(mode="after")
    def validate_target(self) -> "OrderItemInput":
        if (self.menu_id is None and self.promo_id is None) or (
            self.menu_id is not None and self.promo_id is not None
        ):
            raise ValueError("Setiap item harus mengisi tepat satu antara menu_id atau promo_id.")
        return self


class PublicOrderRequest(BaseModel):
    customer_name: str = Field(..., min_length=1, max_length=100)
    table_label: str | None = Field(default="Takeaway / Meja", max_length=50)
    order_channel: Literal["web_qr", "whatsapp"] = "web_qr"
    payment_method: Literal["cash", "qris"] = "cash"
    items: list[OrderItemInput] = Field(..., min_length=1)


class PosOrderRequest(BaseModel):
    customer_name: str = Field(default="Pelanggan Walk-In", min_length=1, max_length=100)
    order_channel: Literal["pos_kasir", "web_qr", "whatsapp"] = "pos_kasir"
    payment_method: Literal["cash", "qris"] = "cash"
    cash_received: float = Field(default=0, ge=0)
    auto_complete: bool = False
    items: list[OrderItemInput] = Field(..., min_length=1)


class OrderStatusUpdateRequest(BaseModel):
    status: Literal["pending", "processing", "completed", "cancelled"]
    payment_method: Literal["cash", "qris"] | None = None
    cash_received: float | None = Field(default=None, ge=0)


# ---------------------------------------------------------------------------
# Master Data & Expense Cycle Schemas
# ---------------------------------------------------------------------------
class MenuCreateRequest(BaseModel):
    category_id: int = Field(..., gt=0)
    sku_code: str = Field(..., min_length=2, max_length=20)
    name: str = Field(..., min_length=2, max_length=100)
    description: str | None = Field(default="", max_length=500)
    selling_price: float = Field(..., gt=0)
    hpp_cost: float = Field(..., ge=0)
    daily_stock: int = Field(..., ge=0)
    default_daily_stock: int | None = Field(default=None, ge=0)
    is_active: bool = True
    variants: list[str] = Field(default_factory=list)


class MenuUpdateRequest(BaseModel):
    category_id: int | None = Field(default=None, gt=0)
    name: str | None = Field(default=None, min_length=2, max_length=100)
    description: str | None = Field(default=None, max_length=500)
    selling_price: float | None = Field(default=None, gt=0)
    hpp_cost: float | None = Field(default=None, ge=0)
    daily_stock: int | None = Field(default=None, ge=0)
    default_daily_stock: int | None = Field(default=None, ge=0)
    is_active: bool | None = None


class VariantCreateRequest(BaseModel):
    menu_id: int = Field(..., gt=0)
    variant_name: str = Field(..., min_length=1, max_length=80)
    extra_price: float = Field(default=0, ge=0)


class ExpenseCycleCreateRequest(BaseModel):
    purchase_date: str = Field(..., min_length=10, max_length=10)
    description: str = Field(..., min_length=3, max_length=500)
    total_spend: float = Field(..., gt=0)


class PromoItemInput(BaseModel):
    menu_id: int = Field(..., gt=0)
    qty: int = Field(default=1, gt=0, le=20)


class PromoCreateRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=120)
    promo_type: Literal["bundling", "discount", "peak_day"] = "bundling"
    bundle_price: float = Field(..., gt=0)
    start_date: str = Field(..., min_length=10, max_length=10)
    end_date: str = Field(..., min_length=10, max_length=10)
    is_kmeans_suggested: bool = False
    is_active: bool = True
    items: list[PromoItemInput] = Field(..., min_length=1)


# ---------------------------------------------------------------------------
# Python K-Means Clustering API Schemas (Contract with HTTP 422 validation)
# ---------------------------------------------------------------------------
class ClusterPeriod(BaseModel):
    start: str = Field(..., min_length=10, max_length=10)
    end: str = Field(..., min_length=10, max_length=10)


class ClusterItemInput(BaseModel):
    menu_id: int = Field(..., gt=0)
    variant_id: int | None = Field(default=None, gt=0)
    name: str = Field(..., min_length=1, max_length=120)
    total_qty_sold: int = Field(..., ge=0)
    trx_frequency: int = Field(..., ge=0)
    margin_ratio: float = Field(..., ge=-100.0, le=100.0)
    selling_price: float = Field(..., gt=0)
    hpp_cost: float = Field(..., ge=0)


class CoOccurrenceInput(BaseModel):
    menu_a: int = Field(..., gt=0)
    menu_b: int = Field(..., gt=0)
    pair_count: int = Field(..., ge=0)


class ClusterAnalyzeRequest(BaseModel):
    k: int = Field(default=3, ge=2, le=6)
    granularity: Literal["menu", "variant"] = "menu"
    period: ClusterPeriod
    items: list[ClusterItemInput] = Field(default_factory=list)
    co_occurrences: list[CoOccurrenceInput] = Field(default_factory=list)


class RunAnalyticsFromDbRequest(BaseModel):
    period_start: str | None = None
    period_end: str | None = None
    k_value: int = Field(default=3, ge=2, le=5)
    granularity: Literal["menu", "variant"] = "menu"
