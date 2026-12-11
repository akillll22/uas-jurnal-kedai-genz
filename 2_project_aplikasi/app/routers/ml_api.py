"""ML Clustering REST API (/api/cluster, /health) & Back-Office Analytics Triggers."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.auth import require_roles
from app.ml_engine import run_clustering_analysis
from app.schemas import ClusterAnalyzeRequest, RunAnalyticsFromDbRequest
from app.services import aggregate_and_run_clustering, get_latest_clustering_run

router = APIRouter(tags=["K-Means Clustering & Analytics"])


@router.get("/health")
def api_health():
    return {"status": "ok", "service": "kedai-genz-integrated-app"}


@router.post("/api/cluster")
def api_cluster_direct(payload: ClusterAnalyzeRequest):
    """Direct K-Means Clustering JSON REST endpoint (Pydantic v2 validated -> HTTP 422 on invalid input)."""
    return run_clustering_analysis(payload)


@router.post("/api/analytics/run")
def api_analytics_run(
    req: RunAnalyticsFromDbRequest,
    _user=Depends(require_roles("owner")),
):
    return aggregate_and_run_clustering(
        period_start=req.period_start,
        period_end=req.period_end,
        k_value=req.k_value,
        granularity=req.granularity,
    )


@router.get("/api/analytics/latest")
def api_analytics_latest(_user=Depends(require_roles("owner"))):
    latest = get_latest_clustering_run()
    return {"latest_run": latest}
