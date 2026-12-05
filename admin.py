"""Password-protected admin dashboard. Entry point: admin_app.py"""
import io
import json
import time

import pandas as pd
import plotly.express as px
import streamlit as st

import database as db

GOLD = ["#D4AF37", "#F6E2A0", "#3B6FE0", "#8FA0D0"]


def _login():
    st.markdown("<h2 style='text-align:center'>🔐 Admin Login</h2>", unsafe_allow_html=True)
    if time.time() < st.session_state.get("lock_until", 0):
        st.error("Too many attempts. Try again in a few minutes.")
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
        st.error("Invalid credentials.")


def _kpi(col, label, value):
    col.markdown(f'<div class="kpi"><b>{value}</b><span>{label}</span></div>', unsafe_allow_html=True)


def _clean(df):
    """Make a dataframe safe for Excel: no timezone-aware datetimes, no dict/list cells."""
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
    c1.download_button("⬇ CSV", df.to_csv(index=False).encode(), f"{name}.csv", "text/csv")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as w:
        df.to_excel(w, index=False, sheet_name=name[:30])
    c2.download_button("⬇ Excel", buf.getvalue(), f"{name}.xlsx",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def render():
    if "admin" not in st.session_state or not isinstance(st.session_state.get("admin"), dict):
        _login()
        return
    me = st.session_state.admin
    role = me["role"]
    can_verify = role in ("superadmin", "verifier")
    can_edit = role == "superadmin"
    top = st.columns([3, 1, 1])
    top[0].markdown(f"**{me['username']}** · {role}")
    if top[1].button("↻"):
        st.rerun()
    if top[2].button("Logout"):
        del st.session_state["admin"]
        st.rerun()

    apts = db.apartments()
    df = db.registrations_df()
    if df.empty:
        df = pd.DataFrame(columns=["id", "block", "wing", "house_number", "payment_status", "dinner_attending",
                                   "food_preference", "dinner_member_count", "vegetarian_count",
                                   "non_vegetarian_count", "contribution_amount", "created_at"])
    ver = df[df.payment_status == "Verified"]
    din = df[df.dinner_attending == True]  # noqa: E712
    tabs = st.tabs(["📊 Dashboard", "📋 Registrations", "🍽️ Dinner", "⏳ Pending", "🧾 Audit", "🗄️ All Data"])

    # ---- dashboard
    with tabs[0]:
        k = [("Total Apartments", len(apts)), ("Registrations", len(df)),
             ("Verified Collections", f"₹{int(ver.contribution_amount.sum()) if len(ver) else 0}"),
             ("Pending Payments", int((df.payment_status == "Pending Verification").sum())),
             ("Verified Payments", len(ver)), ("Not Paid / Rejected", int(df.payment_status.isin(["Not Paid", "Rejected"]).sum())),
             ("Dinner Participants", int(din.dinner_member_count.sum())),
             ("Vegetarian", int(din.vegetarian_count.sum())), ("Non-Vegetarian", int(din.non_vegetarian_count.sum())),
             ("Families Not Joining", int((df.dinner_attending == False).sum())),  # noqa: E712
             ("Apartments Yet to Register", max(len(apts) - len(df), 0))]
        for i in range(0, len(k), 2):
            cols = st.columns(2)
            for c, (l, v) in zip(cols, k[i:i + 2]):
                _kpi(c, l, v)
        st.caption("Verified collections count only admin-verified payments; pending claims are shown separately.")
        if len(df):
            g = df.groupby(["block", "wing"]).size().reset_index(name="registrations")
            g["flat_group"] = "Block " + g.block + " · Wing " + g.wing
            st.plotly_chart(px.bar(g, x="flat_group", y="registrations", color_discrete_sequence=GOLD, title="Registrations by block/wing"),
                            use_container_width=True)
            pie = pd.DataFrame({"type": ["Vegetarian", "Non-Vegetarian"],
                                "members": [int(din.vegetarian_count.sum()), int(din.non_vegetarian_count.sum())]})
            st.plotly_chart(px.pie(pie, names="type", values="members", hole=.5, color_discrete_sequence=GOLD, title="Dinner preference"),
                            use_container_width=True)
            ps = df.payment_status.value_counts().reset_index()
            ps.columns = ["status", "count"]
            st.plotly_chart(px.bar(ps, x="status", y="count", color="status", title="Payment status",
                                   color_discrete_sequence=GOLD), use_container_width=True)

    # ---- registrations
    with tabs[1]:
        q = st.text_input("Search house number")
        c = st.columns(2)
        fb = c[0].multiselect("Block", sorted(df.block.unique()) if len(df) else [])
        fw = c[1].multiselect("Wing", sorted(df.wing.unique()) if len(df) else [])
        fp = st.multiselect("Payment status", db.STATUSES)
        c = st.columns(2)
        fd = c[0].selectbox("Dinner", ["All", "Yes", "No"])
        ff = c[1].selectbox("Food", ["All", "Vegetarian", "Non-Vegetarian", "Both"])
        asc = st.checkbox("Oldest first")
        v = df.copy()
        if q: v = v[v.house_number.str.contains(q.strip(), na=False)]
        if fb: v = v[v.block.isin(fb)]
        if fw: v = v[v.wing.isin(fw)]
        if fp: v = v[v.payment_status.isin(fp)]
        if fd != "All": v = v[v.dinner_attending == (fd == "Yes")]
        if ff != "All": v = v[v.food_preference == ff]
        v = v.sort_values("created_at", ascending=asc)
        show = v.rename(columns={"block": "Block", "wing": "Wing", "house_number": "House", "payment_status": "Payment",
                                 "food_preference": "Food", "dinner_member_count": "Members"})
        show["Dinner"] = v.dinner_attending.map({True: "Yes", False: "No"})
        st.dataframe(show[["Block", "Wing", "House", "Payment", "Dinner", "Food", "Members"]], use_container_width=True, hide_index=True)
        _export(df.drop(columns=["id"], errors="ignore"), "dra_urbania_registrations")

        if len(v):
            st.markdown("#### Registration details")
            pick = st.selectbox("Select", v.registration_number.tolist(),
                                format_func=lambda n: f"{n} · {v[v.registration_number == n].iloc[0].block}-{v[v.registration_number == n].iloc[0].wing}-{v[v.registration_number == n].iloc[0].house_number}")
            reg = v[v.registration_number == pick].iloc[0].to_dict()
            st.json({k2: str(x) for k2, x in reg.items() if k2 != "id"}, expanded=False)
            if reg.get("payment_screenshot_url"):
                url = db.signed_url(reg["payment_screenshot_url"])
                if url: st.image(url, width=260, caption="Payment screenshot (link expires in 5 min)")
            a, b = st.columns(2)
            has_utr = reg["payment_status"] != "Not Paid"
            if a.button("✅ Verify payment", disabled=not (can_verify and has_utr)):
                db.set_payment_status(reg, "Verified", me["username"]); st.rerun()
            if b.button("❌ Reject payment", disabled=not (can_verify and has_utr)):
                db.set_payment_status(reg, "Rejected", me["username"]); st.rerun()
            if not can_verify:
                st.caption("Your role cannot verify payments.")
            if can_edit:
                with st.expander("✏️ Edit dinner details"):
                    dn = st.checkbox("Attending dinner", bool(reg["dinner_attending"]))
                    vg = st.number_input("Veg members", 0, 100, int(reg["vegetarian_count"]))
                    nv = st.number_input("Non-veg members", 0, 100, int(reg["non_vegetarian_count"]))
                    if st.button("Save changes"):
                        if dn and vg + nv < 1:
                            st.error("Need at least 1 member.")
                        else:
                            fo = "Both" if (vg and nv) else ("Vegetarian" if vg else "Non-Vegetarian")
                            ch = ({"dinner_attending": True, "food_preference": fo, "vegetarian_count": vg,
                                   "non_vegetarian_count": nv, "dinner_member_count": vg + nv} if dn else
                                  {"dinner_attending": False, "food_preference": None, "vegetarian_count": 0,
                                   "non_vegetarian_count": 0, "dinner_member_count": 0})
                            db.update_registration(reg, ch, me["username"]); st.rerun()

    # ---- dinner
    with tabs[2]:
        k = [("Families attending", len(din)), ("Total members", int(din.dinner_member_count.sum())),
             ("Veg members", int(din.vegetarian_count.sum())), ("Non-veg members", int(din.non_vegetarian_count.sum())),
             ("Mixed families", int((din.food_preference == "Both").sum())),
             ("Not attending", int((df.dinner_attending == False).sum()))]  # noqa: E712
        for i in range(0, 6, 2):
            cols = st.columns(2)
            for c, (l, x) in zip(cols, k[i:i + 2]): _kpi(c, l, x)
        if len(din):
            bw = din.groupby(["block", "wing"]).agg(families=("id", "count"), members=("dinner_member_count", "sum"),
                                                    veg=("vegetarian_count", "sum"), non_veg=("non_vegetarian_count", "sum")).reset_index()
            st.dataframe(bw, use_container_width=True, hide_index=True)
            _export(bw, "dinner_summary")

    # ---- pending
    with tabs[3]:
        reg_keys = set(zip(df.block, df.wing, df.house_number))
        un = apts[[(b, w, h) not in reg_keys for b, w, h in zip(apts.block, apts.wing, apts.house_number)]]
        pp = df[df.payment_status.isin(["Not Paid", "Pending Verification"])][["block", "wing", "house_number", "payment_status"]]
        st.metric("Registered flats", len(df)); st.metric("Unregistered flats", len(un)); st.metric("Payment pending / unpaid", len(pp))
        st.caption("Dinner choice is mandatory at registration, so there are no dinner-pending flats.")
        st.markdown("**Unregistered flats**"); st.dataframe(un, use_container_width=True, hide_index=True)
        st.markdown("**Payment pending / unpaid**"); st.dataframe(pp, use_container_width=True, hide_index=True)
        pend = pd.concat([un.assign(reason="Not registered"), pp.assign(reason=pp.payment_status).drop(columns="payment_status")])
        _export(pend, "pending_registrations")

    # ---- audit
    with tabs[4]:
        a = db.audit_df()
        st.dataframe(a, use_container_width=True, hide_index=True) if len(a) else st.info("No admin changes yet.")

    # ---- all data (raw database view)
    with tabs[5]:
        t = st.selectbox("Database table", db.ALL_TABLES)
        raw = db.table_df(t)
        st.caption(f"{len(raw)} rows in `{t}` (live from Supabase)")
        if len(raw):
            st.dataframe(raw, use_container_width=True, hide_index=True)
            _export(raw, f"dra_{t}")
        else:
            st.info("No rows yet.")
        if t == "registrations" and len(raw):
            st.markdown("**Payment screenshots**")
            withshot = raw[raw.payment_screenshot_url.notna()]
            st.caption(f"{len(withshot)} of {len(raw)} registrations have a screenshot.")
            for _, r in withshot.head(20).iterrows():
                url = db.signed_url(r["payment_screenshot_url"])
                if url:
                    st.image(url, width=200, caption=f"{r['registration_number']} · {r['block']}-{r['wing']}-{r['house_number']}")