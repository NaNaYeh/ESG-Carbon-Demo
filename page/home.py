import streamlit as st
from utils.inventory_year import current_year
from utils.components import header

# 共用首頁區塊樣式：與其他計算頁面一致

def section(number, title):
    st.markdown(
        f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;'
        f'border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">'
        f'{number:02d}　{title}</div>', unsafe_allow_html=True
    )


def module_cards(items, columns=3):
    for i in range(0, len(items), columns):
        for col, (key, title, desc) in zip(st.columns(columns), items[i:i+columns]):
            with col.container(border=True):
                st.page_link(f'page/{key}.py', label=title)
                st.caption(desc)


header('企業溫室氣體排放管理系統', 'CARBON MANAGEMENT SYSTEM ｜ ESG 課程專題')

st.caption(f'目前盤查年度：{current_year()} 年｜請從左側選擇全站年度。')
st.markdown('### 從活動數據到碳排放總覽，讓碳盤查更簡單。')
st.write('將企業的燃料、用電及逸散排放相關資料，透過統一的計算流程轉換成可查詢、可比較及可匯出的碳排放資訊。')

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

a, b, c = st.columns(3)
a.metric('碳排放計算模組', f'{len(scope1)+len(scope2)} 種')
b.metric('涵蓋排放範疇', '2 種')
c.metric('活動數據輸入方式', '2 種', help='手動輸入及 CSV 批次匯入')

section(1, '企業為什麼需要這套系統？')
st.write('企業進行碳盤查時，常需要整理不同廠區的資料、查找適用係數，再逐筆計算。人工處理容易耗時，也可能發生格式不一致、單位錯誤或重複計入。')
for col, (title, desc) in zip(st.columns(3), [
    ('減少人工整理', '支援 CSV 批次匯入，集中處理多筆活動數據。'),
    ('降低計算錯誤', '檢查必要欄位與數值，依模組對應排放係數。'),
    ('掌握排放分布', '彙整廠區與排放類別，提供圖表及匯出資料。'),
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

section(3, '如何使用？五個步驟完成試算')
steps = [
    ('01', '輸入資料', '選擇排放類別，手動填寫或上傳 CSV。'),
    ('02', '檢查資料', '確認欄位、數值、單位及適用條件。'),
    ('03', '開始計算', '系統依適用參數與公式計算排放量。'),
    ('04', '確認紀錄', '核對計算結果，再新增至共用紀錄。'),
    ('05', '分析與匯出', '查看碳排放總覽，下載明細或彙總資料。'),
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
    ('📈 視覺化分析', '統一排放量單位，方便比較廠區及排放來源。'),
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
