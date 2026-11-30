import streamlit as st
import pandas as pd
from utils.data_schema import factors, MODULES
from utils.components import header
header('排放係數管理','集中查詢燃料、冷媒及電力係數')
st.warning('目前皆為教學示範值，正式版本須核對官方來源、年度及 GWP 版本。')
df=pd.concat([factors(k).assign(排放類別=v) for k,v in MODULES.items()],ignore_index=True)
q=st.text_input('搜尋燃料、冷媒或排放類別')
if q: df=df[df.astype(str).apply(lambda col:col.str.contains(q,case=False,regex=False)).any(axis=1)]
st.dataframe(df,hide_index=True,use_container_width=True)
st.caption(f'共 {len(df)} 筆係數')
# TODO：整理官方係數、版本、來源與年度，協調各頁面使用方式。
