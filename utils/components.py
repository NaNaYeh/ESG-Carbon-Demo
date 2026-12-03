import streamlit as st
import plotly.express as px
from html import escape
from utils.theme import ACTIVE, ACTION, ACTION_HOVER, HEADING, MUTED, SECTION_BG, BORDER, DISABLED, ERROR, PALETTE
COLORS = PALETTE

def style():
    from utils.layout import load_styles
    load_styles()

def header(title, desc, eyebrow="ESG CARBON / MANAGEMENT"):
    st.markdown(f'<header class="ec-header"><div class="ec-header-copy"><div class="ec-eyebrow">{escape(eyebrow)}</div><h1>{escape(title)}</h1><p>{escape(desc)}</p></div></header>',unsafe_allow_html=True)

def section(n,title):
    st.markdown(f'<div class="ec-section">{n:02d}　{escape(title)}</div>',unsafe_allow_html=True)

def required(label):
    return f"{label} :red[**＊**]"

def download(df,name):
    st.download_button('下載 CSV 紀錄',df.to_csv(index=False).encode('utf-8-sig'),name,mime='text/csv')
def bar(df,group):
    data=df.groupby(group,as_index=False)['排放量_kgCO2e'].sum()
    fig=px.bar(data,x=group,y='排放量_kgCO2e',color=group,color_discrete_sequence=COLORS,labels={'排放量_kgCO2e':'排放量（kgCO₂e）'})
    fig.update_layout(showlegend=False)
    st.plotly_chart(fig,use_container_width=True)


def sidebar_style():
    """保留相容入口；側欄採用 Streamlit 原生間距。"""
    pass
