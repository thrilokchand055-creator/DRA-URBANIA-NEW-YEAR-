import streamlit as st

CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:wght@600;800&family=Poppins:wght@400;500;600&display=swap');
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {display:none !important;}
header[data-testid="stHeader"] {background:transparent;}
html, body, [class*="css"], .stApp {font-family:'Poppins',sans-serif;}
.stApp {background:
  radial-gradient(1px 1px at 20% 30%, #f6e2a0 50%, transparent 51%),
  radial-gradient(1.5px 1.5px at 70% 20%, #fff 50%, transparent 51%),
  radial-gradient(1px 1px at 85% 70%, #f6e2a0 50%, transparent 51%),
  radial-gradient(1px 1px at 10% 80%, #fff 50%, transparent 51%),
  linear-gradient(160deg,#050b1f 0%,#0b1a45 55%,#12275f 100%); background-attachment:fixed;}
.block-container {max-width:560px; padding:1rem 1rem 4rem;}
h1,h2,h3 {font-family:'Playfair Display',serif !important; color:#f6e2a0 !important;}
.card {background:linear-gradient(145deg,rgba(255,255,255,.07),rgba(255,255,255,.02)); border:1px solid rgba(212,175,55,.35);
  border-radius:20px; padding:18px; margin:12px 0; box-shadow:0 8px 24px rgba(0,0,0,.35);}
.gold {color:#f6e2a0;} .muted {color:#b8c4e6; font-size:.85rem;}
.hero {text-align:center; padding:10px 0 4px;}
.hero .brand {letter-spacing:.35em; font-size:.95rem; color:#fff;}
.hero .year {font-family:'Playfair Display',serif; font-weight:800; font-size:3.6rem; line-height:1.1;
  background:linear-gradient(180deg,#fff2b8,#d4af37 60%,#a67c00); -webkit-background-clip:text; color:transparent;}
.hero .tag {color:#f6e2a0; font-style:italic;}
.price {font-family:'Playfair Display',serif; font-size:4rem; font-weight:800; text-align:center; color:#f6e2a0; line-height:1;}
.steps {display:flex; gap:6px; margin:6px 0 14px;}
.steps div {flex:1; text-align:center; font-size:.68rem; color:#8fa0d0; border-top:4px solid #22356e; padding-top:5px;}
.steps div.on {color:#f6e2a0; border-color:#d4af37;} .steps div.done {color:#8fe3a8; border-color:#3ecf71;}
.pill {display:inline-block; padding:4px 12px; border-radius:99px; font-size:.8rem; font-weight:600;}
.warn {background:rgba(255,193,7,.15); color:#ffd54f; border:1px solid #ffc107;}
.ok {background:rgba(62,207,113,.15); color:#6ee79a; border:1px solid #3ecf71;}
.bad {background:rgba(255,82,82,.15); color:#ff8a80; border:1px solid #ff5252;}
.sumrow {display:flex; justify-content:space-between; padding:7px 0; border-bottom:1px dashed rgba(212,175,55,.25);}
.sumrow span:first-child {color:#b8c4e6;}
.paybtn {display:block; text-align:center; text-decoration:none !important; background:linear-gradient(180deg,#f6e2a0,#d4af37);
  color:#0b1a45 !important; font-weight:700; padding:14px; border-radius:14px; margin:10px 0; font-size:1.05rem;}
.kpi {background:linear-gradient(145deg,#12275f,#0b1a45); border:1px solid rgba(212,175,55,.4); border-radius:16px; padding:14px; text-align:center; margin-bottom:10px;}
.kpi b {display:block; font-size:1.7rem; color:#f6e2a0; font-family:'Playfair Display',serif;} .kpi span {font-size:.75rem; color:#b8c4e6;}
div.stButton>button, div.stDownloadButton>button {border-radius:14px; min-height:3rem; font-weight:600; width:100%; border:1px solid #d4af37;}
div.stButton>button[kind="primary"] {background:linear-gradient(180deg,#f6e2a0,#d4af37); color:#0b1a45; border:none; font-size:1.05rem;}
[data-testid="stRadio"] [role="radiogroup"] {gap:8px;}
[data-testid="stRadio"] label {background:rgba(255,255,255,.06); border:1px solid rgba(212,175,55,.4); border-radius:14px; padding:12px 14px; width:100%;}
[data-testid="stRadio"] label:has(input:checked) {background:rgba(212,175,55,.22); border-color:#f6e2a0;}
.fw {position:relative; height:150px; overflow:hidden;}
.fw i {position:absolute; width:6px; height:6px; border-radius:50%; background:#f6e2a0; opacity:0;
  animation:burst 3s ease-out infinite; box-shadow:0 -30px #f6e2a0,0 30px #fff,30px 0 #d4af37,-30px 0 #f6e2a0,21px 21px #fff,-21px -21px #d4af37,21px -21px #f6e2a0,-21px 21px #fff;}
.fw i:nth-child(1){left:18%;top:45%} .fw i:nth-child(2){left:50%;top:30%;animation-delay:1s} .fw i:nth-child(3){left:82%;top:50%;animation-delay:2s}
@keyframes burst {0%{transform:scale(.1);opacity:1} 70%{opacity:1} 100%{transform:scale(1.6);opacity:0}}
.check {width:84px; height:84px; margin:10px auto; border-radius:50%; background:#3ecf71; color:#fff; font-size:3rem; line-height:84px; text-align:center; animation:pop .5s ease-out;}
@keyframes pop {0%{transform:scale(0)} 80%{transform:scale(1.15)} 100%{transform:scale(1)}}
@media (prefers-reduced-motion: reduce){.fw i,.check{animation:none}}
/* ---- readability fixes: force light text on dark widgets ---- */
.stApp, [data-testid="stAppViewContainer"] {color:#ffffff;}
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li, [data-testid="stWidgetLabel"] p,
[data-testid="stWidgetLabel"] label, [data-testid="stCaptionContainer"] p, [data-testid="stRadio"] label p,
[data-testid="stCheckbox"] label p, label {color:#ffffff !important;}
[data-testid="stCaptionContainer"] p {color:#b8c4e6 !important;}
input, textarea, [data-baseweb="input"] input, [data-baseweb="select"] > div, [data-baseweb="base-input"] {
  background:#0F1D45 !important; color:#ffffff !important; -webkit-text-fill-color:#ffffff !important;
  border-color:#D4AF37 !important;}
input::placeholder, textarea::placeholder {color:#8fa0d0 !important; -webkit-text-fill-color:#8fa0d0 !important;}
[data-baseweb="select"] *, [data-baseweb="select"] svg {color:#ffffff !important; fill:#ffffff !important;}
[data-baseweb="popover"] [data-baseweb="menu"], [data-baseweb="popover"] ul {background:#0F1D45 !important;}
[data-baseweb="popover"] li, [data-baseweb="popover"] li * {color:#ffffff !important; background:#0F1D45 !important;}
[data-baseweb="popover"] li:hover, [data-baseweb="popover"] li[aria-selected="true"] {background:#1d3a85 !important;}
[data-testid="stFileUploader"] section {background:#0F1D45 !important; border:1px dashed #D4AF37;}
[data-testid="stFileUploader"] * {color:#ffffff !important;}
[data-testid="stFileUploader"] button {background:#0F1D45 !important; color:#f6e2a0 !important; border:1px solid #D4AF37 !important;}
div.stButton>button:not([kind="primary"]), div.stDownloadButton>button {background:#0F1D45 !important; color:#f6e2a0 !important;}
div.stButton>button[kind="primary"] p {color:#0b1a45 !important;}
[data-testid="stNumberInput"] button {background:#0F1D45 !important; color:#ffffff !important;}
[data-testid="stAlert"], [data-testid="stAlert"] div, [data-testid="stAlertContainer"] {background:#0F1D45 !important;}
[data-testid="stAlert"] {border:1px solid #D4AF37; border-radius:14px;}
[data-testid="stAlert"] * {color:#ffffff !important;}
.note {background:rgba(212,175,55,.14); border:1px solid #D4AF37; border-radius:14px; padding:12px 14px; color:#ffffff !important; margin:10px 0;}
.err {background:rgba(255,82,82,.18); border:1px solid #ff5252; border-radius:14px; padding:12px 14px; color:#ffffff !important; margin:10px 0;}
[data-testid="stTabs"] button p {color:#f6e2a0 !important;}
.okbox {background:rgba(62,207,113,.18); border:1px solid #3ecf71; border-radius:14px; padding:12px 14px; color:#ffffff !important; margin:10px 0;}
.paybtn, .paybtn:visited {color:#0b1a45 !important;}
.kpi span {color:#b8c4e6 !important;}
[data-testid="stException"], [data-testid="stException"] * {background:#2a0f1a !important; color:#ffd0cc !important;}
</style>
"""


def inject():
    st.markdown(CSS, unsafe_allow_html=True)


def note(text):
    st.markdown(f'<div class="note">{text}</div>', unsafe_allow_html=True)


def err(text):
    st.markdown(f'<div class="err">⚠️ {text}</div>', unsafe_allow_html=True)


def ok(text):
    st.markdown(f'<div class="okbox">✅ {text}</div>', unsafe_allow_html=True)