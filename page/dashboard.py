import streamlit as st
import pandas as pd
from utils.inventory_year import show_year
import plotly.express as px
from utils.data_schema import all_records
from utils.components import header, bar, download, COLORS
header('碳排放總覽 Dashboard','自動彙整各功能頁面已確認的排放紀錄')
year = show_year()
df = all_records()
df = df.loc[pd.to_numeric(df['盤查年度'], errors='coerce').eq(year)].copy()
if df.empty:
    st.info(f'{year} 年尚未確認任何排放紀錄。請先至計算頁面新增紀錄。')
    st.page_link('page/stationary.py',label='前往固定燃燒計算')
else:
    factory=st.selectbox('廠區',['全部']+sorted(df['廠區名稱'].unique().tolist()), key=f'dashboard_factory_{year}')
    if factory!='全部': df=df[df['廠區名稱']==factory]
    if df.empty: st.info('目前篩選條件沒有資料')
    else:
        total=df['排放量_kgCO2e'].sum()/1000
        a,b,c=st.columns(3)
        a.metric('總排放量',f'{total:,.6f} tCO₂e')
        b.metric('範疇一',f"{df.loc[df['排放範疇']==1,'排放量_kgCO2e'].sum()/1000:,.6f} tCO₂e")
        c.metric('範疇二',f"{df.loc[df['排放範疇']==2,'排放量_kgCO2e'].sum()/1000:,.6f} tCO₂e")
        st.caption(f'{year} 年｜已確認 {len(df)} 筆紀錄｜教學展示')
        expected = {'固定燃燒','移動燃燒','冷媒逸散','化糞池逸散','滅火器逸散','外購電力'}
        missing = sorted(expected - set(df['排放類別']))
        if missing:
            st.info('目前篩選範圍尚無下列類別的紀錄（不代表零排放）：' + '、'.join(missing))
        a,b=st.columns(2)
        with a: st.subheader('各排放來源比較'); bar(df,'排放類別')
        with b:
            st.subheader('排放來源占比')
            if total>0: st.plotly_chart(px.pie(df,names='排放類別',values='排放量_kgCO2e',hole=.55,color_discrete_sequence=COLORS),use_container_width=True)
        st.subheader('各廠區排放量'); bar(df,'廠區名稱')
        st.subheader('碳排放紀錄明細'); st.dataframe(df,hide_index=True,use_container_width=True); download(df,'carbon_summary.csv')
# TODO：驗證統計數值及優化圖表。
