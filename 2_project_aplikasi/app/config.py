"""Application configuration settings."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = BASE_DIR / "static"

DB_PATH = Path(os.environ.get("KEDAI_DB_PATH", str(DATA_DIR / "kedai_genz.db")))
SECRET_KEY = os.environ.get("KEDAI_SECRET_KEY", "kedai-genz-secret-key-2026-dev")
SESSION_COOKIE_NAME = "kedai_session"
SESSION_MAX_AGE_SECONDS = 60 * 60 * 12  # 12 hours
WHATSAPP_MERCHANT_NUMBER = os.environ.get("KEDAI_WA_NUMBER", "6281234567890")
