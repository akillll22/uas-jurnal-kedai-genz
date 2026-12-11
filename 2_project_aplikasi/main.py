"""FastAPI application entrypoint for Kedai Gen Z Operational & Smart Bundling System."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import config
from app.database import init_db
from app.routers import ml_api, pages, pos_api, public_api
from app.seed import seed_initial_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    seed_initial_data(force_demo_orders=True)
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="Kedai Gen Z — Integrated POS, QR Order & K-Means Smart Bundling",
        version="1.0.0",
        lifespan=lifespan,
    )
    config.STATIC_DIR.mkdir(parents=True, exist_ok=True)
    app.mount("/static", StaticFiles(directory=str(config.STATIC_DIR)), name="static")

    app.include_router(pages.router)
    app.include_router(public_api.router)
    app.include_router(pos_api.router)
    app.include_router(ml_api.router)
    return app


app = create_app()
