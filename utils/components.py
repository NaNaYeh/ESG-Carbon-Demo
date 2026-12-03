import streamlit as st
import plotly.express as px
COLORS=['#287D68','#7196B2','#83B5A0','#D6B66D']
def style():
    st.markdown('<style>.block-container{padding-top:2rem;max-width:1200px}h1{font-size:2rem}h2{font-size:1.25rem}</style>',unsafe_allow_html=True)
def header(title, desc):
    st.title(title); st.caption(desc); st.divider()
def section(n,title):
    st.subheader(f'{n:02d}　{title}')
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
