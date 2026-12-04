import streamlit as st
from utils.components import style
from utils.layout import brand, nav_group, footer
from utils.inventory_year import render_year_selector

st.set_page_config(page_title='ESG Carbon', page_icon='assets/images/favicon.png', layout='wide')
style()
pages = {
    '首頁': [st.Page('page/home.py', title='首頁', icon=':material/home:', default=True)],
    'Scope 1｜直接排放': [
        st.Page('page/stationary.py', title='固定燃燒', icon=':material/factory:'),
        st.Page('page/mobile.py', title='移動燃燒', icon=':material/local_shipping:'),
        st.Page('page/refrigerant.py', title='冷媒逸散', icon=':material/ac_unit:'),
        st.Page('page/septic.py', title='化糞池逸散', icon=':material/water_drop:'),
        st.Page('page/fire.py', title='滅火器逸散', icon=':material/fire_extinguisher:'),
    ],
    'Scope 2｜間接排放': [st.Page('page/electricity.py', title='外購電力', icon=':material/bolt:')],
    '資料管理與分析': [
        st.Page('page/factor.py', title='排放係數管理', icon=':material/database:'),
        st.Page('page/dashboard.py', title='碳排放總覽', icon=':material/dashboard:'),
    ],
    '專案介紹': [st.Page('page/team.py', title='團隊與工作分配', icon=':material/groups:')],
}

# 隱藏自動導覽，改用 page_link 自訂側欄順序。
pg = st.navigation(pages, position='hidden')

with st.sidebar:
    brand()
    st.page_link(pages['首頁'][0], label='首頁', icon=':material/home:')

    render_year_selector()

    for group, links in pages.items():
        if group == '首頁':
            continue
        nav_group(group)
        for page in links:
            st.page_link(page, label=page.title, icon=page.icon)

    st.markdown('<div class="ec-sidebar-foot">ESG CARBON · ECO TECH</div>',unsafe_allow_html=True)

pg.run()
footer()
