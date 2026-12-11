"""Database seeder with Kedai Gen Z master catalog, Back-Office users, expense cycles, and 30-day orders."""

from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.auth import hash_password
from app.database import atomic_transaction, get_connection


def seed_initial_data(force_demo_orders: bool = True) -> None:
    """Populate initial catalog, Back-Office accounts, expense cycles, and 30-day sample orders if DB is empty."""
    conn = get_connection()
    try:
        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if user_count > 0:
            return

        with atomic_transaction(conn):
            # 1. Users (Back-Office RBAC)
            users = [
                ("Owner Kedai Gen Z", "owner@kedaigenz.id", hash_password("owner123"), "owner"),
                ("Kasir Sore Kedai", "kasir@kedaigenz.id", hash_password("kasir123"), "cashier"),
            ]
            conn.executemany(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, ?)",
                users,
            )

            # 2. Categories
            categories = [
                ("Jajanan", "jajanan"),
                ("Minuman", "minuman"),
                ("Paket Hemat", "paket-hemat"),
            ]
            conn.executemany(
                "INSERT INTO categories (name, slug) VALUES (?, ?)",
                categories,
            )
            cat_rows = {
                row["slug"]: row["id"]
                for row in conn.execute("SELECT id, slug FROM categories").fetchall()
            }

            # 3. Menus (7 core items matching Blueprint Kedai Gen Z)
            menus_data = [
                (
                    cat_rows["jajanan"],
                    "JJN-001",
                    "Cilok",
                    "Cilok kenyal gurih dengan bumbu kacang atau saos kocek pedas.",
                    "/static/img/cilok.svg",
                    5000,
                    2750,
                    50,
                    50,
                    "Best Seller",
                    1,
                ),
                (
                    cat_rows["jajanan"],
                    "JJN-002",
                    "Pentol Kocek/Jigor",
                    "Pentol dan tahu goreng dengan racikan cabai segar khas sore hari.",
                    "/static/img/pentol.svg",
                    5000,
                    3000,
                    25,
                    25,
                    "Best Seller",
                    1,
                ),
                (
                    cat_rows["jajanan"],
                    "JJN-003",
                    "Sosis Jontor",
                    "Sosis goreng tepung berlumur sambal jontor ekstra nampol.",
                    "/static/img/sosis_jontor.svg",
                    5000,
                    3250,
                    15,
                    15,
                    "Slow-Moving",
                    1,
                ),
                (
                    cat_rows["jajanan"],
                    "JJN-004",
                    "Sosis Kocek",
                    "Potongan sosis Okey/Bintang digoreng renyah dan dikocok bumbu pedas.",
                    "/static/img/sosis_kocek.svg",
                    5000,
                    3250,
                    15,
                    15,
                    "Slow-Moving",
                    1,
                ),
                (
                    cat_rows["minuman"],
                    "MNM-001",
                    "Es Teh",
                    "Es teh manis segar pelepas dahaga pendamping jajanan pedas.",
                    "/static/img/es_teh.svg",
                    3000,
                    1200,
                    60,
                    60,
                    "Best Seller",
                    1,
                ),
                (
                    cat_rows["minuman"],
                    "MNM-002",
                    "Pop Ice",
                    "Minuman es blender aneka rasa favorit remaja Gen Z.",
                    "/static/img/pop_ice.svg",
                    4000,
                    2100,
                    40,
                    40,
                    "Pendamping Stabil",
                    1,
                ),
                (
                    cat_rows["minuman"],
                    "MNM-003",
                    "Top Ice",
                    "Es seduh dingin ekonomis aneka rasa manis.",
                    "/static/img/top_ice.svg",
                    3000,
                    1800,
                    30,
                    30,
                    "Slow-Moving",
                    1,
                ),
            ]
            conn.executemany(
                """
                INSERT INTO menus (
                    category_id, sku_code, name, description, image_path,
                    selling_price, hpp_cost, daily_stock, default_daily_stock, current_cluster, is_active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                menus_data,
            )

            menu_ids = {
                row["sku_code"]: row["id"]
                for row in conn.execute("SELECT id, sku_code FROM menus").fetchall()
            }

            # 4. Menu Variants
            variants_by_sku = {
                "JJN-001": [("Original Kacang", 0), ("Pedas Sedang", 0), ("Super Pedas", 0)],
                "JJN-002": [("Original", 0), ("Kocek Pedas", 0), ("Jigor Level Max", 500)],
                "JJN-003": [("Level 1", 0), ("Level 3 Jontor", 0)],
                "JJN-004": [("Pedas Gurih", 0), ("Balado Manis", 0)],
                "MNM-001": [("Manis Dingin", 0), ("Tawar", 0)],
                "MNM-002": [("Cokelat", 0), ("Taro", 0), ("Vanilla Blue", 0), ("Strawberry", 0)],
                "MNM-003": [("Jeruk", 0), ("Cokelat", 0), ("Anggur", 0)],
            }
            for sku, vlist in variants_by_sku.items():
                mid = menu_ids[sku]
                for vname, extra in vlist:
                    conn.execute(
                        "INSERT INTO menu_variants (menu_id, variant_name, extra_price) VALUES (?, ?, ?)",
                        (mid, vname, extra),
                    )

            # 5. Expense Cycles (Rp100.000 - Rp200.000)
            today = datetime.now().date()
            expenses = [
                (
                    (today - timedelta(days=14)).isoformat(),
                    "Belanja bahan adonan: tepung kanji, terigu, bawang putih, daun bawang, cabai, cup & styrofoam",
                    165000,
                ),
                (
                    (today - timedelta(days=7)).isoformat(),
                    "Restock sosis (Sosis Go, Okey, Tempura, Bintang), Pop Ice, Top Ice, gula & teh",
                    185000,
                ),
                (
                    (today - timedelta(days=1)).isoformat(),
                    "Siklus belanja rutin sore: tepung kanji, cabai rawit, gubis, minyak goreng, kemasan cup",
                    142000,
                ),
            ]
            conn.executemany(
                "INSERT INTO expense_cycles (purchase_date, description, total_spend) VALUES (?, ?, ?)",
                expenses,
            )

            # 6. Initial Smart Bundling Promo
            start_str = (today - timedelta(days=7)).isoformat()
            end_str = (today + timedelta(days=30)).isoformat()
            cur = conn.execute(
                """
                INSERT INTO promos (title, promo_type, bundle_price, start_date, end_date, is_kmeans_suggested, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                ("Paket Sore Kenyang: Cilok + Sosis Kocek", "bundling", 8500, start_str, end_str, 1, 1),
            )
            promo_id = cur.lastrowid
            conn.execute(
                "INSERT INTO promo_items (promo_id, menu_id, qty) VALUES (?, ?, 1)",
                (promo_id, menu_ids["JJN-001"]),
            )
            conn.execute(
                "INSERT INTO promo_items (promo_id, menu_id, qty) VALUES (?, ?, 1)",
                (promo_id, menu_ids["JJN-004"]),
            )

            # 7. Historical 30-day realistic orders for K-Means Clustering
            if force_demo_orders:
                _seed_historical_orders(conn, today)
    finally:
        conn.close()


def _seed_historical_orders(conn, today) -> None:
    """Generate 30 days of historical completed orders matching Kedai Gen Z demand patterns."""
    rng = random.Random(2026)
    menu_rows = conn.execute(
        "SELECT id, sku_code, name, selling_price, hpp_cost FROM menus"
    ).fetchall()
    menus_by_sku = {r["sku_code"]: dict(r) for r in menu_rows}

    variants_by_menu: dict[int, list[dict]] = {}
    for v in conn.execute("SELECT id, menu_id, variant_name, extra_price FROM menu_variants").fetchall():
        variants_by_menu.setdefault(v["menu_id"], []).append(dict(v))

    customers = [
        "Raka", "Salsa", "Dimas", "Nadia", "Bima", "Putri", "Fajar", "Ayu", "Reza", "Tari",
        "Bagas", "Lia", "Kevin", "Citra", "Ilham", "Zahra", "Pelanggan Walk-In",
    ]

    for day_offset in range(30, 0, -1):
        day_date = today - timedelta(days=day_offset)
        is_thursday_night = day_date.weekday() == 3  # Malam Jumat peak day
        base_trx_count = rng.randint(24, 30) if is_thursday_night else rng.randint(17, 23)

        for seq in range(1, base_trx_count + 1):
            hour = rng.randint(15, 21)
            minute = rng.randint(0, 59)
            created_at = f"{day_date.isoformat()} {hour:02d}:{minute:02d}:00"
            inv_code = f"INV-{day_date.strftime('%Y%m%d')}-{seq:03d}"
            q_num = f"A-{seq:03d}"
            channel = rng.choices(["web_qr", "pos_kasir", "whatsapp"], weights=[45, 45, 10])[0]
            payment = rng.choices(["cash", "qris"], weights=[55, 45])[0]
            cust_name = rng.choice(customers)

            # Build realistic basket
            basket: list[tuple[str, int]] = []
            # Cilok ~45-50 porsi/hari
            if rng.random() < 0.72:
                basket.append(("JJN-001", rng.choices([1, 2, 3], weights=[40, 40, 20])[0]))
            # Pentol Kocek/Jigor ~10-14 porsi biasa, 15-20 porsi Malam Jumat
            pentol_prob = 0.58 if is_thursday_night else 0.42
            if rng.random() < pentol_prob:
                basket.append(("JJN-002", rng.choices([1, 2], weights=[70, 30])[0]))
            # Es Teh ~30-40 porsi/hari
            if rng.random() < 0.62:
                basket.append(("MNM-001", rng.choices([1, 2], weights=[60, 40])[0]))
            # Pop Ice ~12-16 porsi/hari
            if rng.random() < 0.36:
                basket.append(("MNM-002", 1))
            # Top Ice ~4-6 porsi/hari
            if rng.random() < 0.14:
                basket.append(("MNM-003", 1))
            # Sosis Jontor ~2-4 porsi/hari
            if rng.random() < 0.11:
                basket.append(("JJN-003", 1))
            # Sosis Kocek ~2-4 porsi/hari (often paired with Cilok for co-occurrence)
            if rng.random() < 0.12:
                basket.append(("JJN-004", 1))

            if not basket:
                basket.append(("JJN-001", 1))

            total_rev = 0.0
            total_hpp = 0.0
            prepared_items = []

            for sku, qty in basket:
                m = menus_by_sku[sku]
                vlist = variants_by_menu.get(m["id"], [])
                chosen_var = rng.choice(vlist) if vlist else None
                u_price = m["selling_price"] + (chosen_var["extra_price"] if chosen_var else 0)
                u_hpp = m["hpp_cost"]
                total_rev += u_price * qty
                total_hpp += u_hpp * qty
                label = f"{m['name']} ({chosen_var['variant_name']})" if chosen_var else m["name"]
                prepared_items.append((m["id"], chosen_var["id"] if chosen_var else None, label, qty, u_price, u_hpp))

            cur = conn.execute(
                """
                INSERT INTO orders (
                    invoice_code, queue_number, customer_name, table_label, order_channel,
                    status, payment_method, cash_received, change_amount, total_revenue, total_hpp, created_at
                ) VALUES (?, ?, ?, ?, ?, 'completed', ?, ?, 0, ?, ?, ?)
                """,
                (
                    inv_code,
                    q_num,
                    cust_name,
                    "Meja QR" if channel == "web_qr" else "Kasir",
                    channel,
                    payment,
                    total_rev,
                    total_rev,
                    total_hpp,
                    created_at,
                ),
            )
            order_id = cur.lastrowid
            for mid, vid, label, qty, u_price, u_hpp in prepared_items:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, menu_id, variant_id, promo_id, item_name, qty, unit_price, unit_hpp
                    ) VALUES (?, ?, ?, NULL, ?, ?, ?, ?)
                    """,
                    (order_id, mid, vid, label, qty, u_price, u_hpp),
                )
