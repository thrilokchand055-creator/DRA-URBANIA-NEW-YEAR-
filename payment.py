"""UPI / GPay helpers. Payment is NEVER auto-verified: the resident uploads a screenshot; an admin verifies."""
import io
import re
from urllib.parse import quote

import qrcode
import streamlit as st

AMOUNT = int(st.secrets.get("CONTRIBUTION_AMOUNT", 500))
UPI_ID = st.secrets.get("UPI_ID", "")
PAYEE = st.secrets.get("UPI_PAYEE_NAME", "DRA Urbania")
UTR_RE = re.compile(r"^\d{12}$")


def upi_link(note: str = "DRA Urbania New Year 2027") -> str:
    return f"upi://pay?pa={quote(UPI_ID)}&pn={quote(PAYEE)}&am={AMOUNT}&cu=INR&tn={quote(note)}"


@st.cache_data(show_spinner=False)
def qr_png(link: str) -> bytes:
    img = qrcode.make(link, box_size=8, border=2)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def valid_utr(utr: str) -> bool:
    return bool(UTR_RE.match((utr or "").strip()))