"""SEPARATE admin app. Deploy as its own Streamlit Cloud app with main file admin_app.py (same secrets)."""
import traceback

import streamlit as st

st.set_page_config(page_title="DRA Urbania · Admin", page_icon="🔐", layout="centered", initial_sidebar_state="collapsed")

try:
    import theme
    theme.inject()
    st.markdown("<style>.block-container{max-width:720px}</style>", unsafe_allow_html=True)
    import admin
    admin.render()
except Exception:
    st.markdown("### ⚠️ Admin app error")
    st.code(traceback.format_exc())