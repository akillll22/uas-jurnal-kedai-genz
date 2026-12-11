"""Shared HTML layout shell for Front-Office and Back-Office views."""

from __future__ import annotations

import html
from typing import Any


def render_layout(
    title: str,
    body_html: str,
    active_nav: str = "store",
    user: dict[str, Any] | None = None,
    scripts: list[str] | None = None,
) -> str:
    nav_items = [
        ("store", "/", "Etalase & Quick Order"),
    ]
    if user:
        nav_items.extend([
            ("pos", "/pos", "Kasir POS"),
            ("board", "/board", "Antrean Live"),
        ])
        if user["role"] == "owner":
            nav_items.extend([
                ("master", "/master", "Master & Modal"),
                ("reports", "/reports", "Laporan Laba"),
                ("analytics", "/analytics", "Analitik K-Means"),
            ])

    nav_html = "".join(
        f'<a class="nav-link {"active" if active_nav == key else ""}" href="{href}">{label}</a>'
        for key, href, label in nav_items
    )

    if user:
        role_badge = "OWNER" if user["role"] == "owner" else "KASIR"
        auth_html = (
            f'<span style="font-size:0.82rem;color:#cbd5e1;margin-left:0.5rem;">'
            f'{html.escape(user["name"])} ({role_badge})</span>'
            f'<button class="btn btn-sm btn-amber" onclick="logoutUser()">Keluar</button>'
        )
    else:
        auth_html = '<a class="nav-link" href="/login">Login Kasir/Owner</a>'

    script_tags = "".join(f'<script src="{s}"></script>\n' for s in (scripts or []))

    return f"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{html.escape(title)} — Kedai Gen Z</title>
  <link rel="stylesheet" href="/static/css/app.css" />
</head>
<body>
  <header class="topbar">
    <a class="brand" href="/">
      <span class="brand-badge">GEN Z</span>
      <span>Kedai Gen Z • POS & Smart Bundling</span>
    </a>
    <nav class="nav-links">
      {nav_html}
      {auth_html}
    </nav>
  </header>

  <main class="container">
    {body_html}
  </main>

  <div id="toast" class="toast"></div>

  <script>
    function showToast(msg, isError = false) {{
      const el = document.getElementById("toast");
      el.textContent = msg;
      el.style.background = isError ? "#be123c" : "#0f172a";
      el.classList.add("show");
      clearTimeout(window.__toastTimer);
      window.__toastTimer = setTimeout(() => el.classList.remove("show"), 3400);
    }}

    function formatRp(val) {{
      return "Rp" + Number(val || 0).toLocaleString("id-ID");
    }}

    async function logoutUser() {{
      await fetch("/api/auth/logout", {{ method: "POST" }});
      window.location.href = "/login";
    }}
  </script>
  {script_tags}
</body>
</html>"""
