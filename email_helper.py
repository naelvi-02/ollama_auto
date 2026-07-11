# ── email_helper.py ────────────────────────────────────────────────────────
"""
IMAP helper: wait for Ollama verification email, extract the verify link.
"""
import imaplib
import email
import re
import time
import random
import string
from config import IMAP_HOST, IMAP_PORT, IMAP_USER, IMAP_PASS, CATCH_ALL_DOMAIN, EMAIL_WAIT_SEC


def random_local() -> str:
    """Generate a random local part: naelvi{8 alphanum}@naelvi.my.id"""
    suffix = "".join(random.choices(string.ascii_lowercase + string.digits, k=8))
    return f"naelvi{suffix}@{CATCH_ALL_DOMAIN}"


def _extract_verify_link(msg_body: str) -> str | None:
    """Pull first https://signin.ollama.com/... link from email body."""
    matches = re.findall(r'https://signin\.ollama\.com/[^\s\'"<>]+', msg_body)
    for m in matches:
        if "verify" in m or "magic" in m or "email" in m or "token" in m:
            return m
    return matches[0] if matches else None


def _extract_otp_code(msg_body: str) -> str | None:
    """Extract 6-digit OTP code from email body."""
    # Look for isolated 6-digit numbers (Ollama/Clerk OTP style)
    matches = re.findall(r'(?<![\d])([0-9]{6})(?![\d])', msg_body)
    return matches[0] if matches else None


def wait_for_verify_link(target_email: str, timeout: int = EMAIL_WAIT_SEC) -> tuple[str | None, str | None]:
    """
    Poll Gmail IMAP for Ollama verification email.
    Returns (link, otp_code) — one will be None depending on flow.
    """
    deadline = time.time() + timeout
    mail = imaplib.IMAP4_SSL(IMAP_HOST, IMAP_PORT)
    mail.login(IMAP_USER, IMAP_PASS)
    mail.select("inbox")

    _, existing = mail.search(None, "ALL")
    known_ids: set[str] = set(i.decode() for i in existing[0].split() if i)

    local_part = target_email.split("@")[0].lower()
    print(f"[imap] Watching for email to local={local_part}, known={len(known_ids)} existing msgs")

    while time.time() < deadline:
        try:
            mail.select("inbox")  # re-select forces Gmail to push new UIDs
        except Exception:
            pass
        _, data = mail.search(None, "ALL")
        all_ids = data[0].split()

        new_ids = [i for i in all_ids if i.decode() not in known_ids]
        if new_ids:
            print(f"[imap] {len(new_ids)} new email(s) arrived")

        for uid in new_ids:
            known_ids.add(uid.decode())
            _, raw = mail.fetch(uid, "(RFC822)")
            for part in raw:
                if not isinstance(part, tuple):
                    continue
                msg = email.message_from_bytes(part[1])
                frm   = msg.get("From", "")
                to    = msg.get("To", "")
                subj  = msg.get("Subject", "")
                dtv   = msg.get("Delivered-To", "")
                xorig = msg.get("X-Original-To", "")
                print(f"[imap] New msg — From: {frm} | To: {to} | Subj: {subj}")

                headers_blob = (frm + to + dtv + xorig).lower()
                if local_part not in headers_blob and target_email.lower() not in headers_blob:
                    print(f"[imap]   -> skip (not for {local_part})")
                    continue

                body = ""
                if msg.is_multipart():
                    for p in msg.walk():
                        ct = p.get_content_type()
                        if ct in ("text/plain", "text/html"):
                            body += p.get_payload(decode=True).decode(errors="ignore")
                else:
                    body = msg.get_payload(decode=True).decode(errors="ignore")

                link = _extract_verify_link(body)
                otp  = _extract_otp_code(body)
                print(f"[imap]   -> link={bool(link)} otp={otp}")
                if link or otp:
                    mail.logout()
                    return link, otp
                else:
                    print(f"[imap]   -> matched email but no link/OTP found")

        time.sleep(5)

    mail.logout()
    return None, None
