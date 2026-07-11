# ── config.example.py ──────────────────────────────────────────────────────────────
IMAP_HOST   = "imap.gmail.com"
IMAP_PORT   = 993
IMAP_USER   = "your_gmail@gmail.com"
IMAP_PASS   = "your_gmail_app_password"   # Gmail App Password

CATCH_ALL_DOMAIN = "yourdomain.com"     # emails like rand@yourdomain.com -> Gmail inbox

PROXY_FILE  = "Webshare 100 proxies.txt"  # ip:port:user:pass per line
OUTPUT_FILE = "accounts.txt"              # email:password:apikey

# Base URL
SIGNUP_URL  = "https://ollama.com/signin"
OLLAMA_KEYS_URL = "https://ollama.com/settings/api-keys"

CAPTCHA_API_KEY = "your_2captcha_api_key"  # 2captcha
TURNSTILE_SITEKEY = "0x4AAAAAAAMNIvC45A4Wjjln"  # from CF challenge URL

EMAIL_WAIT_SEC = 60   # max wait for verification email
HEADLESS       = False  # True once confirmed working
