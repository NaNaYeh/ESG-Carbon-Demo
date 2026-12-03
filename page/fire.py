from pathlib import Path
import sys
import hashlib
import pandas as pd
import streamlit as st
from utils.inventory_year import show_year, upload_key, validate_csv_year
import plotly.express as px

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
from calculators import extinguisher as calc
from utils.data_schema import records, COLUMNS

KEY = 'extinguisher'
EM = calc.EM
COLORS = ['#287b68','#81b5a6','#a7c4b5','#d4b77b','#52796f']

def section(n, title):
    st.markdown(f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">{n:02d}　{title}</div>', unsafe_allow_html=True)

def download(label, df, name):
    st.download_button(label, df.to_csv(index=False).encode('utf-8-sig'), name, 'text/csv')

st.title('滅火器逸散排放')
st.caption('Scope 1 ｜ 滅火藥劑排放估算')
st.divider()
section(1,'資料讀取')
year = show_year()
mode = st.radio('資料輸入方式',['手動輸入','CSV 批次匯入'],horizontal=True,key='fire_mode')
try:
    factors = calc.load_factors()
except (ValueError,OSError,KeyError) as e:
    st.error(f'參數表讀取失敗：{e}')
    st.stop()
st.caption('參數來源：data/extinguisher_factors.csv（自動讀取）')
with st.expander('查看滅火器排放係數表'):
    st.dataframe(factors,hide_index=True,width='stretch')
st.warning('本頁依提供公式以藥劑全量乘係數估算；請勿將現有庫存或未逸散的新購量直接當作年度實際排放。係數版本、乾粉反應條件及盤查適用性仍須核對。')
activity = None
if mode == '手動輸入':
    a,b = st.columns(2)
    site = a.text_input('廠區名稱','桃園廠',key='fire_site')
    kind = b.selectbox('滅火器種類',factors['滅火器種類'].tolist(),key='fire_kind')
    qty = a.number_input('本年度計入支數（支）',min_value=0,value=0,step=1,key='fire_qty')
    weight = b.number_input('每支計入藥劑重量（kg）',min_value=0.0,value=0.0,step=0.1,key='fire_weight')
    chosen = factors.loc[factors['滅火器種類'].eq(kind)].iloc[0]
    st.caption(f"自動帶入排放係數：{chosen[calc.EF]:g} kgCO₂e/kg ｜ {chosen['計算邏輯']}")
    with st.expander('備註／設備位置（選填）'):
        note = st.text_input('備註說明',key='fire_note')
    if qty > 0 and weight > 0:
        activity = pd.DataFrame([[site,kind,qty,weight,note]],columns=calc.FIELDS)
else:
    upload = st.file_uploader('上傳滅火器活動數據 CSV',type=['csv'],key=upload_key('fire_upload'))
    download('下載 CSV 欄位範本',pd.DataFrame(columns=calc.FIELDS),'滅火器匯入範本.csv')
    sample = calc.load_sample_data()
    if not sample.empty:
        download('下載測試 CSV',sample,'extinguisher_sample.csv')
    st.caption('必要欄位：廠區（或廠區名稱）、滅火器種類、數量、單支重量_kg；備註選填。')
    if upload is not None:
        try:
            activity = validate_csv_year(pd.read_csv(upload,encoding='utf-8-sig'), year)
            activity.columns = activity.columns.str.strip()
            if '盤查年度' in activity and not pd.to_numeric(activity['盤查年度'],errors='coerce').eq(year).all():
                raise ValueError('CSV 年度與選定年度不符')
            st.dataframe(activity,hide_index=True,width='stretch')
        except (ValueError,OSError,UnicodeError) as e:
            st.error(f'CSV 讀取失敗：{e}')
            activity = None
confirmed = st.checkbox('確認本批藥劑量適用全量排放估算，並已核對盤查依據',key='fire_applicable')
section(2,'資料清理')
cleaned = None
if activity is None or not confirmed:
    st.info('請完成資料輸入或 CSV 上傳，並確認適用條件。')
else:
    try:
        cleaned = calc.clean_activity(activity,factors)
        st.success(f'已完成 {len(cleaned)} 筆資料檢查。')
        st.dataframe(cleaned[calc.FIELDS+[calc.EF]],hide_index=True,width='stretch')
    except (ValueError,TypeError,KeyError) as e:
        st.error(str(e))
section(3,'碳排放計算')
st.latex(r'CO_2e\ (kg)=N\times W\times EF')
st.caption('N：計入支數；W：每支計入藥劑重量（kg）；EF：綜合排放係數。')
ready = cleaned is not None and not cleaned.empty
fingerprint = hashlib.sha256((str(year)+mode+cleaned.to_csv(index=False)).encode()).hexdigest() if ready else None
if st.session_state.get('fire_fingerprint') != fingerprint:
    st.session_state.pop('fire_draft',None)
    st.session_state['fire_fingerprint'] = fingerprint
if st.button('開始計算',type='primary',disabled=not ready,key='fire_calc'):
    try:
        detail,summary,kpi = calc.run_ghg_calculation(activity,factors)
        st.session_state['fire_draft'] = (detail,summary,kpi,calc.to_shared_rows(detail,year)[COLUMNS])
    except (ValueError,TypeError,KeyError,OverflowError) as e:
        st.error(f'計算失敗：{e}')
section(4,'計算結果')
draft = st.session_state.get('fire_draft')
if draft is None:
    st.info('尚無待確認的計算結果。')
else:
    detail,summary,kpi,shared = draft
    a,b,c,d = st.columns(4)
    a.metric('總支數',f"{kpi['總支數']:,}")
    b.metric('總藥劑量（kg）',f"{kpi['總藥劑重_kg']:,.3f}")
    c.metric('排放量（kgCO₂e）',f"{kpi['總排放量_kgCO2e']:,.4f}")
    d.metric('排放量（tCO₂e）',f"{kpi['總排放量_tCO2e']:,.6f}")
    st.dataframe(detail,hide_index=True,width='stretch')
    download('下載本批計算明細',detail.assign(盤查年度=year),'滅火器計算明細.csv')
    combined = pd.concat([records(KEY),shared],ignore_index=True)
    duplicate = combined.duplicated(subset=COLUMNS,keep=False).iloc[-len(shared):].any()
    if duplicate: st.warning('發現相同紀錄，請確認是否重複計入。')
    allow = st.checkbox('確認相同資料屬不同活動',key='fire_allow_'+fingerprint) if duplicate else True
    a,b = st.columns(2)
    if a.button('確認結果並新增紀錄',type='primary',disabled=not allow,key='fire_confirm'):
        st.session_state[KEY+'_data'] = combined
        st.session_state.pop('fire_draft',None)
        st.session_state['fire_notice'] = f'已新增 {len(shared)} 筆紀錄。'
        st.rerun()
    if b.button('取消',key='fire_cancel'):
        st.session_state.pop('fire_draft',None)
        st.rerun()
section(5,'碳排放紀錄表與圖表分析')
notice = st.session_state.pop('fire_notice',None)
if notice: st.success(notice)
df = records(KEY)
if df.empty:
    st.info('尚未新增任何紀錄。')
else:
    selected_year = st.selectbox('紀錄盤查年度',sorted(df['盤查年度'].unique(),reverse=True),key='fire_record_year')
    view = df.loc[df['盤查年度'].eq(selected_year)].copy()
    st.dataframe(view,hide_index=True,width='stretch')
    st.success(f'已確認 {len(view)} 筆，合計 {view[EM].sum():,.4f} kgCO₂e。')
    selected = st.selectbox('選擇要刪除的紀錄',view.index.tolist(),format_func=lambda i:f"第 {i+1} 筆｜{df.loc[i,'廠區名稱']}｜{df.loc[i,'排放來源']}",key='fire_delete_select')
    if st.button('刪除選定紀錄',key='fire_delete'):
        st.session_state[KEY+'_data'] = df.drop(index=selected).reset_index(drop=True)
        st.rerun()
    site_summary = view.groupby('廠區名稱',as_index=False)[EM].sum()
    site_summary['排放量_tCO2e'] = site_summary[EM]/1000
    st.subheader('各廠區排放量')
    st.plotly_chart(px.bar(site_summary,x=EM,y='廠區名稱',orientation='h',color_discrete_sequence=COLORS),width='stretch',key='fire_site_chart')
    a,b = st.columns(2)
    types = view.groupby('排放來源',as_index=False)[EM].sum()
    with a:
        st.subheader('各種類排放占比')
        if types[EM].sum()>0:
            st.plotly_chart(px.pie(types,names='排放來源',values=EM,hole=.55,color_discrete_sequence=COLORS),width='stretch',key='fire_pie')
        else: st.info('總排放量為零，無法計算占比。')
    with b:
        st.subheader('各種類排放量')
        st.plotly_chart(px.bar(types,x=EM,y='排放來源',orientation='h',color_discrete_sequence=COLORS),width='stretch',key='fire_type_chart')
    st.dataframe(site_summary,hide_index=True,width='stretch')
section(6,'資料匯出')
if df.empty: st.info('尚無可匯出的紀錄。')
else:
    st.caption('紀錄保留於目前 Streamlit 工作階段，請下載備份。')
    download('下載滅火器排放明細 CSV',view,f'滅火器明細_{selected_year}.csv')
    download('下載各廠區彙總 CSV',site_summary,f'滅火器彙總_{selected_year}.csv')
    download('下載全部年度紀錄 CSV',df,'滅火器全部紀錄.csv')
