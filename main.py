# ── main.py ────────────────────────────────────────────────────────────────
"""
Ollama Auto-Register
Usage: python main.py [--count N]
"""
import argparse
import sys
from pathlib import Path

from config import OUTPUT_FILE
from proxy_loader import load_proxies, pick_proxy
from email_helper import random_local
from register import register_account


def save_account(record: dict):
    line = f"{record['email']}:{record['password']}:{record['apikey']}\n"
    with open(OUTPUT_FILE, "a", encoding="utf-8") as f:
        f.write(line)
    print(f"[✓] Saved → {OUTPUT_FILE}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--count", type=int, default=1, help="Number of accounts to create")
    parser.add_argument("--no-proxy", action="store_true", help="Run without proxy (use real IP)")
    args = parser.parse_args()

    proxies = []
    if not args.no_proxy:
        proxies = load_proxies()
        if not proxies:
            sys.exit("[!] No proxies loaded — check Webshare 100 proxies.txt")

    ok = 0
    fail = 0

    for i in range(args.count):
        print(f"\n{'='*50}")
        print(f" Account {i+1}/{args.count}")
        print(f"{'='*50}")

        email = random_local()
        proxy = pick_proxy(proxies) if proxies else None
        print(f"[*] Email  : {email}")
        if proxy:
            print(f"[*] Proxy  : {proxy['server']}")
        else:
            print(f"[*] Proxy  : none (real IP)")

        result = register_account(email, proxy)
        if result:
            save_account(result)
            ok += 1
        else:
            fail += 1
            print(f"[-] Account {i+1} failed")

    print(f"\n[Done] OK={ok} FAIL={fail}")


if __name__ == "__main__":
    main()
