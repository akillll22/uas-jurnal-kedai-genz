"""Unit and Equivalence Partitioning tests for K-Means Clustering & Smart Bundling API."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.routers.ml_api import api_cluster_direct, api_health
from app.schemas import ClusterAnalyzeRequest


def test_health_endpoint():
    res = api_health()
    assert res["status"] == "ok"


def test_cluster_valid_7_items_and_bundling_safety():
    payload = ClusterAnalyzeRequest.model_validate(
        {
            "k": 3,
            "granularity": "menu",
            "period": {"start": "2026-11-01", "end": "2026-11-30"},
            "items": [
                {"menu_id": 1, "name": "Cilok", "total_qty_sold": 1420, "trx_frequency": 610, "margin_ratio": 45.0, "selling_price": 5000, "hpp_cost": 2750},
                {"menu_id": 2, "name": "Pentol Kocek/Jigor", "total_qty_sold": 410, "trx_frequency": 295, "margin_ratio": 40.0, "selling_price": 5000, "hpp_cost": 3000},
                {"menu_id": 3, "name": "Sosis Jontor", "total_qty_sold": 75, "trx_frequency": 58, "margin_ratio": 35.0, "selling_price": 5000, "hpp_cost": 3250},
                {"menu_id": 4, "name": "Sosis Kocek", "total_qty_sold": 85, "trx_frequency": 62, "margin_ratio": 35.0, "selling_price": 5000, "hpp_cost": 3250},
                {"menu_id": 5, "name": "Es Teh", "total_qty_sold": 980, "trx_frequency": 520, "margin_ratio": 60.0, "selling_price": 3000, "hpp_cost": 1200},
                {"menu_id": 6, "name": "Pop Ice", "total_qty_sold": 390, "trx_frequency": 270, "margin_ratio": 47.5, "selling_price": 4000, "hpp_cost": 2100},
                {"menu_id": 7, "name": "Top Ice", "total_qty_sold": 110, "trx_frequency": 88, "margin_ratio": 40.0, "selling_price": 3000, "hpp_cost": 1800},
            ],
            "co_occurrences": [
                {"menu_a": 1, "menu_b": 4, "pair_count": 25},
                {"menu_a": 1, "menu_b": 3, "pair_count": 8},
            ],
        }
    )

    data = api_cluster_direct(payload)
    assert data["status"] == "success"
    assert data["metrics"]["k_value"] == 3
    assert -1.0 <= data["metrics"]["silhouette_score"] <= 1.0
    assert data["metrics"]["davies_bouldin_index"] >= 0.0
    assert len(data["metrics"]["elbow_curve"]) >= 2
    assert len(data["metrics"]["centroids_history"]) >= 2

    labels = {c["name"]: c["cluster_label"] for c in data["clusters"]}
    assert labels["Cilok"] == "Best Seller"
    assert labels["Sosis Kocek"] == "Slow-Moving"

    recs = data["bundling_recommendations"]
    assert len(recs) >= 1
    for rec in recs:
        assert rec["suggested_bundle_price"] > rec["total_hpp"]
        assert rec["estimated_profit"] > 0
    assert recs[0]["co_occurrence_count"] == 25


def test_cluster_empty_dataset_graceful_handling():
    payload = ClusterAnalyzeRequest.model_validate(
        {
            "k": 3,
            "period": {"start": "2026-11-01", "end": "2026-11-30"},
            "items": [],
        }
    )
    data = api_cluster_direct(payload)
    assert data["status"] == "insufficient_data"
    assert data["clusters"] == []


def test_cluster_fewer_items_than_k():
    payload = ClusterAnalyzeRequest.model_validate(
        {
            "k": 3,
            "period": {"start": "2026-11-01", "end": "2026-11-30"},
            "items": [
                {"menu_id": 1, "name": "Cilok", "total_qty_sold": 100, "trx_frequency": 50, "margin_ratio": 45.0, "selling_price": 5000, "hpp_cost": 2750},
                {"menu_id": 2, "name": "Es Teh", "total_qty_sold": 80, "trx_frequency": 40, "margin_ratio": 60.0, "selling_price": 3000, "hpp_cost": 1200},
            ],
        }
    )
    data = api_cluster_direct(payload)
    assert data["status"] == "insufficient_data"


def test_cluster_pydantic_422_validation():
    with pytest.raises(ValidationError):
        ClusterAnalyzeRequest.model_validate(
            {
                "k": 1,
                "period": {"start": "2026-11-01", "end": "2026-11-30"},
                "items": [
                    {"menu_id": 1, "name": "Cilok", "total_qty_sold": -5, "trx_frequency": 10, "margin_ratio": 45.0, "selling_price": -100, "hpp_cost": 2750},
                ],
            }
        )
