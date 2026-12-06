import streamlit as st
from utils.inventory_year import current_year
from utils.demo_data import render_demo
from utils.components import header, section
from utils.theme import CATEGORY_COLORS, MODULE_CATEGORY

# 共用首頁區塊樣式：與其他計算頁面一致




def module_cards(items, columns=3):
    for i in range(0, len(items), columns):
        for col, (key, title, desc) in zip(st.columns(columns), items[i:i+columns]):
            with col.container(border=True):
                color = CATEGORY_COLORS.get(MODULE_CATEGORY.get(key), "#164E43")
                st.markdown(f'<div style="height:4px;background:{color};border-radius:4px"></div>', unsafe_allow_html=True)
                st.page_link(f'page/{key}.py', label=title)
                st.caption(desc)


st.markdown("""<div class="ec-hero"><div class="ec-hero-copy"><div class="ec-eyebrow">ESG CARBON / INVENTORY WORKSPACE</div><h1>企業碳排放管理<span>從數據開始，讓盤查更直覺。</span></h1><p>整合六大排放模組、CSV 匯入、係數管理及排放分析，協助建立可查詢、可比較的碳排放紀錄。</p></div></div>""",unsafe_allow_html=True)
st.caption(f'目前盤查年度：{current_year()} 年｜請從左側選擇全站年度。')
with st.container(key='eco_home_actions'):
    start_col, factor_col = st.columns([1, 1])
    with start_col:
        if st.button('立即開始盤查 →', type='primary', use_container_width=True, key='eco_home_start'):
            st.switch_page('page/stationary.py')
    with factor_col:
        if st.button('查看排放係數表 →', type='secondary', use_container_width=True, key='eco_home_factor', icon=':material/database:'):
            st.switch_page('page/factor.py')
st.markdown('<div class="ec-home-group-title">系統功能介紹</div>', unsafe_allow_html=True)

for col, title, desc, path in zip(st.columns(3), ['活動數據整合','自動碳排計算','視覺化分析'], ['手動輸入或 CSV 批次匯入，集中處理企業活動數據。','依適用係數及公式計算，並核對結果後確認紀錄。','分析已確認的排放資料，掌握來源與廠區分布。'], ['M4 7h16v10H4z M4 7l8-4 8 4 M4 12h16','M5 3h14v18H5z M8 7h8 M8 11h2 M14 11h2 M8 15h2 M14 15h2','M3 20h18 M5 17V10 M12 17V4 M19 17V7']):
    with col:
        st.markdown(f'<div class="ec-feature"><svg viewBox="0 0 24 24"><path d="{path}"/></svg><strong>{title}</strong><p>{desc}</p></div>',unsafe_allow_html=True)

scope1 = [
    ('stationary', '🏭 固定燃燒', '鍋爐、發電機等固定設備的燃料使用。'),
    ('mobile', '🚚 移動燃燒', '公務車、貨車等移動設備的燃料使用。'),
    ('refrigerant', '❄️ 冷媒逸散', '冷氣及冷凍設備的冷媒逸散估算。'),
    ('septic', '💧 化糞池逸散', '依建築用途、面積及使用時間等資料估算甲烷排放。'),
    ('fire', '🧯 滅火器逸散', '依滅火藥劑種類與適用的計入重量估算排放。'),
]
scope2 = [
    ('electricity', '⚡ 外購電力', '依年度用電量及適用電力排放係數計算。'),
]

st.markdown('<div class="ec-home-group-title ec-home-spec-title">系統規格摘要</div>', unsafe_allow_html=True)
a, b, c = st.columns(3)
for col, label, number, note in [
    (a, '碳排放計算模組', len(scope1)+len(scope2), '固定、移動燃燒及其他排放類別'),
    (b, '涵蓋排放範疇', 2, 'Scope 1 及 Scope 2'),
    (c, '活動數據輸入方式', 2, '手動輸入 / CSV 批次匯入'),
]:
    with col:
        st.markdown(f'<div class="ec-home-spec"><div class="ec-home-spec-label">{label}</div><div class="ec-home-spec-number">{number} <span>種</span></div><div class="ec-home-spec-note">{note}</div></div>', unsafe_allow_html=True)

section(1, '企業為什麼需要這套系統？')
st.write('企業進行碳盤查時，常需要整理不同廠區的資料、查找適用係數，再逐筆計算。人工處理容易耗時，也可能發生格式不一致、單位錯誤或重複計入。')
for col, (title, desc) in zip(st.columns(3), [
    ('減少人工整理', '支援 CSV 批次匯入，集中處理多筆活動數據。'),
    ('降低計算錯誤', '檢查必要欄位與數值，依模組對應排放係數。'),
    ('掌握排放分布', '各計算頁面確認紀錄，集中於碳排放總覽查看圖表。'),
]):
    with col.container(border=True):
        st.markdown(f'**{title}**')
        st.caption(desc)

section(2, '六大碳排放計算模組')
st.markdown('**Scope 1 ｜ 直接排放（5 種）**')
st.caption('企業自身擁有或控制的排放源，例如燃料燃燒及設備逸散。')
module_cards(scope1)
st.markdown('**Scope 2 ｜ 能源間接排放（1 種）**')
st.caption('企業使用外購電力所對應的間接排放。')
module_cards(scope2, columns=1)

# 介紹完 Scope 1 與 Scope 2，再進入企業案例模擬。
render_demo()

section(3, '如何使用？五個步驟完成試算')
steps = [
    ('01', '輸入資料', '選擇排放類別，手動填寫或上傳 CSV。'),
    ('02', '檢查資料', '確認欄位、數值、單位及適用條件。'),
    ('03', '開始計算', '系統依適用參數與公式計算排放量。'),
    ('04', '確認紀錄', '核對計算結果，再新增至共用紀錄。'),
    ('05', '分析與匯出', '各計算頁可匯出紀錄；圖表統一於碳排放總覽查看。'),
]
for col, (number, title, desc) in zip(st.columns(5), steps):
    with col.container(border=True):
        st.caption(f'STEP {number}')
        st.markdown(f'**{title}**')
        st.caption(desc)

section(4, '資料管理與碳排放分析')
module_cards([
    ('factor', '📋 排放係數管理', '查詢系統使用的排放係數及資料來源。'),
    ('dashboard', '📊 碳排放總覽', '查看已確認的排放紀錄、廠區比較與排放分布。'),
], columns=2)
st.info('透過碳排放總覽了解哪些廠區或排放來源占比較高，作為後續檢查與減碳規劃的參考。')

section(5, '系統核心特色')
features = [
    ('📂 資料自動化', '手動輸入與 CSV 批次處理，減少重複作業。'),
    ('🧮 計算模組化', '各排放類別獨立計算，介面與計算邏輯分離。'),
    ('📚 參數集中管理', '透過 CSV 管理係數及建築用途等計算參數。'),
    ('📈 視覺化分析', '所有分析圖表集中於碳排放總覽，方便比較廠區及排放來源。'),
]
for i in range(0, len(features), 2):
    for col, (title, desc) in zip(st.columns(2), features[i:i+2]):
        with col.container(border=True):
            st.markdown(f'**{title}**')
            st.caption(desc)

section(6, '計算原理與開發技術')
st.latex(r'\mathrm{CO_2e}=\mathrm{Activity}\times\mathrm{Factor}')
st.caption('基本概念：活動數據 × 適用的綜合排放係數。各模組依排放來源使用不同的活動數據推估與換算方式。')
with st.expander('查看各類排放的計算依據與使用限制'):
    st.markdown('''
- 固定燃燒、移動燃燒：燃料使用量、熱值、氣體排放係數及 AR5 GWP。
- 冷媒逸散：冷媒相關活動數據、適用逸散率及 GWP。
- 化糞池：依建築用途推估使用人數，再依 BOD、甲烷排放係數及 AR5 GWP 計算。
- 滅火器：適用計入的藥劑重量乘以係數；庫存或採購量不一定等於年度實際排放量。
- 外購電力：用電量乘以適用年度電力排放係數。
- 結果統一以 kgCO₂e 及 tCO₂e 呈現（1 t = 1,000 kg）。
- 各模組的係數來源、版本、適用年度及盤查邊界須另行確認；不可假設全部係數均已完成官方核對。
''')
with st.expander('查看系統開發技術'):
    st.markdown('''
**Python** — 碳排放計算與模組化開發  
**Pandas** — CSV 讀取、資料清理及彙總  
**Streamlit** — 互動式網頁應用  
**Plotly** — 資料視覺化  
**CSV** — 活動數據及參數管理
''')

st.divider()
st.caption('本系統為 ESG 職前訓練課程專題，提供盤查輔助與試算，並非第三方查證結果。紀錄保存於目前工作階段，請下載備份。')
st.caption('企業溫室氣體排放管理系統 ｜ ESG 永續發展與資料分析專案')
