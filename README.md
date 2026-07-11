# Ollama Auto Registration Script

This script automates the process of creating Ollama accounts and generating API keys.

**Notice:** Ollama has implemented a robust anti-abuse system (Radar Challenge) that includes Cloudflare Turnstile and server-side Phone Number Verification (SMS OTP). As a result, fully automated mass-registration using this script is currently blocked by Ollama's SMS verification step.

## Features Developed
- Proxy rotation support (`Webshare 100 proxies.txt`).
- Catch-all email generation and IMAP integration for reading verification emails.
- Cloudflare Turnstile solving integration via 2captcha.
- Automated browser interaction using Playwright (`cloakbrowser`).

## Current Status (July 2026)
- **Turnstile:** Successfully bypassed using 2captcha.
- **Email Verification:** Successfully reads OTP from IMAP.
- **Blocker:** Post-email verification, Ollama triggers a `/radar-challenge/send` which requires a real mobile phone number to receive an SMS OTP. Automated creation halts here unless integrated with a paid virtual SMS service.

## Setup Instructions

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `config.example.py` to `config.py` and fill in your credentials:
   - Gmail App Password for IMAP.
   - 2captcha API Key.
   - Catch-all domain details.
3. Add your proxies to `Webshare 100 proxies.txt`.
4. Run the script:
   ```bash
   python main.py --count 1
   ```
   Or without proxies for testing:
   ```bash
   python main.py --count 1 --no-proxy
   ```

## Disclaimer
This project is for educational purposes. Bypassing bot protection and mass-creating accounts violates Ollama's Terms of Service.
