"""SQLite database connection, schema initialization, and atomic transaction helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app import config


SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK(role IN ('owner', 'cashier')),
    is_active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    slug TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS menus (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER NOT NULL,
    sku_code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    description TEXT,
    image_path TEXT,
    selling_price REAL NOT NULL CHECK(selling_price >= 0),
    hpp_cost REAL NOT NULL CHECK(hpp_cost >= 0),
    daily_stock INTEGER NOT NULL DEFAULT 0 CHECK(daily_stock >= 0),
    default_daily_stock INTEGER NOT NULL DEFAULT 0 CHECK(default_daily_stock >= 0),
    current_cluster TEXT,
    is_active INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS menu_variants (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    menu_id INTEGER NOT NULL,
    variant_name TEXT NOT NULL,
    extra_price REAL NOT NULL DEFAULT 0 CHECK(extra_price >= 0),
    FOREIGN KEY (menu_id) REFERENCES menus(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS expense_cycles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    purchase_date TEXT NOT NULL,
    description TEXT NOT NULL,
    total_spend REAL NOT NULL CHECK(total_spend >= 0)
);

CREATE TABLE IF NOT EXISTS promos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    promo_type TEXT NOT NULL CHECK(promo_type IN ('bundling', 'discount', 'peak_day')),
    bundle_price REAL NOT NULL CHECK(bundle_price >= 0),
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    is_kmeans_suggested INTEGER NOT NULL DEFAULT 0,
    is_active INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS promo_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    promo_id INTEGER NOT NULL,
    menu_id INTEGER NOT NULL,
    qty INTEGER NOT NULL DEFAULT 1 CHECK(qty > 0),
    FOREIGN KEY (promo_id) REFERENCES promos(id) ON DELETE CASCADE,
    FOREIGN KEY (menu_id) REFERENCES menus(id) ON DELETE RESTRICT
);

CREATE TABLE IF NOT EXISTS orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    invoice_code TEXT NOT NULL UNIQUE,
    queue_number TEXT NOT NULL,
    customer_name TEXT NOT NULL,
    table_label TEXT,
    order_channel TEXT NOT NULL CHECK(order_channel IN ('web_qr', 'pos_kasir', 'whatsapp')),
    status TEXT NOT NULL CHECK(status IN ('pending', 'processing', 'completed', 'cancelled')),
    payment_method TEXT NOT NULL CHECK(payment_method IN ('cash', 'qris')),
    cash_received REAL NOT NULL DEFAULT 0,
    change_amount REAL NOT NULL DEFAULT 0,
    total_revenue REAL NOT NULL CHECK(total_revenue >= 0),
    total_hpp REAL NOT NULL CHECK(total_hpp >= 0),
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL,
    menu_id INTEGER,
    variant_id INTEGER,
    promo_id INTEGER,
    item_name TEXT NOT NULL,
    qty INTEGER NOT NULL CHECK(qty > 0),
    unit_price REAL NOT NULL CHECK(unit_price >= 0),
    unit_hpp REAL NOT NULL CHECK(unit_hpp >= 0),
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (menu_id) REFERENCES menus(id) ON DELETE SET NULL,
    FOREIGN KEY (variant_id) REFERENCES menu_variants(id) ON DELETE SET NULL,
    FOREIGN KEY (promo_id) REFERENCES promos(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS kmeans_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_date TEXT NOT NULL,
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    k_value INTEGER NOT NULL DEFAULT 3,
    granularity_level TEXT NOT NULL DEFAULT 'menu' CHECK(granularity_level IN ('menu', 'variant')),
    silhouette_score REAL,
    davies_bouldin_index REAL,
    inertia_sse REAL,
    elbow_curve_json TEXT,
    centroids_json TEXT
);

CREATE TABLE IF NOT EXISTS kmeans_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL,
    menu_id INTEGER NOT NULL,
    variant_id INTEGER,
    item_label TEXT NOT NULL,
    total_qty_sold INTEGER NOT NULL,
    trx_frequency INTEGER NOT NULL,
    margin_ratio REAL NOT NULL,
    cluster_index INTEGER NOT NULL,
    cluster_label TEXT NOT NULL,
    promo_recommendation TEXT,
    FOREIGN KEY (run_id) REFERENCES kmeans_runs(id) ON DELETE CASCADE,
    FOREIGN KEY (menu_id) REFERENCES menus(id) ON DELETE CASCADE,
    FOREIGN KEY (variant_id) REFERENCES menu_variants(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at);
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);
CREATE INDEX IF NOT EXISTS idx_order_items_menu_id ON order_items(menu_id);
"""


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Create a configured SQLite connection with row dictionary access and WAL mode."""
    target = Path(db_path) if db_path is not None else Path(config.DB_PATH)
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA busy_timeout = 10000;")
    return conn


@contextmanager
def atomic_transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Execute SQL statements inside an immediate write lock transaction."""
    conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        conn.execute("ROLLBACK;")
        raise


def init_db(db_path: Path | None = None) -> None:
    """Initialize all 11 relational tables and indices."""
    conn = get_connection(db_path)
    try:
        conn.executescript(SCHEMA_SQL)
    finally:
        conn.close()
