import streamlit as st
from utils.components import header
header('企業溫室氣體排放管理系統','CARBON MANAGEMENT SYSTEM ｜ Demo v1.0')
st.info('整合範疇一與範疇二的碳排放計算、紀錄及視覺化分析。')
st.subheader('系統功能')
items=[('stationary','🏭 固定燃燒','固定設備燃料使用'),('mobile','🚚 移動燃燒','車輛燃料使用'),('refrigerant','❄️ 冷媒逸散','冷媒逸散量計算'),('electricity','⚡ 外購電力','用電量間接排放'),('factor','📋 排放係數管理','係數及來源查詢'),('dashboard','📊 碳排放總覽','排放量及圖表分析')]
for i in range(0,len(items),2):
    for col,(key,title,desc) in zip(st.columns(2),items[i:i+2]):
        with col.container(border=True):
            st.page_link(f'page/{key}.py',label=title); st.caption(desc)
st.subheader('操作流程'); st.write('資料輸入 → 計算 → 確認紀錄 → 圖表分析')
# TODO：補充研究動機、專案目的及操作教學。
