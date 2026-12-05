"""Resident registration app (public). The admin dashboard is a separate app: admin_app.py"""
import re
from pathlib import Path

import streamlit as st

import database as db
import notify
import payment as pay
import theme

st.set_page_config(page_title="DRA Urbania · New Year 2027", page_icon="🎆", layout="centered",
                   initial_sidebar_state="collapsed")
theme.inject()

S = st.session_state
S.setdefault("step", 0)
S.setdefault("d", {})
S.setdefault("done", None)
LABELS = ["Home", "Contribution", "Dinner", "Confirm"]


def go(n):
    S.step = n
    st.rerun()


def progress(cur):
    html = "".join(f'<div class="{"done" if i < cur else "on" if i == cur else ""}">{i + 1}. {l}</div>'
                   for i, l in enumerate(LABELS))
    st.markdown(f'<div class="steps">{html}</div>', unsafe_allow_html=True)


# ---------------- success ----------------
if S.done:
    r = S.done
    st.markdown('<div class="check">✓</div>', unsafe_allow_html=True)
    st.markdown("<h2 style='text-align:center'>Registration Successful!</h2>", unsafe_allow_html=True)
    badge = ('<span class="pill bad">Payment not made yet</span>' if r["paid"] == "no"
             else '<span class="pill warn">⏳ Payment pending admin verification</span>')
    st.markdown(f'''<div class="card" style="text-align:center"><div class="muted">Your Registration Number</div>
      <div class="price" style="font-size:2.2rem">{r["no"]}</div><p>Flat {r["block"]}-{r["wing"]}-{r["house"]}</p>{badge}</div>''',
                unsafe_allow_html=True)
    if r["paid"] == "no":
        st.info("Please pay ₹500 by GPay/UPI and share the UTR with the committee so it can be recorded.")
    st.caption("Please save your registration number. Happy New Year 2027! 🎆")
    st.stop()

# ---------------- landing ----------------
if S.step == 0:
    st.markdown('<div class="fw"><i></i><i></i><i></i></div>', unsafe_allow_html=True)
    st.markdown('''<div class="hero"><div class="brand">DRA URBANIA</div>
      <div class="gold">✨ NEW YEAR ✨</div><div class="year">2027</div>
      <div class="tag">Celebrate Together. Welcome New Beginnings.</div></div>''', unsafe_allow_html=True)
    banner = Path(__file__).parent / "assets" / "newyear_banner.png"
    if banner.exists():
        st.image(str(banner), use_container_width=True)
    st.markdown('<div class="card muted" style="text-align:center">Let\'s welcome 2027 together!<br>'
                'Dinner on <b class="gold">31st December 2026</b> · Contribution <b class="gold">₹500 per family</b></div>',
                unsafe_allow_html=True)
    if st.button("REGISTER NOW", type="primary"):
        go(1)
    st.stop()

progress(S.step - 1)
D = S.d

# ---------------- step 1: home ----------------
if S.step == 1:
    st.markdown("### 🏠 Your Home")
    apts = db.apartments()
    taken = db.registered_flats()
    apts = apts[[(b, w, h) not in taken for b, w, h in zip(apts.block, apts.wing, apts.house_number)]]
    if apts.empty:
        st.warning("All flats are registered or the apartment list is empty.")
        st.stop()
    blocks = sorted(apts.block.unique())
    block = st.selectbox("Block", blocks, index=blocks.index(D["block"]) if D.get("block") in blocks else None,
                         placeholder="Select block")
    wing = house = None
    if block:
        wings = sorted(apts[apts.block == block].wing.unique())
        wing = st.selectbox("Wing", wings, index=wings.index(D["wing"]) if D.get("wing") in wings else None,
                            placeholder="Select wing")
    if block and wing:
        houses = sorted(apts[(apts.block == block) & (apts.wing == wing)].house_number.unique(), key=int)
        house = st.selectbox("House Number", houses, index=houses.index(D["house"]) if D.get("house") in houses else None,
                             placeholder="Select house number")
    st.caption("Only flats that have not registered yet are shown.")
    if st.button("Next →", type="primary"):
        if not (block and wing and house):
            st.error("Please select Block, Wing and House Number.")
        else:
            D.update(block=block, wing=wing, house=house)
            go(2)

# ---------------- step 2: contribution ----------------
elif S.step == 2:
    st.markdown("### 💰 Celebration Contribution")
    st.markdown(f'<div class="card"><div class="price">₹{pay.AMOUNT}</div><div class="muted" style="text-align:center">per family</div></div>',
                unsafe_allow_html=True)
    paid = st.radio("Payment status", ["✅ I have PAID ₹500", "🕐 I will pay later"],
                    index=0 if D.get("paid", "yes") == "yes" else 1)
    D["paid"] = "yes" if paid.startswith("✅") else "no"
    link = pay.upi_link(f"Flat {D['block']}-{D['wing']}-{D['house']} NY2027")
    st.markdown(f'''<div class="card"><b class="gold">Pay with Google Pay / any UPI app</b>
      <p class="muted">UPI ID: <b style="color:#fff;user-select:all">{pay.UPI_ID}</b></p>
      <a class="paybtn" href="{link}">PAY ₹{pay.AMOUNT}</a></div>''', unsafe_allow_html=True)
    st.image(pay.qr_png(link), caption="Scan with any UPI app", width=220)
    D["utr"], D["shot"] = "", None
    if D["paid"] == "yes":
        D["utr"] = st.text_input("UPI Transaction Reference / UTR (12 digits)", value=D.get("utr_v", ""),
                                 max_chars=12, placeholder="e.g. 412345678901").strip()
        D["utr_v"] = D["utr"]
        st.markdown("**📸 Upload payment screenshot** (recommended – helps faster verification)")
        D["shot"] = st.file_uploader("Choose or capture your GPay / UPI payment screenshot", type=["jpg", "jpeg", "png", "webp"],
                                     key="shot_up", help="JPG, PNG or WEBP, max 5 MB")
        if D["shot"] is not None:
            st.image(D["shot"], caption="Screenshot attached ✓", width=200)
        st.markdown('<span class="pill warn">⏳ Pending Verification — the admin will confirm your payment</span>',
                    unsafe_allow_html=True)
    else:
        st.markdown('<span class="pill bad">Payment not made yet</span>', unsafe_allow_html=True)
    st.caption("Celebration contribution is separate from dinner charges.")
    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        go(1)
    if c2.button("Next →", type="primary"):
        if D["paid"] == "yes" and not pay.valid_utr(D["utr"]):
            st.error("Enter a valid 12-digit UTR, or choose 'I will pay later'.")
        else:
            go(3)

# ---------------- step 3: dinner ----------------
elif S.step == 3:
    st.markdown("### 🍽️ Dinner Preference")
    st.write("Will your family join us for dinner on **31st December 2026**?")
    ans = st.radio("Dinner", ["🎉 YES", "🙅 NO"], index=1 if D.get("dinner") is False else 0, label_visibility="collapsed")
    D["dinner"] = ans.startswith("🎉")
    D.update(food=None, count=0, veg=0, nonveg=0)
    if D["dinner"]:
        food = st.radio("Food preference", ["🥦 Vegetarian", "🍗 Non-Vegetarian", "🍽️ Both (mixed preferences)"])
        if food.startswith("🍽️"):
            D["food"] = "Both"
            a, b = st.columns(2)
            D["veg"] = a.number_input("🥦 Vegetarian members", 0, 50, 1)
            D["nonveg"] = b.number_input("🍗 Non-Veg members", 0, 50, 1)
            D["count"] = D["veg"] + D["nonveg"]
            st.caption(f"Total dinner members: {D['count']}")
        else:
            D["food"] = "Vegetarian" if food.startswith("🥦") else "Non-Vegetarian"
            n = st.radio("Number of family members attending", ["1", "2", "3", "4", "5", "More than 5"], horizontal=True)
            D["count"] = int(n) if n.isdigit() else st.number_input("Exact number of members", 6, 50, 6)
            D["veg"], D["nonveg"] = (D["count"], 0) if D["food"] == "Vegetarian" else (0, D["count"])
    st.info("Dinner charges will be collected separately. The per-person price will be communicated later.")
    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        go(2)
    if c2.button("Next →", type="primary"):
        if D["dinner"] and D["food"] == "Both" and (D["veg"] < 1 or D["nonveg"] < 1):
            st.error("For 'Both', enter at least 1 vegetarian and 1 non-vegetarian member.")
        elif D["dinner"] and D["count"] < 1:
            st.error("Select the number of members.")
        else:
            go(4)

# ---------------- step 4: confirm ----------------
elif S.step == 4:
    st.markdown("### ✅ Confirm Registration")
    rows = [("Block", D["block"]), ("Wing", D["wing"]), ("House Number", D["house"]),
            ("Celebration contribution", f"₹{pay.AMOUNT}"),
            ("Payment", "Claimed – pending verification" if D["paid"] == "yes" else "Not paid yet"),
            ("Payment reference", D["utr"] or "—"),
            ("Screenshot", "Attached ✓" if D.get("shot") else "Not attached"),
            ("Dinner (31 Dec 2026)", "Yes" if D["dinner"] else "No"),
            ("Food preference", D["food"] or "—"),
            ("Dinner members", D["count"] if D["dinner"] else 0)]
    if D.get("food") == "Both":
        rows.append(("Veg / Non-Veg", f"{D['veg']} / {D['nonveg']}"))
    st.markdown('<div class="card">' + "".join(f'<div class="sumrow"><span>{k}</span><b>{v}</b></div>' for k, v in rows) + "</div>",
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        go(3)
    if c2.button("SUBMIT REGISTRATION", type="primary", disabled=S.get("busy", False)):
        S.busy = True
        try:
            shot = db.upload_screenshot(D["shot"]) if D.get("shot") else None
            ok, res = db.submit_registration({**D, "screenshot": shot, "utr": D["utr"]})
        except ValueError as e:
            ok, res = False, str(e)
        S.busy = False
        if ok:
            if D["paid"] == "yes":
                notify.notify_paid(res, D, D["shot"].getvalue() if D.get("shot") else None)
            S.done = {"no": res, "block": D["block"], "wing": D["wing"], "house": D["house"], "paid": D["paid"]}
            st.rerun()
        else:
            st.error(res)
