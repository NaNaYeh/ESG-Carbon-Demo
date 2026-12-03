from pathlib import Path
import hashlib
import math
import pandas as pd
import streamlit as st
from utils.inventory_year import show_year, upload_key, validate_csv_year
import plotly.express as px
from utils.data_schema import append_record, records as shared_records

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
EMISSION = '碳排放量 (tCO2e)'
QUANTITY = '總原始填充量 (kg)'
RECORDS_KEY = 'ref_confirmed_records'
COLORS = ['#287b68', '#81b5a6', '#a7c4b5', '#d4b77b', '#52796f', '#cad2c5']


def section(number, title):
    st.markdown(f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">{number}　{title}</div>', unsafe_allow_html=True)


def calculate(quantity, rate, gwp):
    return quantity * rate * gwp / 1000


def load_csv(upload, filename):
    df = pd.read_csv(upload if upload is not None else DATA / filename, encoding='utf-8-sig')
    df.columns = df.columns.str.strip()
    return df


def normalize_keys(df):
    df = df.copy()
    for col in ['名稱', '冷媒型號']:
        df[col] = df[col].astype('string').str.strip()
    df['冷媒型號'] = df['冷媒型號'].str.upper()
    df['名稱'] = df['名稱'].replace({'工業冷凍、冷藏裝備': '工業冷凍、冷藏裝備，包括食品加工及冷藏'})
    return df


def numeric(series):
    return pd.to_numeric(series.astype(str).str.replace(',', '', regex=False), errors='coerce')


def clean_data(activity, factors):
    activity = normalize_keys(activity)
    factors = normalize_keys(factors)
    activity['廠區名稱'] = activity['廠區名稱'].astype('string').str.strip()
    activity[QUANTITY] = numeric(activity[QUANTITY])
    factors['GWP'] = numeric(factors['GWP'])
    rates = factors['逸散率'].astype(str).str.strip()
    if not rates.str.endswith('%').all():
        raise ValueError('逸散率請統一使用百分比格式，例如 0.60%。')
    factors['逸散率'] = numeric(rates.str.replace('%', '', regex=False)) / 100
    if not factors['單位'].astype(str).str.strip().str.lower().eq('kg').all():
        raise ValueError('係數表單位必須為 kg。')
    keys = ['名稱', '冷媒型號']
    if factors.duplicated(keys).any() or factors[keys].isna().any().any() or factors[keys].eq('').any().any():
        raise ValueError('係數表有重複或缺少比對欄位。')
    # 僅保留活動數據必要欄位，避免匯入舊計算結果造成欄位衝突
    activity = activity[['廠區名稱', '名稱', '冷媒型號', QUANTITY]]
    result = activity.merge(factors[keys + ['GWP', '逸散率']], on=keys, how='left', validate='many_to_one', indicator=True)
    invalid = (result['_merge'].ne('both') | result[QUANTITY].isna() | result[QUANTITY].lt(0) | result[QUANTITY].isin([math.inf, -math.inf]) | result['GWP'].isna() | result['GWP'].le(0) | result['GWP'].isin([math.inf, -math.inf]) | result['逸散率'].isna() | ~result['逸散率'].between(0, 1) | result['廠區名稱'].isna() | result['廠區名稱'].eq('').fillna(True))
    if invalid.any():
        st.error('以下資料無法正確計算，請修正 CSV 後重新載入。')
        st.dataframe(result.loc[invalid], use_container_width=True, hide_index=True)
        return None
    return result.drop(columns='_merge')


def to_shared_rows(result):
    """轉換成 Dashboard 共用欄位；排放量一律使用 kgCO2e。"""
    rows = []
    for _, r in result.iterrows():
        factor = float(r['逸散率']) * float(r['GWP'])
        rows.append({
            '盤查年度': int(r['盤查年度']),
            '廠區名稱': str(r['廠區名稱']),
            '設備名稱': str(r['名稱']),
            '排放範疇': 1,
            '排放類別': '冷媒逸散',
            '排放來源': str(r['冷媒型號']),
            '活動數據': float(r[QUANTITY]),
            '活動數據單位': 'kg',
            '排放係數': factor,
            '排放量_kgCO2e': float(r[EMISSION]) * 1000,
            '係數來源': f"refrigerant_factors.csv｜逸散率：{r['逸散率']:.2%}｜GWP：{r['GWP']}｜版本及適用性待核對"
        })
    return rows


def save_confirmed(result):
    """同時更新冷媒明細及共用紀錄；失敗時還原共用紀錄。"""
    rows = to_shared_rows(result)
    new_detail = pd.concat([st.session_state[RECORDS_KEY], result.copy()], ignore_index=True)
    shared_key = 'refrigerant_data'
    existed = shared_key in st.session_state
    old_shared = shared_records('refrigerant').copy()
    try:
        for row in rows:
            append_record('refrigerant', row)
        st.session_state[RECORDS_KEY] = new_detail
    except Exception:
        if existed:
            st.session_state[shared_key] = old_shared
        else:
            st.session_state.pop(shared_key, None)
        raise


def bar_chart(data, category, color, key):
    summary = data.groupby(category, as_index=False)[EMISSION].sum().sort_values(EMISSION, ascending=False)
    fig = px.bar(summary, x=EMISSION, y=category, orientation='h', text=EMISSION, color_discrete_sequence=[color], labels={EMISSION: '碳排放量 (tCO₂e)'})
    fig.update_traces(texttemplate='%{x:.4f}', textposition='outside', cliponaxis=False, hovertemplate='%{y}<br>%{x:.6f} tCO₂e<extra></extra>')
    fig.update_layout(height=max(300, len(summary)*55+100), template='plotly_white', showlegend=False, margin=dict(l=15, r=80, t=20, b=30), yaxis=dict(autorange='reversed', title=None), xaxis=dict(rangemode='tozero'))
    st.plotly_chart(fig, use_container_width=True, key=key)
    return summary


st.title('冷媒逸散排放')
st.caption('Scope 1 ｜冷氣及冷凍設備冷媒逸散')
st.divider()

# 已確認紀錄獨立於待確認結果，切換輸入或頁面時不會清除
if RECORDS_KEY not in st.session_state:
    st.session_state[RECORDS_KEY] = pd.DataFrame()
if st.session_state.pop('ref_reset_qty', False):
    st.session_state['ref_qty'] = 0.0

# 01 資料讀取
section('01', '資料讀取')
year = show_year()
mode = st.radio('資料輸入方式', ['手動輸入', 'CSV 批次匯入'], horizontal=True, key='ref_mode')
activity = None
factors = None
message = '請填寫廠區名稱及大於零的原始填充量。'
try:
    factors = normalize_keys(load_csv(None, 'refrigerant_factors.csv'))
    st.caption('參數來源：data/refrigerant_factors.csv（自動讀取）')
    with st.expander('查看冷媒參數表'):
        st.dataframe(factors, use_container_width=True, hide_index=True)
    if mode == '手動輸入':
        a, b = st.columns(2)
        with a:
            site = st.text_input('廠區名稱', value='桃園廠', key='ref_site').strip()
            device = st.selectbox('設備類型', factors['名稱'].dropna().unique(), key='ref_device')
        with b:
            subset = factors.loc[factors['名稱'].eq(device)]
            refrigerant = st.selectbox('冷媒型號', subset['冷媒型號'].dropna().unique(), key='ref_type')
            quantity = st.number_input(QUANTITY, min_value=0.0, value=0.0, step=0.1, format='%.3f', key='ref_qty')
        chosen = subset.loc[subset['冷媒型號'].eq(refrigerant)]
        if len(chosen) != 1:
            raise ValueError('選取的設備及冷媒參數不唯一。')
        a, b = st.columns(2)
        a.text_input('逸散率（自動帶入）', value=str(chosen.iloc[0]['逸散率']), disabled=True)
        b.text_input('GWP（自動帶入）', value=str(chosen.iloc[0]['GWP']), disabled=True)
        if site and quantity > 0:
            activity = pd.DataFrame([{'廠區名稱': site, '名稱': device, '冷媒型號': refrigerant, QUANTITY: quantity}])
    else:
        upload = st.file_uploader('上傳廠區別冷媒 CSV', type=['csv'], key=upload_key('ref_activity'))
        template = pd.DataFrame(columns=['廠區名稱', '名稱', '冷媒型號', QUANTITY])
        st.download_button('下載 CSV 欄位範本', template.to_csv(index=False).encode('utf-8-sig'), '冷媒匯入範本.csv', 'text/csv')
        use_sample = False
        if upload is None:
            st.info('尚未上傳 CSV。若專案內有廠區別冷媒.csv，可載入示範資料。')
            use_sample = st.checkbox('載入專案內的廠區別冷媒.csv', key='ref_sample')
        if upload is not None or use_sample:
            activity = load_csv(upload, '廠區別冷媒.csv')
            if activity.empty:
                activity = None
                raise ValueError('活動數據不可為空。')
            st.success(f'已讀取 {len(activity)} 筆活動數據。')
            st.dataframe(activity, use_container_width=True, hide_index=True)
        message = '請先上傳 CSV 或載入示範資料。'
except (OSError, ValueError, KeyError, UnicodeError, pd.errors.ParserError) as e:
    st.error(f'資料讀取失敗：{e}')
    activity = None

# 02 資料清理
section('02', '資料清理')
df = None
if activity is None:
    st.info(message)
else:
    try:
        df = clean_data(validate_csv_year(activity, year), factors)
        if df is not None:
            st.success('已完成 GWP、逸散率轉換及設備名稱與冷媒型號比對。')
            if mode == 'CSV 批次匯入':
                selected = st.selectbox('選擇廠區', ['全部廠區'] + sorted(df['廠區名稱'].unique().tolist()), key='ref_filter')
                if selected != '全部廠區':
                    df = df.loc[df['廠區名稱'].eq(selected)].copy()
            st.dataframe(df, use_container_width=True, hide_index=True, column_config={'逸散率': st.column_config.NumberColumn(format='percent')})
    except (ValueError, KeyError, TypeError) as e:
        st.error(f'資料清理失敗：{e}')
        df = None

# 03 碳排放計算
section('03', '碳排放計算')
st.warning('本頁依提供的 CSV 逸散率試算；目前係數屬初始排放率，若為既有設備年度運行盤查，須確認並改用適用係數。GWP 版本及來源亦需核對。')
st.latex(r'CO_{2}e\ (t)=\frac{Q\times R\times GWP}{1000}')
st.caption('Q：原始填充量 (kg)；R：逸散率（小數）；GWP：全球暖化潛勢。')
ready = df is not None and not df.empty
data_key = hashlib.sha256((str(year) + mode + df.to_csv(index=False)).encode('utf-8')).hexdigest() if ready else None
# 輸入變動後清除舊結果，避免顯示過期資料
if st.session_state.get('ref_data_key') != data_key:
    st.session_state.pop('ref_result', None)
    st.session_state.pop('ref_data_key', None)
if st.button('開始計算', type='primary', disabled=not ready, key='ref_calculate') and ready:
    result = df.copy()
    result['估算逸散量 (kg)'] = result[QUANTITY] * result['逸散率']
    result[EMISSION] = calculate(result[QUANTITY], result['逸散率'], result['GWP'])
    result.insert(0, '盤查年度', int(year))
    st.session_state['ref_result'] = result
    st.session_state['ref_data_key'] = data_key

# 04 計算結果
section('04', '計算結果')
result = st.session_state.get('ref_result') if ready and st.session_state.get('ref_data_key') == data_key else None
if result is None:
    st.info('尚無計算結果，請先完成資料讀取並點選「開始計算」。')
else:
    st.success('冷媒碳排放量計算完成！')
    total_emission = result[EMISSION].sum()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric('盤查廠區', result['廠區名稱'].nunique())
    c2.metric('冷媒種類', result['冷媒型號'].nunique())
    c3.metric('總原始填充量 (kg)', f'{result[QUANTITY].sum():,.2f}')
    c4.metric('總碳排放量 (tCO₂e)', f'{total_emission:,.4f}')
    st.subheader('冷媒碳排放計算明細')
    st.dataframe(result, hide_index=True, use_container_width=True, column_config={'逸散率': st.column_config.NumberColumn(format='percent'), '估算逸散量 (kg)': st.column_config.NumberColumn(format='%.4f'), EMISSION: st.column_config.NumberColumn(format='%.6f')})
    st.info('請確認盤查年度、原始填充量、逸散率、GWP 及係數來源。')
    if mode == 'CSV 批次匯入':
        st.caption('確認後會新增本批全部資料；請勿重複確認同一批 CSV，以免重複計算。')
    a, b = st.columns(2)
    if a.button('確認結果並新增紀錄', type='primary', key='ref_add_record'):
        try:
            save_confirmed(result)
        except Exception as e:
            st.error(f'新增紀錄失敗，請重新確認：{e}')
        else:
            st.session_state['ref_notice'] = f'已成功新增 {len(result)} 筆冷媒紀錄，並同步至 Dashboard。'
            st.session_state.pop('ref_result', None)
            st.session_state.pop('ref_data_key', None)
            if mode == '手動輸入':
                st.session_state['ref_reset_qty'] = True
            st.rerun()
    if b.button('取消', key='ref_cancel'):
        st.session_state.pop('ref_result', None)
        st.session_state.pop('ref_data_key', None)
        st.rerun()

# 05 碳排放紀錄表與圖表
section('05', '碳排放紀錄表')
notice = st.session_state.pop('ref_notice', None)
if notice:
    st.success(notice)
records = st.session_state[RECORDS_KEY]
if records.empty:
    st.info('尚未新增任何紀錄。請先計算並確認結果。')
else:
    years = sorted(records['盤查年度'].unique().tolist(), reverse=True)
    selected_year = st.selectbox('紀錄盤查年度', years, key='ref_record_year')
    result = records.loc[records['盤查年度'].eq(selected_year)].copy()
    total_emission = result[EMISSION].sum()
    st.dataframe(result, hide_index=True, use_container_width=True, column_config={'逸散率': st.column_config.NumberColumn(format='percent'), EMISSION: st.column_config.NumberColumn(format='%.6f')})
    st.success(f'已確認 {len(result)} 筆，合計 {total_emission*1000:,.4f} kgCO₂e（{total_emission:,.6f} tCO₂e）。')
    st.caption('以下圖表依選定年度的全部已確認紀錄統計，不受目前輸入廠區影響。')
    st.subheader('各廠區冷媒碳排放量')
    site_summary = bar_chart(result, '廠區名稱', COLORS[0], 'ref_site_chart')
    left, right = st.columns(2)
    with left:
        st.subheader('冷媒型號碳排放占比')
        type_summary = result.groupby('冷媒型號', as_index=False)[EMISSION].sum()
        if total_emission > 0:
            fig = px.pie(type_summary, names='冷媒型號', values=EMISSION, hole=0.55, color_discrete_sequence=COLORS)
            fig.update_traces(textinfo='percent+label', hovertemplate='%{label}<br>碳排放量：%{value:.6f} tCO₂e<br>占比：%{percent}<extra></extra>')
            fig.update_layout(height=380, template='plotly_white', margin=dict(l=10, r=10, t=20, b=20), legend=dict(orientation='h', y=-0.1), annotations=[dict(text=f'{total_emission:,.4f}<br>tCO₂e', x=0.5, y=0.5, font=dict(size=16), showarrow=False)])
            st.plotly_chart(fig, use_container_width=True, key='ref_type_chart')
        else:
            st.info('總碳排放量為零，無法計算占比。')
    with right:
        st.subheader('各設備類型碳排放量')
        bar_chart(result, '名稱', COLORS[1], 'ref_device_chart')
    st.subheader('各廠區碳排放彙總表')
    site_summary['碳排放占比 (%)'] = site_summary[EMISSION] / total_emission * 100 if total_emission > 0 else 0.0
    st.dataframe(site_summary, hide_index=True, use_container_width=True, column_config={EMISSION: st.column_config.NumberColumn(format='%.6f'), '碳排放占比 (%)': st.column_config.NumberColumn(format='%.2f%%')})
    st.subheader('資料下載')
    st.caption('紀錄保留於目前 Streamlit 工作階段；重新整理或重啟可能清除。請下載備份。已確認的新紀錄會同步至共用 Dashboard。')
    d1, d2 = st.columns(2)
    with d1:
        st.download_button('下載冷媒碳排放明細 CSV', result.to_csv(index=False).encode('utf-8-sig'), file_name=f'冷媒碳排放明細_{selected_year}.csv', mime='text/csv', use_container_width=True)
    with d2:
        st.download_button('下載各廠區碳排放彙總 CSV', site_summary.to_csv(index=False).encode('utf-8-sig'), file_name=f'冷媒碳排放彙總_{selected_year}.csv', mime='text/csv', use_container_width=True)

    st.download_button('下載全部年度冷媒紀錄 CSV', records.to_csv(index=False).encode('utf-8-sig'), file_name='冷媒全部紀錄.csv', mime='text/csv', key='ref_download_all')
