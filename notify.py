"""Telegram notification to the committee when a resident submits a registration with payment marked PAID."""
import httpx
import streamlit as st


def _cfg():
    return st.secrets.get("TELEGRAM_BOT_TOKEN", ""), st.secrets.get("TELEGRAM_CHAT_ID", "")


def notify_paid(reg_no: str, d: dict, screenshot: bytes | None = None) -> None:
    """Best-effort: never raises, never blocks the registration."""
    token, chat = _cfg()
    if not token or not chat:
        return
    dinner = "No" if not d["dinner"] else (
        f"Yes - {d['count']} member(s), {d['food']}" + (f" (Veg {d['veg']} / Non-veg {d['nonveg']})" if d["food"] == "Both" else ""))
    text = (f"🎆 NEW PAYMENT CLAIM - DRA Urbania NY 2027\n"
            f"Reg No: {reg_no}\nFlat: Block {d['block']} - Wing {d['wing']} - {d['house']}\n"
            f"Amount: ₹500 (marked PAID by resident)\nUTR: {d['utr']}\nDinner: {dinner}\n"
            f"⏳ Status: Pending Verification - please verify in the admin app.")
    base = f"https://api.telegram.org/bot{token}"
    try:
        httpx.post(f"{base}/sendMessage", json={"chat_id": chat, "text": text}, timeout=6)
        if screenshot:
            httpx.post(f"{base}/sendPhoto", data={"chat_id": chat, "caption": f"Screenshot - {reg_no}"},
                       files={"photo": ("payment.jpg", screenshot)}, timeout=10)
    except Exception:
        pass
