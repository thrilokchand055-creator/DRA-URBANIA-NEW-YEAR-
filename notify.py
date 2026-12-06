"""Telegram notifications to the committee."""
import httpx
import streamlit as st


def _cfg():
    return st.secrets.get("TELEGRAM_BOT_TOKEN", ""), st.secrets.get("TELEGRAM_CHAT_ID", "")


def _stall(d: dict) -> str:
    if not d.get("stall"):
        return ""
    return f"Stall: {d['stall_type']} - {d.get('stall_details') or 'no details'}\n"


def _mob(d: dict) -> str:
    return f"Mobile: {d['mobile']}\n" if d.get("mobile") else ""


def notify_stall(reg_no: str, d: dict) -> None:
    """Stall request from a resident who has not paid yet."""
    token, chat = _cfg()
    if not token or not chat:
        return
    text = (f"🏪 NEW STALL REQUEST - DRA Urbania NY 2027\nReg No: {reg_no}\nHouse head: {d['name']}\n{_mob(d)}"
            f"Flat: Block {d['block']} - Wing {d['wing']} - {d['house']}\n{_stall(d)}")
    try:
        httpx.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": text}, timeout=6)
    except Exception:
        pass


def notify_paid(reg_no: str, d: dict, screenshot: bytes | None = None) -> None:
    """Best-effort: never raises, never blocks the registration."""
    token, chat = _cfg()
    if not token or not chat:
        return
    dinner = "No" if not d["dinner"] else f"Yes - {d['count']} member(s) (Veg {d['veg']} / Non-veg {d['nonveg']})"
    text = (f"🎆 NEW PAYMENT CLAIM - DRA Urbania NY 2027\n"
            f"Reg No: {reg_no}\nHouse head: {d['name']}\n{_mob(d)}Flat: Block {d['block']} - Wing {d['wing']} - {d['house']}\n"
            f"Amount: ₹500 (marked PAID by resident, screenshot attached)\nDinner: {dinner}\n{_stall(d)}"
            f"⏳ Status: Pending Verification - please verify in the admin app.")
    base = f"https://api.telegram.org/bot{token}"
    try:
        httpx.post(f"{base}/sendMessage", json={"chat_id": chat, "text": text}, timeout=6)
        if screenshot:
            httpx.post(f"{base}/sendPhoto", data={"chat_id": chat, "caption": f"Screenshot - {reg_no}"},
                       files={"photo": ("payment.jpg", screenshot)}, timeout=10)
    except Exception:
        pass


def notify_change(reg_no: str, name: str, flat: str, before: str, after: str) -> None:
    """Resident changed their dinner plate count / stall request."""
    token, chat = _cfg()
    if not token or not chat:
        return
    text = (f"✏️ ENTRY UPDATED - DRA Urbania NY 2027\nReg No: {reg_no}\nHouse head: {name}\nFlat: {flat}\n"
            f"Before: {before}\nAfter: {after}")
    try:
        httpx.post(f"https://api.telegram.org/bot{token}/sendMessage", json={"chat_id": chat, "text": text}, timeout=6)
    except Exception:
        pass


def notify_screenshot(reg_no: str, name: str, flat: str, screenshot: bytes) -> None:
    """Resident uploaded a payment screenshot after registering."""
    token, chat = _cfg()
    if not token or not chat:
        return
    text = (f"💳 PAYMENT SCREENSHOT UPLOADED - DRA Urbania NY 2027\nReg No: {reg_no}\nHouse head: {name}\nFlat: {flat}\n"
            f"⏳ Status: Pending Verification - please verify in the admin app.")
    base = f"https://api.telegram.org/bot{token}"
    try:
        httpx.post(f"{base}/sendMessage", json={"chat_id": chat, "text": text}, timeout=6)
        httpx.post(f"{base}/sendPhoto", data={"chat_id": chat, "caption": f"Screenshot - {reg_no}"},
                   files={"photo": ("payment.jpg", screenshot)}, timeout=10)
    except Exception:
        pass