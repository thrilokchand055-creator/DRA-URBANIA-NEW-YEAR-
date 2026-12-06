"""All Supabase access. Uses the service-role key from Streamlit secrets (server side only)."""
import hashlib
import hmac
import io
import uuid
from datetime import datetime, timezone

import pandas as pd
import streamlit as st
from PIL import Image
from supabase import create_client

BUCKET = "payment-screenshots"
STATUSES = ["Not Paid", "Pending Verification", "Verified", "Rejected"]


def clean_mobile(x) -> str:
    """Return a 10-digit Indian mobile number (digits only) or '' if empty. Accepts +91 / 0 prefixes."""
    digits = "".join(ch for ch in str(x or "") if ch.isdigit())
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def valid_mobile(digits: str) -> bool:
    return len(digits) == 10 and digits[0] in "6789"


@st.cache_resource
def client():
    url = st.secrets["SUPABASE_URL"].strip().rstrip("/.")
    for tail in ("/rest/v1", "/auth/v1", "/storage/v1"):
        if url.endswith(tail):
            url = url[: -len(tail)]
    return create_client(url, st.secrets["SUPABASE_SERVICE_KEY"].strip())


# ---------- resident side ----------
@st.cache_data(ttl=60, show_spinner=False)
def apartments() -> pd.DataFrame:
    try:
        rows = client().table("apartments").select("block,wing,house_number").eq("is_active", True).limit(5000).execute().data
    except Exception as e:
        st.error(f"Database error: {getattr(e, 'code', '')} {getattr(e, 'message', e)}")
        st.stop()
    return pd.DataFrame(rows, columns=["block", "wing", "house_number"])


def registered_flats() -> set:
    rows = client().table("registrations").select("block,wing,house_number").limit(5000).execute().data
    return {(r["block"], r["wing"], r["house_number"]) for r in rows}


def upload_screenshot(file) -> str | None:
    """Validate (real image, <=5MB) and store in the private bucket. Returns object path."""
    if file is None:
        return None
    data = file.getvalue()
    if len(data) > 5 * 1024 * 1024:
        raise ValueError("Screenshot must be under 5 MB.")
    try:
        img = Image.open(io.BytesIO(data))
        fmt = (img.format or "").lower()
        img.verify()
    except Exception:
        raise ValueError("Screenshot is not a valid image.")
    if fmt not in ("jpeg", "png", "webp"):
        raise ValueError("Screenshot must be JPG, PNG or WEBP.")
    path = f"{uuid.uuid4().hex}.{'jpg' if fmt == 'jpeg' else fmt}"
    client().storage.from_(BUCKET).upload(path, data, {"content-type": f"image/{fmt}"})
    return path


def submit_registration(d: dict) -> tuple[bool, str]:
    """Atomic server-side insert via the submit_registration() SQL function."""
    try:
        r = client().rpc("submit_registration", {
            "p_block": d["block"], "p_wing": d["wing"], "p_house": d["house"],
            "p_utr": d.get("utr") or None, "p_screenshot": d.get("screenshot"),
            "p_dinner": d["dinner"], "p_food": d.get("food"), "p_count": d["count"],
            "p_veg": d["veg"], "p_nonveg": d["nonveg"], "p_name": d["name"],
            "p_stall": bool(d.get("stall")), "p_stall_type": d.get("stall_type"),
            "p_stall_details": d.get("stall_details"),
            "p_mobile": d.get("mobile") or None,
        }).execute()
        return True, r.data
    except Exception as e:  # postgrest APIError
        m = str(e).lower()
        if "registrations_utr_key" in m:
            return False, "This UTR / transaction reference has already been used."
        if "registrations_flat_key" in m or "23505" in m:
            return False, "This flat has already registered."
        if "invalid_apartment" in m:
            return False, "Invalid apartment selection."
        return False, "Could not save your registration. Please try again."


# ---------- admin auth ----------
def verify_admin(username: str, password: str):
    # Option A: admin login stored in Streamlit Secrets (simplest)
    su = st.secrets.get("ADMIN_USERNAME", "")
    sp = st.secrets.get("ADMIN_PASSWORD", "")
    if su and sp and hmac.compare_digest(username.strip().encode(), su.encode()) \
            and hmac.compare_digest(password.encode(), sp.encode()):
        return {"username": su, "role": "superadmin"}

    # Option B: admin_users table with a hashed password
    rows = client().table("admin_users").select("*").eq("username", username.strip()).eq("is_active", True).limit(1).execute().data
    if not rows:
        return None
    try:
        _, iters, salt, hx = rows[0]["password_hash"].split("$")
        calc = hashlib.pbkdf2_hmac("sha256", password.encode(), salt.encode(), int(iters)).hex()
    except Exception:
        return None
    return rows[0] if hmac.compare_digest(calc, hx) else None


# ---------- admin data ----------
def registrations_df() -> pd.DataFrame:
    rows = client().table("registrations").select("*").order("created_at", desc=True).limit(5000).execute().data
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df["created_at"] = pd.to_datetime(df["created_at"])
    return df


def signed_url(path: str) -> str | None:
    try:
        return client().storage.from_(BUCKET).create_signed_url(path, 300)["signedURL"]
    except Exception:
        return None


def _plain(v):
    """JSON-safe value for audit logs (handles numpy / pandas types and NaN)."""
    if v is None or (isinstance(v, float) and v != v):
        return None
    return v if isinstance(v, (str, bool, int, float)) else str(v)


def audit(actor, action, reg_id, old, new):
    clean = lambda x: None if x is None else {k: _plain(v) for k, v in x.items()}
    client().table("audit_logs").insert({"actor": actor, "action": action, "registration_id": reg_id,
                                         "old_data": clean(old), "new_data": clean(new)}).execute()


def set_payment_status(reg: dict, status: str, actor: str):
    now = datetime.now(timezone.utc).isoformat()
    client().table("registrations").update({"payment_status": status}).eq("id", reg["id"]).execute()
    client().table("payment_logs").insert({
        "registration_id": reg["id"], "amount": reg["contribution_amount"],
        "transaction_reference": reg["upi_transaction_id"] if isinstance(reg.get("upi_transaction_id"), str) else None, "payment_status": status,
        "verified_by": actor, "verified_at": now}).execute()
    audit(actor, f"payment_{status.lower().replace(' ', '_')}", reg["id"],
          {"payment_status": reg["payment_status"]}, {"payment_status": status})


def update_registration(reg: dict, changes: dict, actor: str):
    old = {k: reg[k] for k in changes}
    client().table("registrations").update(changes).eq("id", reg["id"]).execute()
    audit(actor, "edit_registration", reg["id"], old, changes)


def delete_registration(reg: dict, actor: str):
    """Admin delete: logs the full record first, then removes it (frees the flat) and its screenshot."""
    audit(actor, "delete_registration", reg["id"], reg, None)
    client().table("registrations").delete().eq("id", reg["id"]).execute()
    path = reg.get("payment_screenshot_url")
    if isinstance(path, str):
        try:
            client().storage.from_(BUCKET).remove([path])
        except Exception:
            pass


# ---------- resident self-service edit ----------
def find_registration(reg_no: str, name: str):
    """Resident proves ownership with registration number + house head name. Returns the row or None."""
    reg_no = (reg_no or "").strip().upper()
    given = " ".join((name or "").split()).lower()
    if not reg_no or not given:
        return None
    rows = client().table("registrations").select("*").eq("registration_number", reg_no).limit(1).execute().data
    if not rows:
        return None
    stored = " ".join((rows[0].get("house_head_name") or "").split()).lower()
    return rows[0] if stored and hmac.compare_digest(given.encode(), stored.encode()) else None


def find_registration_by_flat(block: str, wing: str, house: str, name: str):
    """Resident proves ownership with block + wing + house number + house head name."""
    given = " ".join((name or "").split()).lower()
    if not (block and wing and house and given):
        return None
    rows = (client().table("registrations").select("*").eq("block", block).eq("wing", wing)
            .eq("house_number", house).limit(1).execute().data)
    if not rows:
        return None
    stored = " ".join((rows[0].get("house_head_name") or "").split()).lower()
    return rows[0] if stored and hmac.compare_digest(given.encode(), stored.encode()) else None


def resident_update(reg: dict, changes: dict):
    update_registration(reg, changes, f"resident:{reg['registration_number']}")


def resident_submit_payment(reg: dict, path: str):
    """Resident uploads a payment screenshot later: status becomes Pending Verification."""
    actor = f"resident:{reg['registration_number']}"
    client().table("registrations").update({"payment_screenshot_url": path,
                                            "payment_status": "Pending Verification"}).eq("id", reg["id"]).execute()
    client().table("payment_logs").insert({"registration_id": reg["id"], "amount": 500, "transaction_reference": None,
                                           "payment_status": "Pending Verification"}).execute()
    audit(actor, "payment_screenshot_uploaded", reg["id"], {"payment_status": reg["payment_status"]},
          {"payment_status": "Pending Verification"})
    old = reg.get("payment_screenshot_url")
    if isinstance(old, str):
        try:
            client().storage.from_(BUCKET).remove([old])
        except Exception:
            pass


def audit_df() -> pd.DataFrame:
    return pd.DataFrame(client().table("audit_logs").select("*").order("created_at", desc=True).limit(500).execute().data)


ALL_TABLES = ["registrations", "payment_logs", "apartments", "audit_logs"]  # admin_users (hashes) deliberately excluded


def table_df(name: str) -> pd.DataFrame:
    """Full raw table dump for the admin 'All Data' view (paged to bypass the 1000-row API default)."""
    if name not in ALL_TABLES:
        raise ValueError("Table not allowed")
    out, start = [], 0
    while True:
        rows = client().table(name).select("*").range(start, start + 999).execute().data
        out += rows
        if len(rows) < 1000:
            break
        start += 1000
    return pd.DataFrame(out)