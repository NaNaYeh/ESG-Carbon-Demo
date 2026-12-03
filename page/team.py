import streamlit as st
from utils.components import header

header('專案團隊與工作分配', 'PROJECT TEAM ｜ ESG 碳排放管理系統')
st.write('透過排放係數研究、計算模組開發及系統整合，將各類活動數據轉換為可查詢與分析的碳排放資訊。')
a,b,c = st.columns(3)
a.metric('團隊成員', '7 人')
b.metric('碳排放計算模組', '6 種')
c.metric('分工領域', '6 組')

def section(n, title):
    st.markdown(f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">{n:02d}　{title}</div>', unsafe_allow_html=True)

section(1, '團隊分工與工作內容')
team = [
    ('陳書海、葉慶均', '固定燃燒排放', 'stationary.py', '固定設備燃料排放計算', [
        '蒐集柴油、天然氣、液化石油氣及燃料油正式資料。',
        '查找低位熱值及 CO₂、CH₄、N₂O 排放係數。',
        '確認計算公式、單位轉換及輸入欄位需求。',
        '修改程式並驗證計算結果。'], [('page/stationary.py','固定燃燒')]),
    ('陳朝陽', '移動燃燒排放', 'mobile.py', '車輛燃料排放與加油數據處理', [
        '查找汽油、柴油及適用車種的排放係數。',
        '研究車輛燃料排放公式與加油紀錄欄位。',
        '研究公升數、加油金額及單價的資料處理。',
        '修改程式並驗證計算結果。'], [('page/mobile.py','移動燃燒')]),
    ('簡怜儀', '冷媒逸散排放／總報告', 'refrigerant.py', '冷媒參數研究與專題成果發表', [
        '查找冷凍冷媒種類及正式 GWP。',
        '確認適用的 IPCC 評估報告版本。',
        '研究冷媒填充量、逸散量及逸散率的關係。',
        '預定 12/11 擔任總報告者。'], [('page/refrigerant.py','冷媒逸散')]),
    ('杜宸', '外購電力排放', 'electricity.py', '歷年電力係數及用電資料處理', [
        '查找台灣官方歷年電力排碳係數。',
        '確認盤查年度與適用係數。',
        '研究電費帳單及用電度數資料格式。',
        '評估月份、電表及年度選擇需求，修改程式並驗證結果。'], [('page/electricity.py','外購電力')]),
    ('王國興', '排放係數與逸散功能擴充', 'factor.py、refrigerant.py、septic.py、fire.py', '共用係數管理與逸散排放功能整合', [
        '彙整正式係數，確認資料來源、適用年度及單位。',
        '統一 CSV 或 Excel 格式，檢查重複係數及版本差異。',
        '優化係數查詢及自動配對功能。',
        '負責滅火器碳排計算、冷媒功能新增及化糞池碳排。'], [('page/factor.py','排放係數管理'),('page/refrigerant.py','冷媒逸散'),('page/septic.py','化糞池逸散'),('page/fire.py','滅火器逸散')]),
    ('葉婷娜', '專題規劃、Dashboard 分析與系統整合', 'home.py、dashboard.py', '整合全部資料、網站設計與碳排放分析', [
        '【首頁與專題規劃】研究企業碳盤查的目的及背景，說明範疇一、二的定義。',
        '確定模擬企業及盤查年度，撰寫系統功能介紹與操作說明。',
        '【Dashboard 數據分析】研究企業碳盤查所需的統計資訊。',
        '驗證總排放量及範疇一、二的加總，確認 kgCO₂e 與 tCO₂e 單位轉換。',
        '規劃圖表及篩選功能，驗證各計算頁面的資料是否正確同步。',
        '【系統整合與網站設計】整合全部資料及各排放計算功能，統一網站架構、視覺設計與操作流程。'], [('page/home.py','首頁'),('page/dashboard.py','碳排放總覽')]),
]
for i in range(0,len(team),2):
    for col, (name, role, file, goal, tasks, links) in zip(st.columns(2), team[i:i+2]):
        with col.container(border=True):
            st.subheader(name)
            st.markdown(f'**{role}**')
            st.caption(f'負責程式：{file}')
            st.write(goal)
            with st.expander('詳細工作內容'):
                st.markdown('\n'.join('- '+task for task in tasks))
            for path, label in links:
                st.page_link(path, label='查看｜'+label)

section(2, '團隊協作流程')
for col,(n,title,desc) in zip(st.columns(4), [('01','資料研究','蒐集係數及活動數據'),('02','公式開發','建立計算邏輯與驗證'),('03','系統整合','統一介面及共用資料'),('04','成果展示','總覽分析與專題報告')]):
    with col.container(border=True):
        st.caption('STEP '+n)
        st.markdown('**'+title+'**')
        st.caption(desc)
section(3, '專案共同目標')
st.write('建立易操作、可維護的碳排放管理工具，整合 Scope 1 與 Scope 2 的活動數據、計算結果及視覺化分析。')
st.caption('以上為七位組員的工作分配，非已驗收成果。')
st.divider()
st.caption('ESG 永續發展與資料分析專案 ｜ 專題團隊')
