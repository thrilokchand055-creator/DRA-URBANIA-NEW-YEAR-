"""SEPARATE admin app. Deploy as its own Streamlit Cloud app with main file admin_app.py (same secrets)."""
import streamlit as st

st.set_page_config(page_title="DRA Urbania · Admin", page_icon="🔐", layout="centered", initial_sidebar_state="collapsed")

import admin
import theme

theme.inject()
st.markdown("<style>.block-container{max-width:720px}</style>", unsafe_allow_html=True)
admin.render()