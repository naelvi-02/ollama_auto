# ── register.py ────────────────────────────────────────────────────────────
"""
Registers one Ollama account and returns the API key.
Uses CloakBrowser (stealth Playwright) with a given proxy.
"""
import time
import random
import string

from cloakbrowser import launch
from config import SIGNUP_URL, OLLAMA_KEYS_URL, HEADLESS
from email_helper import wait_for_verify_link


def _random_password(length: int = 16) -> str:
    chars = string.ascii_letters + string.digits + "!@#$%"
    return "".join(random.choices(chars, k=length))


def _human_type(page, selector: str, text: str):
    """Type with slight random delay between keystrokes."""
    el = page.locator(selector)
    el.click()
    for ch in text:
        el.type(ch, delay=random.randint(40, 120))


def _solve_turnstile_2captcha(page_url: str) -> str | None:
    """Submit Turnstile to 2captcha, poll for token. Returns token string or None."""
    import httpx, time as _t
    from config import CAPTCHA_API_KEY, TURNSTILE_SITEKEY

    # 1. Submit task
    resp = httpx.post("https://api.2captcha.com/createTask", json={
        "clientKey": CAPTCHA_API_KEY,
        "task": {
            "type": "TurnstileTaskProxyless",
            "websiteURL": page_url,
            "websiteKey": TURNSTILE_SITEKEY,
        }
    }, timeout=30)
    data = resp.json()
    if data.get("errorId"):
        print(f"[2cap] Submit error: {data}")
        return None
    task_id = data["taskId"]
    print(f"[2cap] Task submitted: {task_id}")

    # 2. Poll for result (up to 120s)
    for _ in range(24):
        _t.sleep(5)
        res = httpx.post("https://api.2captcha.com/getTaskResult", json={
            "clientKey": CAPTCHA_API_KEY,
            "taskId": task_id,
        }, timeout=30).json()
        if res.get("status") == "ready":
            token = res["solution"]["token"]
            print(f"[2cap] Token received: {token[:30]}...")
            return token
        print(f"[2cap] Still processing... ({res.get('status')})")

    print("[2cap] Timeout waiting for token")
    return None


def _wait_turnstile(page, timeout_ms: int = 20_000) -> bool:
    """
    Solve Cloudflare Turnstile via 2captcha, inject token into page.
    Falls back to JS click if 2captcha fails.
    """
    import time as _time
    deadline = _time.time() + timeout_ms / 1000

    # Quick check: is there a Turnstile frame?
    _time.sleep(1)
    cf_frames = [f for f in page.frames if "challenges.cloudflare.com" in f.url]
    if not cf_frames:
        return False

    print(f"[dbg] Turnstile detected — solving via 2captcha")
    token = _solve_turnstile_2captcha(page.url)

    if token:
        injected = page.evaluate(f"""() => {{
            const token = '{token}';
            let called = [];

            // PRIMARY: call the exact callback Clerk passed to turnstile.render()
            if (typeof window.__turnstile_cb === 'function') {{
                window.__turnstile_cb(token);
                called.push('__turnstile_cb');
            }}

            // SECONDARY: scan window for any cf_ or turnstile callbacks
            for (const key of Object.keys(window)) {{
                if (key === '__turnstile_cb') continue;
                if (typeof window[key] === 'function' && (
                    key.includes('turnstile') || key.includes('cf_') || key.startsWith('__clerk')
                )) {{
                    try {{ window[key](token); called.push(key); }} catch(e) {{}}
                }}
            }}

            // TERTIARY: hidden inputs
            document.querySelectorAll('input[type="hidden"]').forEach(el => {{
                el.value = token;
                el.dispatchEvent(new Event('change', {{bubbles:true}}));
                called.push('hidden:' + el.name);
            }});

            window.__clerk_cf_turnstile_token = token;
            return called.join(', ') || 'none';
        }}""")
        print(f"[2cap] Injection result: {injected}")

        # Re-submit the form after token injection
        _time.sleep(2)
        try:
            btn = page.locator('button[type="submit"]').first
            btn.wait_for(state="visible", timeout=3_000)
            btn.click()
            print("[2cap] Re-clicked submit")
        except Exception:
            pass

        _time.sleep(3)
        return True



    # Fallback: try JS click anyway
    print("[dbg] 2captcha failed, trying JS click fallback")
    try:
        cf_frames[0].evaluate("""() => {
            const el = document.querySelector('input[type="checkbox"]')
                || document.querySelector('label') || document.body;
            el.click();
        }""")
        _time.sleep(3)
        return True
    except Exception:
        return False






def register_account(email: str, proxy: dict) -> dict | None:
    """
    Full flow: signup → email verify → generate API key.
    Returns {"email": ..., "password": ..., "apikey": ...} or None on failure.
    """
    password = _random_password()

    # Randomize fingerprint per account
    _timezones = ["Asia/Jakarta", "Asia/Singapore", "Asia/Kuala_Lumpur",
                  "America/New_York", "Europe/London", "Asia/Tokyo"]
    _locales   = ["id-ID", "en-US", "en-GB", "ms-MY", "en-SG"]
    tz     = random.choice(_timezones)
    locale = random.choice(_locales)

    browser = launch(
        headless=HEADLESS,
        humanize=True,
        timezone=tz,
        locale=locale,
        **({"proxy": proxy} if proxy else {}),
    )

    try:
        page = browser.new_page()
        page.set_default_timeout(30_000)


        # ── 1. Get fresh signup URL ───────────────────────────────────────
        print(f"[+] Getting fresh session from ollama.com...")
        page.goto("https://ollama.com/signin", wait_until="domcontentloaded", timeout=60_000)
        time.sleep(3)
        current_url = page.url
        print(f"[dbg] Redirected to: {current_url}")

        # Swap /sign-in path (or /) to /sign-up to get the signup form
        if "signin.ollama.com" in current_url:
            signup_url = current_url.replace(
                "signin.ollama.com/?", "signin.ollama.com/sign-up?"
            ).replace(
                "signin.ollama.com/sign-in?", "signin.ollama.com/sign-up?"
            )
            if signup_url == current_url:
                # Path didn't change, just append /sign-up manually
                from urllib.parse import urlparse, urlunparse, parse_qs, urlencode
                parsed = urlparse(current_url)
                signup_url = urlunparse(parsed._replace(path="/sign-up"))
        else:
            signup_url = "https://signin.ollama.com/sign-up"

        print(f"[dbg] Navigating to signup: {signup_url[:80]}")
        page.goto(signup_url, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(3)
        page.screenshot(path="debug_01b_signup_page.png")
        print(f"[dbg] Signup page URL: {page.url}")

        # ── 2. Wait for email input ──────────────────────────────────────

        # ── 3. Fill email field ─────────────────────────────────────────
        email_input = page.locator('input[name="emailAddress"], input[type="email"]').first
        email_input.wait_for(state="visible", timeout=15_000)
        print(f"[dbg] Email input found, filling...")
        email_input.click(click_count=3)   # select all existing text
        email_input.fill(email)            # fill replaces selection cleanly
        time.sleep(0.5)
        page.screenshot(path="debug_02_email_filled.png")

        # ── 4. Click Continue ───────────────────────────────────────────
        continue_btn = page.locator('button[type="submit"]').first
        continue_btn.click()
        time.sleep(3)
        print(f"[dbg] URL after first submit: {page.url}")
        # dump frames for debugging
        for f in page.frames:
            if f.url and f.url != "about:blank":
                print(f"[dbg] frame: {f.url[:80]}")
        page.screenshot(path="debug_03_after_submit.png")

        # ── 5. Handle post-submit state ──────────────────────────────────
        # Close any popup that opened (Google OAuth popup, etc.)
        try:
            page.keyboard.press("Escape")
            time.sleep(1)
        except Exception:
            pass

        # If we're on the Turnstile challenge page, click it via JS
        if _wait_turnstile(page, timeout_ms=15_000):
            print("[dbg] Turnstile (post-submit) clicked")
            page.screenshot(path="debug_03b_turnstile2_passed.png")
            time.sleep(3)
            print(f"[dbg] URL after turnstile: {page.url}")

        # ── 6. Fill password (Clerk redirects to /sign-up/password) ────────
        pw_input = page.locator('input[name="password"], input[type="password"]').first
        try:
            pw_input.wait_for(state="visible", timeout=20_000)
            print(f"[dbg] Password field visible at: {page.url}")
            pw_input.fill(password)
            time.sleep(0.5)
            confirm = page.locator('input[name="confirmPassword"]')
            if confirm.count() > 0:
                confirm.fill(password)
            page.screenshot(path="debug_05_password_filled.png")
            page.locator('button[type="submit"]').first.click()
            time.sleep(4)
            print(f"[dbg] URL after password submit: {page.url}")
            page.screenshot(path="debug_06_after_password.png")
        except Exception:
            pass  # magic-link flow — no password step

        # ── 7. Check for OTP field ──────────────────────────────────────
        otp_input = page.locator('input[name="code"], input[aria-label*="digit"], input[autocomplete="one-time-code"]')
        is_otp_flow = False
        try:
            otp_input.first.wait_for(state="visible", timeout=5_000)
            is_otp_flow = True
            print("[*] OTP field detected")
        except Exception:
            pass

        page.screenshot(path="debug_04_before_email_wait.png")
        print(f"[dbg] URL before email wait: {page.url}")

        # ── 8. Wait for verification email ─────────────────────────────
        print(f"[*] Waiting for verify email sent to {email} ...")
        verify_link, otp_code = wait_for_verify_link(email, timeout=120)
        if not verify_link and not otp_code:
            print("[-] Timeout: no verify email received")
            return None

        if otp_code:
            print(f"[+] Got OTP code: {otp_code}")
            # Input OTP into the field on screen
            otp_input.first.fill(otp_code)
            time.sleep(0.5)
            page.locator('button[type="submit"]').first.click()
            time.sleep(4)
            print(f"[+] OTP submitted, URL: {page.url}")
        elif verify_link:
            print(f"[+] Got verify link: {verify_link[:80]}...")
            page.goto(verify_link, wait_until="domcontentloaded", timeout=60_000)
            time.sleep(3)
            print(f"[+] Email verified, URL: {page.url}")

        # ── 9. Handle radar-challenge (server-side bot check) ────────────
        time.sleep(2)
        if "radar-challenge" in page.url:
            print(f"[dbg] Radar challenge at: {page.url[:80]}")
            page.screenshot(path="debug_radar.png")
            # Try solving any Turnstile on the radar page
            if _wait_turnstile(page, timeout_ms=20_000):
                print("[dbg] Radar Turnstile solved via 2captcha")
            # Wait for auto-redirect (up to 30s)
            for _ in range(30):
                time.sleep(1)
                if "radar-challenge" not in page.url:
                    print(f"[dbg] Radar resolved -> {page.url[:80]}")
                    break
            else:
                print(f"[dbg] Radar stuck after 30s, proceeding anyway")
            page.screenshot(path="debug_radar_after.png")

        # ── 10. Navigate to API keys page ────────────────────────────────
        page.goto(OLLAMA_KEYS_URL, wait_until="domcontentloaded", timeout=60_000)
        time.sleep(3)

        # ── 10. Generate new API key ─────────────────────────────────────
        gen_btn = page.locator('button:has-text("Generate"), button:has-text("New"), button:has-text("Create"), button:has-text("Add")')
        if gen_btn.count() == 0:
            print("[-] Could not find Generate API key button")
            page.screenshot(path="debug_apikeys.png")
            return None

        gen_btn.first.click()
        time.sleep(2)

        # ── 11. Capture key ──────────────────────────────────────────────
        key_el = page.locator(
            'input[readonly][value^="ollama_"], '
            'code:has-text("ollama_"), '
            'span:has-text("ollama_"), '
            'p:has-text("ollama_")'
        )
        api_key = None
        try:
            key_el.first.wait_for(state="visible", timeout=10_000)
            tag = key_el.first.evaluate("el => el.tagName")
            api_key = key_el.first.input_value() if tag == "INPUT" else key_el.first.inner_text()
            api_key = api_key.strip()
        except Exception:
            page.screenshot(path="debug_apikey_capture.png")
            print("[-] Could not capture API key; see debug_apikey_capture.png")

        if api_key:
            print(f"[+] API key: {api_key[:20]}...")
            return {"email": email, "password": password, "apikey": api_key}
        return None

    except Exception as e:
        print(f"[!] Error: {e}")
        page.screenshot(path="debug_error.png")
        return None

    finally:
        browser.close()
