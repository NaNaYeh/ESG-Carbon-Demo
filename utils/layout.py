"""Local, shared visual assets. No remote dependencies or session changes."""
from pathlib import Path
import base64
from html import escape
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
CSS_FILES = ('variables.css','base.css','sidebar.css','components.css','home.css','dashboard.css','workflow.css','animation.css')

def load_styles():
    image = (ROOT/'assets/images/landscape.svg').read_bytes()
    uri = 'url("data:image/svg+xml;base64,' + base64.b64encode(image).decode('ascii') + '")'
    css = '\n'.join((ROOT/'assets/css'/name).read_text(encoding='utf-8') for name in CSS_FILES)
    st.markdown('<style>'+css.replace('__LANDSCAPE__',uri)+'</style>', unsafe_allow_html=True)

def brand():
    logo = (ROOT/'assets/images/logo.svg').read_text(encoding='utf-8')
    st.markdown(f'<div class="ec-brand">{logo}<div><div class="ec-brand-name">ESG Carbon</div><div class="ec-brand-sub">溫室氣體排放管理系統</div></div></div>', unsafe_allow_html=True)

def nav_group(label):
    st.markdown(f'<div class="ec-nav-group">{escape(label)}</div>',unsafe_allow_html=True)

def footer():
    st.markdown('<div class="ec-footer">ESG CARBON / ECO TECH · 教學專案｜紀錄保存於目前工作階段，請下載備份。</div>',unsafe_allow_html=True)
