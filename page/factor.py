import streamlit as st
from utils.data_schema import factors, MODULES
from utils.components import header
from utils.inventory_year import show_year

header('排放係數管理','集中查詢六種排放類別的係數與計算參數')
year = show_year()
st.warning('教學示範資料；正式盤查須確認來源、適用年度及 GWP 版本。')
modules = {**MODULES, 'septic':'化糞池逸散', 'extinguisher':'滅火器逸散'}
key = st.selectbox('排放類別', list(modules), format_func=modules.get)
try:
    df = factors(key, gwp_version='AR5')
    df.columns = df.columns.str.strip()
    if key in ('stationary', 'mobile'):
        st.caption('燃料綜合排放係數採 AR5，與計算頁一致。')
    elif key == 'electricity':
        st.caption(f'目前盤查年度 {year} 年；下表保留歷年係數供查詢。')
    elif key == 'septic':
        st.caption('建築用途參數；Bo、MCF 及 GWP 請參考化糞池計算頁。')
    else:
        st.caption('保留原始 CSV 數值；GWP 版本及適用性待核對。')
    q = st.text_input('搜尋係數、燃料、設備或資料來源')
    if q:
        df = df[df.astype(str).apply(lambda col:col.str.contains(q,case=False,regex=False)).any(axis=1)]
    st.dataframe(df, hide_index=True, use_container_width=True)
    st.caption(f'共 {len(df)} 筆資料')
except (OSError, ValueError, KeyError, TypeError) as exc:
    st.error(f'係數表讀取失敗：{exc}')
