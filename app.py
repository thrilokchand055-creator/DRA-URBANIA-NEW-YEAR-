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
LABELS = ["Home", "Contribution", "Dinner & Stall", "Confirm"]
STALL_TYPES = ["Food", "Games", "Crafts / Shopping", "Other"]


def go(n):
    S.step = n
    st.rerun()


def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


def err(text):
    st.markdown(f'<div class="err">⚠️ {text}</div>', unsafe_allow_html=True)


def progress(cur):
    html = "".join(f'<div class="{"done" if i < cur else "on" if i == cur else ""}">{i + 1}. {l}</div>'
                   for i, l in enumerate(LABELS))
    st.markdown(f'<div class="steps">{html}</div>', unsafe_allow_html=True)


def food_label(veg, nonveg):
    if veg and nonveg:
        return "Both"
    return "Vegetarian" if veg else "Non-Vegetarian"


# ---------------- success ----------------
if S.done:
    r = S.done
    st.markdown('<div class="check">✓</div>', unsafe_allow_html=True)
    st.markdown("<h2 style='text-align:center'>Registration Successful!</h2>", unsafe_allow_html=True)
    badge = ('<span class="pill bad">Payment not made yet</span>' if r["paid"] == "no"
             else '<span class="pill warn">⏳ Payment pending admin verification</span>')
    st.markdown(f'''<div class="card" style="text-align:center"><div class="muted">Your Registration Number</div>
      <div class="price" style="font-size:2.2rem">{r["no"]}</div><p>{r["name"]}<br>Flat {r["block"]}-{r["wing"]}-{r["house"]}</p>{badge}</div>''',
                unsafe_allow_html=True)
    if r["paid"] == "no":
        note("Please pay ₹500 by GPay/UPI and upload the payment screenshot using 'Edit my entry' on the home page.")
    st.caption("Please save your registration number. To edit your entry later, use your flat and house head name. Happy New Year 2027! 🎆")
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
    if st.button("✏️ Edit my entry"):
        S.edit = {}
        go(10)
    st.stop()

# ---------------- edit my entry ----------------
if S.step == 10:
    st.markdown("### ✏️ Edit My Entry")
    E = S.setdefault("edit", {})
    if E.get("saved"):
        theme.ok(E["saved"])
        if st.button("← Back to home", type="primary"):
            S.edit = {}
            go(0)
        st.stop()
    if not E.get("reg"):
        st.caption("Select your flat and enter the house head name used at registration.")
        taken = sorted(db.registered_flats(), key=lambda t: (t[0], t[1], int(t[2])))
        eb = st.selectbox("Block", sorted({t[0] for t in taken}), index=None, placeholder="Select block", key="eb")
        ew = eh = None
        if eb:
            ew = st.selectbox("Wing", sorted({t[1] for t in taken if t[0] == eb}), index=None,
                              placeholder="Select wing", key=f"ew_{eb}")
        if eb and ew:
            eh = st.selectbox("House Number", sorted({t[2] for t in taken if t[0] == eb and t[1] == ew}, key=int),
                              index=None, placeholder="Select house number", key=f"eh_{eb}_{ew}")
        hn = st.text_input("House head name")
        locked = S.get("edit_fails", 0) >= 5
        if locked:
            err("Too many wrong attempts. Please contact the committee.")
        c1, c2 = st.columns(2)
        if c1.button("← Back"):
            go(0)
        if c2.button("Find my entry", type="primary", disabled=locked):
            if not (eb and ew and eh):
                err("Please select Block, Wing and House Number.")
            else:
                found = db.find_registration_by_flat(eb, ew, eh, hn)
                if found:
                    E["reg"] = found
                    st.rerun()
                S.edit_fails = S.get("edit_fails", 0) + 1
                err("No matching entry. Please check the flat and the house head name.")
        st.stop()

    reg = E["reg"]
    st.markdown(f'<div class="card"><b class="gold">{reg["registration_number"]}</b><br>{reg["house_head_name"]}<br>'
                f'Flat {reg["block"]}-{reg["wing"]}-{reg["house_number"]}</div>', unsafe_allow_html=True)
    st.caption("You can update your name, mobile number, dinner plates, stall request and payment proof. "
               "Only the committee can change the flat.")
    new_name = st.text_input("House head name", value=reg.get("house_head_name") or "", max_chars=60, key="e_name")
    new_mobile = st.text_input("Mobile number (optional)", value=reg.get("mobile_number") or "", max_chars=15, key="e_mobile")
    dn = st.radio("Dinner on 31st December 2026", ["🎉 YES", "🙅 NO"], index=0 if reg["dinner_attending"] else 1)
    attending = dn.startswith("🎉")
    veg = nonveg = 0
    if attending:
        a, b = st.columns(2)
        veg = int(a.number_input("🥦 Vegetarian plates", 0, 50, int(reg["vegetarian_count"]), key="e_veg"))
        nonveg = int(b.number_input("🍗 Non-Veg plates", 0, 50, int(reg["non_vegetarian_count"]), key="e_nonveg"))
        st.markdown(f'<span class="pill ok">Total plates: {veg + nonveg}</span>', unsafe_allow_html=True)
    note("Dinner charges will be collected separately. The per-person price will be communicated later.")
    sn = st.radio("Stall", ["🙅 No stall", "🏪 Yes, I want a stall"], index=1 if reg.get("wants_stall") else 0,
                  label_visibility="collapsed")
    stall = sn.startswith("🏪")
    stype = sdet = None
    if stall:
        cur = reg.get("stall_type")
        stype = st.selectbox("Stall type", STALL_TYPES, index=STALL_TYPES.index(cur) if cur in STALL_TYPES else None,
                             placeholder="Select stall type")
        sdet = " ".join(st.text_area("What will you offer?", value=reg.get("stall_details") or "", max_chars=200).split()) or None

    st.markdown("### 💰 Payment")
    pstat = reg["payment_status"]
    shot = None
    if pstat == "Verified":
        st.markdown('<span class="pill ok">✅ Payment verified</span>', unsafe_allow_html=True)
    elif pstat == "Pending Verification":
        st.markdown('<span class="pill warn">⏳ Screenshot submitted, pending verification</span>', unsafe_allow_html=True)
    else:
        label = "Payment rejected. Please upload a clear screenshot" if pstat == "Rejected" else "Payment not made yet"
        st.markdown(f'<span class="pill bad">{label}</span>', unsafe_allow_html=True)
        link = pay.upi_link(f"Flat {reg['block']}-{reg['wing']}-{reg['house_number']} NY2027")
        st.markdown(f'''<div class="card"><b class="gold">Pay ₹{pay.AMOUNT} with Google Pay / any UPI app</b>
          <p class="muted">UPI ID: <b style="color:#fff;user-select:all">{pay.UPI_ID}</b></p>
          <a class="paybtn" href="{link}">PAY ₹{pay.AMOUNT}</a></div>''', unsafe_allow_html=True)
        shot = st.file_uploader("📸 Upload payment screenshot", type=["jpg", "jpeg", "png", "webp"], key="e_shot",
                                help="JPG, PNG or WEBP, max 5 MB")
        if shot is not None:
            st.image(shot, caption="Screenshot attached ✓", width=200)

    c1, c2 = st.columns(2)
    if c1.button("Cancel"):
        S.edit = {}
        go(0)
    if c2.button("Save changes", type="primary"):
        nm = " ".join(new_name.split())
        if len(nm) < 2 or not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{1,59}", nm):
            err("Please enter the house head name (letters only, at least 2 characters).")
        elif new_mobile.strip() and not db.valid_mobile(db.clean_mobile(new_mobile)):
            err("Please enter a valid 10-digit mobile number, or leave it empty.")
        elif attending and veg + nonveg < 1:
            err("Please enter at least 1 plate, or choose NO for dinner.")
        elif stall and not stype:
            err("Please select a stall type, or choose 'No stall'.")
        else:
            ch = ({"dinner_attending": True, "food_preference": food_label(veg, nonveg), "vegetarian_count": veg,
                   "non_vegetarian_count": nonveg, "dinner_member_count": veg + nonveg} if attending else
                  {"dinner_attending": False, "food_preference": None, "vegetarian_count": 0,
                   "non_vegetarian_count": 0, "dinner_member_count": 0})
            ch.update(house_head_name=nm, mobile_number=db.clean_mobile(new_mobile) or None, wants_stall=stall,
                      stall_type=stype if stall else None, stall_details=sdet if stall else None)
            before = (f"{reg['dinner_member_count']} plates (Veg {reg['vegetarian_count']} / Non-veg {reg['non_vegetarian_count']})"
                      if reg["dinner_attending"] else "Not attending dinner")
            after = f"{veg + nonveg} plates (Veg {veg} / Non-veg {nonveg})" if attending else "Not attending dinner"
            flat_txt = f"Block {reg['block']} - Wing {reg['wing']} - {reg['house_number']}"
            try:
                path = db.upload_screenshot(shot) if shot is not None else None
                db.resident_update(reg, ch)
                if path:
                    db.resident_submit_payment(reg, path)
            except ValueError as e:
                err(str(e))
            except Exception:
                err("Could not save your changes. Please try again.")
            else:
                extra = []
                if nm != (reg.get("house_head_name") or ""):
                    extra.append(f"name changed to {nm}")
                if (db.clean_mobile(new_mobile) or None) != (reg.get("mobile_number") or None):
                    extra.append("mobile number updated")
                if path:
                    extra.append("payment screenshot uploaded")
                    notify.notify_screenshot(reg["registration_number"], nm, flat_txt, shot.getvalue())
                notify.notify_change(reg["registration_number"], nm, flat_txt, before,
                                     after + (" | " + ", ".join(extra) if extra else ""))
                E["saved"] = ("Your entry has been updated. Dinner: " + after + "."
                              + (" Payment screenshot received, pending verification." if path else "")
                              + (" Use your new name next time you edit." if "name changed" in " ".join(extra) else ""))
                st.rerun()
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
        note("All flats are registered or the apartment list is empty.")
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
    name = st.text_input("House head name", value=D.get("name", ""), max_chars=60, placeholder="e.g. Ramesh Kumar")
    mobile = st.text_input("Mobile number (optional)", value=D.get("mobile", ""), max_chars=15,
                           placeholder="10-digit mobile number")
    if st.button("Next →", type="primary"):
        name = " ".join(name.split())
        mob = db.clean_mobile(mobile)
        if not (block and wing and house):
            err("Please select Block, Wing and House Number.")
        elif len(name) < 2 or not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{1,59}", name):
            err("Please enter the house head name (letters only, at least 2 characters).")
        elif mob and not db.valid_mobile(mob):
            err("Please enter a valid 10-digit mobile number, or leave it empty.")
        else:
            D.update(block=block, wing=wing, house=house, name=name, mobile=mob)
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
    if D["paid"] == "yes":
        st.markdown("**📸 Upload your payment screenshot**")
        up = st.file_uploader("Choose or capture your GPay / UPI payment screenshot", type=["jpg", "jpeg", "png", "webp"],
                              key="shot_up", help="JPG, PNG or WEBP, max 5 MB")
        D["shot"] = up or D.get("shot")
        if D["shot"] is not None:
            st.image(D["shot"], caption="Screenshot attached ✓", width=200)
        st.markdown('<span class="pill warn">⏳ Pending Verification — the admin will confirm your payment</span>',
                    unsafe_allow_html=True)
    else:
        D["shot"] = None
        st.markdown('<span class="pill bad">Payment not made yet</span>', unsafe_allow_html=True)
    note("Celebration contribution is separate from dinner charges.")
    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        go(1)
    if c2.button("Next →", type="primary"):
        if D["paid"] == "yes" and D.get("shot") is None:
            err("Please upload your payment screenshot, or choose 'I will pay later'.")
        else:
            go(3)

# ---------------- step 3: dinner + stall ----------------
elif S.step == 3:
    st.markdown("### 🍽️ Dinner Preference")
    st.write("Will your family join us for dinner on **31st December 2026**?")
    ans = st.radio("Dinner", ["🎉 YES", "🙅 NO"], index=1 if D.get("dinner") is False else 0, label_visibility="collapsed")
    D["dinner"] = ans.startswith("🎉")
    D.update(food=None, count=0, veg=0, nonveg=0)
    if D["dinner"]:
        st.markdown("**How many members will attend dinner?**")
        st.caption("Enter how many are Vegetarian and how many are Non-Vegetarian. Mixed families can fill both.")
        a, b = st.columns(2)
        D["veg"] = int(a.number_input("🥦 Vegetarian", 0, 50, 0, key="veg_n"))
        D["nonveg"] = int(b.number_input("🍗 Non-Veg", 0, 50, 0, key="nonveg_n"))
        D["count"] = D["veg"] + D["nonveg"]
        if D["count"]:
            D["food"] = food_label(D["veg"], D["nonveg"])
        st.markdown(f'<span class="pill ok">Total dinner members: {D["count"]}</span>', unsafe_allow_html=True)
    note("Dinner charges will be collected separately. The per-person price will be communicated later.")

    st.markdown("### 🏪 Want to set up a stall?")
    st.caption("Optional. If you would like to run a stall at the celebration, tell us here.")
    sans = st.radio("Stall", ["🙅 No stall", "🏪 Yes, I want a stall"], index=1 if D.get("stall") else 0,
                    label_visibility="collapsed")
    D["stall"] = sans.startswith("🏪")
    D["stall_type"], D["stall_details"] = None, None
    if D["stall"]:
        D["stall_type"] = st.selectbox("Stall type", STALL_TYPES, index=None, placeholder="Select stall type")
        D["stall_details"] = " ".join(st.text_area("What will you offer? (short description)", max_chars=200,
                                                   placeholder="e.g. Homemade snacks and tea").split()) or None
        note("The committee will contact you to confirm stall details.")

    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        go(2)
    if c2.button("Next →", type="primary"):
        if D["dinner"] and D["count"] < 1:
            err("Please enter at least 1 dinner member (Vegetarian or Non-Veg).")
        elif D["stall"] and not D["stall_type"]:
            err("Please select a stall type, or choose 'No stall'.")
        else:
            go(4)

# ---------------- step 4: confirm ----------------
elif S.step == 4:
    st.markdown("### ✅ Confirm Registration")
    rows = [("House head", D["name"]), ("Mobile", D.get("mobile") or "—"), ("Block", D["block"]), ("Wing", D["wing"]),
            ("House Number", D["house"]),
            ("Celebration contribution", f"₹{pay.AMOUNT}"),
            ("Payment", "Screenshot uploaded – pending verification" if D["paid"] == "yes" else "Not paid yet"),
            ("Dinner (31 Dec 2026)", "Yes" if D["dinner"] else "No"),
            ("Dinner members", D["count"] if D["dinner"] else 0)]
    if D["dinner"]:
        rows.append(("Vegetarian / Non-Veg", f"{D['veg']} / {D['nonveg']}"))
    rows.append(("Stall", f"Yes – {D['stall_type']}" if D.get("stall") else "No"))
    st.markdown('<div class="card">' + "".join(f'<div class="sumrow"><span>{k}</span><b>{v}</b></div>' for k, v in rows) + "</div>",
                unsafe_allow_html=True)
    c1, c2 = st.columns(2)
    if c1.button("← Back"):
        go(3)
    if c2.button("SUBMIT REGISTRATION", type="primary", disabled=S.get("busy", False)):
        S.busy = True
        try:
            shot = db.upload_screenshot(D["shot"]) if D.get("shot") else None
            ok, res = db.submit_registration({**D, "screenshot": shot, "utr": None})
        except ValueError as e:
            ok, res = False, str(e)
        S.busy = False
        if ok:
            if D["paid"] == "yes":
                notify.notify_paid(res, D, D["shot"].getvalue() if D.get("shot") else None)
            elif D.get("stall"):
                notify.notify_stall(res, D)
            S.done = {"no": res, "name": D["name"], "block": D["block"], "wing": D["wing"], "house": D["house"], "paid": D["paid"]}
            st.rerun()
        else:
            err(res)