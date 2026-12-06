"""Simple admin dashboard. Entry point: admin_app.py"""
import io
import json
import re
import time

import pandas as pd
import plotly.express as px
import streamlit as st

import database as db
from theme import err, note, ok

GOLD = ["#D4AF37", "#F6E2A0", "#3B6FE0", "#8FA0D0"]
STALL_TYPES = ["Food", "Games", "Crafts / Shopping", "Other"]


def _login():
    st.markdown("<h2 style='text-align:center'>🔐 Admin Login</h2>", unsafe_allow_html=True)
    if time.time() < st.session_state.get("lock_until", 0):
        err("Too many attempts. Try again in a few minutes.")
        return
    u = st.text_input("Username")
    p = st.text_input("Password", type="password")
    if st.button("Login", type="primary"):
        user = db.verify_admin(u, p)
        if user:
            st.session_state.admin = {"username": user["username"], "role": user["role"]}
            st.session_state.fails = 0
            st.rerun()
        st.session_state.fails = st.session_state.get("fails", 0) + 1
        if st.session_state.fails >= 5:
            st.session_state.lock_until = time.time() + 300
        err("Wrong username or password.")


def _kpi(col, label, value):
    col.markdown(f'<div class="kpi"><b>{value}</b><span>{label}</span></div>', unsafe_allow_html=True)


def _clean(df):
    """Excel-safe: no timezone-aware datetimes, no dict/list cells."""
    df = df.copy()
    for c in df.columns:
        if pd.api.types.is_datetime64_any_dtype(df[c]) and getattr(df[c].dt, "tz", None) is not None:
            df[c] = df[c].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
        elif df[c].dtype == object:
            df[c] = df[c].map(lambda x: json.dumps(x, default=str) if isinstance(x, (dict, list)) else x)
    return df


def _export(df, name):
    df = _clean(df)
    c1, c2 = st.columns(2)
    c1.download_button("⬇ CSV", df.to_csv(index=False).encode(), f"{name}.csv", "text/csv", key=f"csv_{name}")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name=name[:30])
    c2.download_button("⬇ Excel", buf.getvalue(), f"{name}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key=f"xl_{name}")


def _style(fig):
    fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      margin=dict(l=10, r=10, t=40, b=10))
    return fig


def _s(x):
    """Text value or empty string (database NULLs arrive as NaN in pandas)."""
    return x if isinstance(x, str) else ""


def _label(r):
    return f"{r['block']}-{r['wing']}-{r['house_number']} · {_s(r.get('house_head_name')) or 'no name'} · {r['registration_number']}"


def _payment_card(r, me, can_verify, can_edit):
    flat = f"{r['block']}-{r['wing']}-{r['house_number']}"
    icon = {"Pending Verification": "🟡", "Verified": "🟢", "Rejected": "🔴", "Not Paid": "⚪"}[r["payment_status"]]
    with st.expander(f"{icon} Flat {flat} · {r['payment_status']}"):
        st.write(f"**House head:** {_s(r.get('house_head_name')) or '—'}")
        st.write(f"**Mobile:** {_s(r.get('mobile_number')) or '—'}")
        st.write(f"**Reg No:** {r['registration_number']}")
        dinner = f"Yes – {r['dinner_member_count']} (Veg {r['vegetarian_count']} / Non-veg {r['non_vegetarian_count']})" \
            if r["dinner_attending"] else "No"
        st.write(f"**Dinner:** {dinner}")
        if r.get("wants_stall"):
            st.write(f"**Stall:** {_s(r.get('stall_type'))} – {_s(r.get('stall_details')) or 'no details'}")
        if isinstance(r.get("payment_screenshot_url"), str):
            url = db.signed_url(r["payment_screenshot_url"])
            if url:
                st.image(url, width=260, caption="Payment screenshot")
        else:
            note("No payment screenshot uploaded.")
        if can_verify and r["payment_status"] != "Not Paid":
            a, b = st.columns(2)
            if a.button("✅ Verify", key=f"v_{r['id']}"):
                db.set_payment_status(r, "Verified", me["username"])
                st.rerun()
            if b.button("❌ Reject", key=f"r_{r['id']}"):
                db.set_payment_status(r, "Rejected", me["username"])
                st.rerun()
        st.caption("To modify or delete this entry, use the Registrations tab.")


def _modify_section(df, v, apts, me, pk):
    st.markdown("#### ✏️ Modify an entry")
    st.caption("Pick a house from the list above (filtered by block / wing), then change anything.")
    if "modified_msg" in st.session_state:
        ok(st.session_state.pop("modified_msg"))
    opts = v.sort_values(["block", "wing", "house_number"])
    labels = {r["id"]: _label(r) for _, r in opts.iterrows()}
    pick_key = f"mod_pick_{pk}"
    mpick = st.selectbox("Select house to modify", list(labels.keys()), format_func=lambda i: labels[i],
                         index=None, placeholder="Select a house", key=pick_key)
    if not mpick:
        return
    cur = df[df.id == mpick].iloc[0].to_dict()
    k = mpick
    name = st.text_input("House head name", value=_s(cur.get("house_head_name")), max_chars=60, key=f"m_name_{k}")
    mobile = st.text_input("Mobile number", value=_s(cur.get("mobile_number")), max_chars=15, key=f"m_mob_{k}")
    cur_flat = (cur["block"], cur["wing"], cur["house_number"])
    taken = set(zip(df.block, df.wing, df.house_number))
    free = [t for t in zip(apts.block, apts.wing, apts.house_number) if t not in taken]
    flats = [cur_flat] + sorted(free, key=lambda t: (t[0], t[1], int(t[2])))
    flat = st.selectbox("Flat", flats, key=f"m_flat_{k}",
                        format_func=lambda t: f"{t[0]}-{t[1]}-{t[2]}" + (" (current)" if t == cur_flat else " (free)"))
    status = st.selectbox("Payment status", db.STATUSES, index=db.STATUSES.index(cur["payment_status"]), key=f"m_pay_{k}")
    dn = st.radio("Dinner", ["Yes", "No"], index=0 if cur["dinner_attending"] else 1, horizontal=True, key=f"m_dn_{k}")
    attending = dn == "Yes"
    vg = nv = 0
    if attending:
        a, b = st.columns(2)
        vg = int(a.number_input("Veg plates", 0, 100, int(cur["vegetarian_count"]), key=f"m_vg_{k}"))
        nv = int(b.number_input("Non-veg plates", 0, 100, int(cur["non_vegetarian_count"]), key=f"m_nv_{k}"))
    sn = st.radio("Stall", ["No", "Yes"], index=1 if cur.get("wants_stall") else 0, horizontal=True, key=f"m_sn_{k}")
    stall = sn == "Yes"
    stype = sdet = None
    if stall:
        cst = cur.get("stall_type")
        stype = st.selectbox("Stall type", STALL_TYPES, index=STALL_TYPES.index(cst) if cst in STALL_TYPES else None,
                             placeholder="Select stall type", key=f"m_st_{k}")
        sdet = " ".join(st.text_area("Stall details", value=_s(cur.get("stall_details")), max_chars=200,
                                     key=f"m_sd_{k}").split()) or None
    if st.button("💾 Save changes", type="primary", key=f"m_save_{k}"):
        nm = " ".join(name.split())
        if len(nm) < 2 or not re.fullmatch(r"[A-Za-z][A-Za-z .'\-]{1,59}", nm):
            err("Enter a valid house head name (letters only, at least 2 characters).")
        elif mobile.strip() and not db.valid_mobile(db.clean_mobile(mobile)):
            err("Enter a valid 10-digit mobile number, or leave it empty.")
        elif attending and vg + nv < 1:
            err("Enter at least 1 plate, or set Dinner to No.")
        elif stall and not stype:
            err("Select a stall type, or set Stall to No.")
        else:
            ch = {"house_head_name": nm, "mobile_number": db.clean_mobile(mobile) or None, "block": flat[0],
                  "wing": flat[1], "house_number": flat[2],
                  "wants_stall": stall, "stall_type": stype if stall else None,
                  "stall_details": sdet if stall else None}
            if attending:
                ch.update(dinner_attending=True,
                          food_preference="Both" if (vg and nv) else ("Vegetarian" if vg else "Non-Vegetarian"),
                          vegetarian_count=vg, non_vegetarian_count=nv, dinner_member_count=vg + nv)
            else:
                ch.update(dinner_attending=False, food_preference=None, vegetarian_count=0,
                          non_vegetarian_count=0, dinner_member_count=0)
            try:
                db.update_registration(cur, ch, me["username"])
                if status != cur["payment_status"]:
                    db.set_payment_status(cur, status, me["username"])
            except Exception as e:
                err(f"Could not save changes. {getattr(e, 'message', e)}")
            else:
                st.session_state["modified_msg"] = f"Updated {labels[mpick]}."
                st.session_state.pop(pick_key, None)
                st.rerun()


def _delete_section(df, v, me, pk):
    st.markdown("#### 🗑️ Delete a house entry")
    st.caption("Deleting frees the flat, so the resident can register again with correct details.")
    if "deleted_msg" in st.session_state:
        ok(st.session_state.pop("deleted_msg"))
    opts = v.sort_values(["block", "wing", "house_number"])
    labels = {r["id"]: _label(r) for _, r in opts.iterrows()}
    pick_key, conf_key = f"del_pick_{pk}", f"del_confirm_{pk}"
    pick = st.selectbox("Select house to delete", list(labels.keys()), format_func=lambda i: labels[i],
                        index=None, placeholder="Select a house to delete", key=pick_key)
    if pick:
        sel = df[df.id == pick].iloc[0].to_dict()
        note(f"Delete <b>{labels[pick]}</b>? This cannot be undone.")
        if st.checkbox("Yes, delete this entry", key=conf_key) and st.button("🗑️ Delete entry", key=f"del_go_{pk}"):
            db.delete_registration(sel, me["username"])
            st.session_state["deleted_msg"] = f"Deleted {labels[pick]}. The flat can register again."
            for k_ in (pick_key, conf_key):
                st.session_state.pop(k_, None)
            st.rerun()


def render():
    if not isinstance(st.session_state.get("admin"), dict):
        _login()
        return
    me = st.session_state.admin
    can_verify = me["role"] in ("superadmin", "verifier")
    can_edit = me["role"] == "superadmin"

    top = st.columns([3, 1, 1])
    top[0].markdown(f"**{me['username']}**")
    if top[1].button("↻"):
        st.rerun()
    if top[2].button("Exit"):
        del st.session_state["admin"]
        st.rerun()

    apts = db.apartments()
    df = db.registrations_df()
    cols = ["id", "registration_number", "block", "wing", "house_number", "payment_status", "dinner_attending",
            "food_preference", "dinner_member_count", "vegetarian_count", "non_vegetarian_count",
            "contribution_amount", "payment_screenshot_url", "created_at", "house_head_name",
            "wants_stall", "stall_type", "stall_details", "mobile_number"]
    if df.empty:
        df = pd.DataFrame(columns=cols)
    ver = df[df.payment_status == "Verified"]
    din = df[df.dinner_attending == True]  # noqa: E712

    t1, t2, t3, t4 = st.tabs(["🏠 Overview", "💳 Payments", "📋 Registrations", "📑 Reports"])

    # ---------- Overview ----------
    with t1:
        k = [("Registered flats", len(df)), ("Flats yet to register", max(len(apts) - len(df), 0)),
             ("Verified collection", f"₹{int(ver.contribution_amount.sum()) if len(ver) else 0}"),
             ("Payments to verify", int((df.payment_status == "Pending Verification").sum())),
             ("Not paid yet", int((df.payment_status == "Not Paid").sum())),
             ("Dinner members", int(din.dinner_member_count.sum())),
             ("Vegetarian", int(din.vegetarian_count.sum())),
             ("Non-Vegetarian", int(din.non_vegetarian_count.sum())),
             ("Stall requests", int((df.wants_stall == True).sum()))]  # noqa: E712
        for i in range(0, len(k), 2):
            c = st.columns(2)
            for col, (l, v_) in zip(c, k[i:i + 2]):
                _kpi(col, l, v_)
        st.caption("Collection counts only payments you have verified.")
        if len(df):
            with st.expander("📈 Charts"):
                ps = df.payment_status.value_counts().reset_index()
                ps.columns = ["status", "count"]
                st.plotly_chart(_style(px.pie(ps, names="status", values="count", hole=.5, title="Payment status",
                                              color_discrete_sequence=GOLD)), use_container_width=True)
                pie = pd.DataFrame({"type": ["Vegetarian", "Non-Veg"],
                                    "members": [int(din.vegetarian_count.sum()), int(din.non_vegetarian_count.sum())]})
                st.plotly_chart(_style(px.pie(pie, names="type", values="members", hole=.5, title="Dinner",
                                              color_discrete_sequence=GOLD)), use_container_width=True)
                g = df.groupby(["block", "wing"]).size().reset_index(name="n")
                g["flat_group"] = g.block + g.wing
                st.plotly_chart(_style(px.bar(g, x="flat_group", y="n", title="Registrations by block/wing",
                                              color_discrete_sequence=GOLD)), use_container_width=True)

    # ---------- Payments ----------
    with t2:
        c = st.columns(2)
        pb = c[0].selectbox("Block", ["All"] + (sorted(df.block.unique()) if len(df) else []), key="pay_block")
        pw_opts = sorted(df[df.block == pb].wing.unique()) if (pb != "All" and len(df)) else (sorted(df.wing.unique()) if len(df) else [])
        pw = c[1].selectbox("Wing", ["All"] + pw_opts, key=f"pay_wing_{pb}")
        choice = st.radio("Show", ["Pending Verification", "Not Paid", "Verified", "Rejected"], horizontal=True)
        sub = df[df.payment_status == choice]
        if pb != "All":
            sub = sub[sub.block == pb]
        if pw != "All":
            sub = sub[sub.wing == pw]
        sub = sub.sort_values(["block", "wing", "house_number"])
        if sub.empty:
            note(f"No registrations with status: {choice}")
        for _, r in sub.head(50).iterrows():
            _payment_card(r.to_dict(), me, can_verify, can_edit)
        if not can_verify:
            note("Your login can view only. It cannot verify payments.")

    # ---------- Registrations ----------
    with t3:
        c = st.columns(2)
        fb = c[0].selectbox("Block", ["All"] + (sorted(df.block.unique()) if len(df) else []), key="reg_block")
        fw_opts = sorted(df[df.block == fb].wing.unique()) if (fb != "All" and len(df)) else (sorted(df.wing.unique()) if len(df) else [])
        fw = c[1].selectbox("Wing", ["All"] + fw_opts, key=f"reg_wing_{fb}")
        q = st.text_input("Search house number, name or mobile")
        c = st.columns(2)
        fp = c[0].selectbox("Payment", ["All"] + db.STATUSES)
        fd = c[1].selectbox("Dinner", ["All", "Yes", "No"])
        v = df.copy()
        if fb != "All":
            v = v[v.block == fb]
        if fw != "All":
            v = v[v.wing == fw]
        if q:
            qq = q.strip()
            v = v[v.house_number.str.contains(qq, na=False) | v.house_head_name.fillna("").str.contains(qq, case=False)
                  | v.mobile_number.fillna("").astype(str).str.contains(qq)]
        if fp != "All":
            v = v[v.payment_status == fp]
        if fd != "All":
            v = v[v.dinner_attending == (fd == "Yes")]
        v = v.sort_values(["block", "wing", "house_number"])
        st.caption(f"Showing {len(v)} of {len(df)} registrations"
                   + (f" · Block {fb}" if fb != "All" else "") + (f" · Wing {fw}" if fw != "All" else ""))
        show = pd.DataFrame({"Name": v.house_head_name, "Mobile": v.mobile_number, "Block": v.block, "Wing": v.wing, "House": v.house_number,
                             "Payment": v.payment_status,
                             "Dinner": v.dinner_attending.map({True: "Yes", False: "No"}), "Food": v.food_preference,
                             "Members": v.dinner_member_count})
        st.dataframe(show, use_container_width=True, hide_index=True)
        _export(v.drop(columns=["id"], errors="ignore"), "dra_urbania_registrations")

        if can_edit:
            if v.empty:
                note("No entries match the filters, so there is nothing to modify or delete.")
            else:
                pk = f"{fb}_{fw}_{fp}_{fd}_{q}"
                _modify_section(df, v, apts, me, pk)
                _delete_section(df, v, me, pk)

    # ---------- Reports ----------
    with t4:
        st.markdown("#### 🧱 Block-wise status")
        tot = apts.groupby(["block", "wing"]).size().reset_index(name="flats")
        if len(df):
            g = df.groupby(["block", "wing"]).agg(
                registered=("id", "count"),
                verified=("payment_status", lambda s: int((s == "Verified").sum())),
                pending=("payment_status", lambda s: int((s == "Pending Verification").sum())),
                plates=("dinner_member_count", "sum")).reset_index()
            bwv = tot.merge(g, how="left", on=["block", "wing"]).fillna(0)
        else:
            bwv = tot.assign(registered=0, verified=0, pending=0, plates=0)
        bwv["yet_to_register"] = bwv["flats"] - bwv["registered"]
        for c_ in ("registered", "verified", "pending", "plates", "yet_to_register"):
            bwv[c_] = bwv[c_].astype(int)
        st.dataframe(bwv, use_container_width=True, hide_index=True)
        _export(bwv, "blockwise_status")

        st.markdown("#### 🍽️ Dinner summary")
        if len(din):
            bw = din.groupby(["block", "wing"]).agg(families=("id", "count"), members=("dinner_member_count", "sum"),
                                                    veg=("vegetarian_count", "sum"),
                                                    non_veg=("non_vegetarian_count", "sum")).reset_index()
            st.dataframe(bw, use_container_width=True, hide_index=True)
            _export(bw, "dinner_summary")
        else:
            note("No dinner registrations yet.")
        st.markdown("#### 🏪 Stall requests")
        stalls = df[df.wants_stall == True]  # noqa: E712
        if len(stalls):
            sv = pd.DataFrame({"Name": stalls.house_head_name, "Block": stalls.block, "Wing": stalls.wing,
                               "House": stalls.house_number, "Type": stalls.stall_type, "Details": stalls.stall_details})
            st.dataframe(sv, use_container_width=True, hide_index=True)
            _export(sv, "stall_requests")
        else:
            note("No stall requests yet.")
        st.markdown("#### ⏳ Flats yet to register")
        keys = set(zip(df.block, df.wing, df.house_number))
        un = apts[[(b, w, h) not in keys for b, w, h in zip(apts.block, apts.wing, apts.house_number)]]
        st.dataframe(un, use_container_width=True, hide_index=True)
        _export(un, "flats_yet_to_register")
        st.markdown("#### 🗄️ Raw database tables")
        t = st.selectbox("Table", db.ALL_TABLES)
        raw = db.table_df(t)
        if len(raw):
            st.dataframe(raw, use_container_width=True, hide_index=True)
            _export(raw, f"dra_{t}")
        else:
            note("No rows yet.")