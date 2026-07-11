# ── proxy_loader.py ────────────────────────────────────────────────────────
import random
from config import PROXY_FILE

def load_proxies() -> list[dict]:
    proxies = []
    with open(PROXY_FILE, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            parts = line.split(":")
            if len(parts) != 4:
                continue
            ip, port, user, pw = parts
            proxies.append({
                "server": f"http://{ip}:{port}",
                "username": user,
                "password": pw,
            })
    return proxies

def pick_proxy(proxies: list[dict]) -> dict:
    return random.choice(proxies)
