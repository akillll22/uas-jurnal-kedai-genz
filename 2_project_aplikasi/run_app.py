"""One-click launcher: starts Uvicorn if not already running and opens Chrome/default browser."""

from __future__ import annotations

import threading
import time
import urllib.request
import webbrowser

import uvicorn

HOST = "127.0.0.1"
PORT = 8000
URL = f"http://{HOST}:{PORT}/"
HEALTH_URL = f"http://{HOST}:{PORT}/health"


def _is_server_up() -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=1.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def _open_browser_when_ready() -> None:
    for _ in range(30):
        if _is_server_up():
            webbrowser.open(URL)
            return
        time.sleep(0.25)


def main() -> None:
    if _is_server_up():
        print(f"Server sudah aktif di {URL}. Membuka browser...")
        webbrowser.open(URL)
        return

    print(f"Menyalakan server Kedai Gen Z di {URL} ...")
    print("Browser akan terbuka otomatis. Tekan Ctrl+C atau tutup jendela ini untuk mematikan server.")
    threading.Thread(target=_open_browser_when_ready, daemon=True).start()
    uvicorn.run("main:app", host=HOST, port=PORT, log_level="info")


if __name__ == "__main__":
    main()
