import streamlit as st
from utils.components import style

st.set_page_config(page_title='ESG Carbon', page_icon='🌱', layout='wide')
style()
st.sidebar.title('🌱 ESG Carbon')
st.sidebar.caption('溫室氣體排放管理系統')
pg = st.navigation({
    '首頁': [st.Page('page/home.py', title='首頁', default=True)],
    'Scope 1｜直接排放': [
        st.Page('page/stationary.py', title='固定燃燒'),
        st.Page('page/mobile.py', title='移動燃燒'),
        st.Page('page/refrigerant.py', title='冷媒逸散'),
        st.Page('page/septic.py', title='化糞池逸散'),
        st.Page('page/fire.py', title='滅火器逸散'),
    ],
    'Scope 2｜間接排放': [st.Page('page/electricity.py', title='外購電力')],
    '資料管理與分析': [
        st.Page('page/factor.py', title='排放係數管理'),
        st.Page('page/dashboard.py', title='碳排放總覽'),
    ],
    '專案介紹': [st.Page('page/team.py', title='團隊與工作分配')],
})
pg.run()
