from pathlib import Path
import calendar
import hashlib
import math
import pandas as pd
import streamlit as st
from utils.inventory_year import current_year, upload_key, validate_csv_year
from utils.workflow import Workflow, flow_checks
from utils.components import required
from calculators.septic import calculate_building_emissions
from utils.data_schema import records, COLUMNS

KEY = 'septic'
EM = '排放量_kgCO2e'


def section(number, title):
    st.markdown(f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">{number:02d}　{title}</div>', unsafe_allow_html=True)


SEPTIC_FIELDS = ['廠區名稱','設備名稱','建築用途','面積(m2)','每日使用時數','年度使用日數','固定席位數','工作人員數','每人面積(m2)','單位污水量(L/人日)','BOD濃度(mg/L)','Bo','MCF','自訂參數原因']
PARAMS = SEPTIC_FIELDS[8:11]
ROOT = Path(__file__).resolve().parents[1]


from utils.septic_batch import load_parameters, clean_septic


st.title('化糞池逸散排放')
st.caption('Scope 1 ｜ 化糞池污水處理甲烷逸散')
st.divider()
year = current_year()
flow = Workflow('septic', 'septic_draft_v2', ['septic_mode_v2', 'septic_septic_applicable', 'sep_kind_v3', 'sep_site_v3', 'sep_area_v3', 'sep_days_v3', 'sep_hours_v3', 'sep_seats_v3', 'sep_staff_v3', 'sep_equip_v3', 'sep_custom_v3', 'sep_param_v3_*', 'sep_reason_v3'])
flow.progress()

if flow.step == 1:
    flow.restore_inputs()
    st.subheader('活動數據輸入')
    mode = flow.mode('septic_mode_v2')
    input_col, action_col = st.columns([3, 2], gap="large")
    with input_col:
        activity = None
        st.caption('適用於未納入公共污水下水道系統且實際使用化糞池的排放源；以下預設係數依你提供的百貨案例，其他建築須核對。')
        confirmed = flow.required_check('確認本批資料適用化糞池估算方法', 'septic_septic_applicable')
        try:
            factor_table = load_parameters()
        except (ValueError,OSError,KeyError,TypeError) as e:
            st.error(f'參數表讀取失敗：{e}')
            st.stop()
        st.caption('參數來源：data/septic_factors.csv（自動讀取）')
        with st.expander('查看建築物用途參數表'):
            st.dataframe(factor_table, hide_index=True, width='stretch')
        if mode == '手動輸入':
            kind = st.selectbox(required('建築物用途'),factor_table['建築用途'].tolist(),key='sep_kind_v3')
            spec = factor_table.set_index('建築用途').loc[kind]
            method = spec['計算方式']
            a,b = st.columns(2)
            site = a.text_input(required('廠區名稱'),'桃園廠',key='sep_site_v3')
            equip = '化糞池'
            area = a.number_input(required('居室面積 (m²)' if kind in ('旅館客房','一般辦公室') else '營業部分面積 (m²)'),min_value=0.0,key='sep_area_v3')
            days = b.number_input(required('年度使用日數'),min_value=0,max_value=366,value=249,key='sep_days_v3')
            hours = 24.0
            if method != 'area':
                hours = st.number_input(required('每日使用時數'),min_value=0.0,max_value=24.0,value=12.0,key='sep_hours_v3')
                st.caption(f"表列 T 範圍：{spec['T最小值']}～{spec['T最大值']}")
            else:
                st.caption('旅館客房不乘 T；附設餐廳另計。')
            seats = staff = 0
            if method == 'seat_area_time':
                a,b = st.columns(2)
                seats = a.number_input(required('固定席位數'),min_value=0,key='sep_seats_v3')
                staff = b.number_input(required('工作人員數'),min_value=0,key='sep_staff_v3')
            st.caption(f"自動帶入：每人面積 {spec[PARAMS[0]]} m²｜污水量 {spec[PARAMS[1]]} L/人日｜BOD {spec[PARAMS[2]]} mg/L｜AR5")
            overrides = {}
            with st.expander('進階設定（選填）', expanded=False):
                equip = st.text_input('設備／排放源名稱', '化糞池', key='sep_equip_v3')
                custom = st.checkbox('自訂參數（須填寫原因及來源）',key='sep_custom_v3')
                a,b = st.columns(2)
                for i,(col,val) in enumerate([(c,float(spec[c])) for c in PARAMS]+[('Bo',.6),('MCF',.5)]):
                    target = a if i%2==0 else b
                    value = target.number_input(col,min_value=0.0,value=val,disabled=not custom,key=f'sep_param_v3_{kind}_{col}',format='%.4f')
                    if custom: overrides[col] = value
                b.text_input('GWP AR5（CH₄）','28',disabled=True)
                st.caption('Bo、MCF 沿用原案例；正式盤查須確認適用性。')
                if custom: overrides['自訂參數原因'] = st.text_input(required('自訂原因及來源'),key='sep_reason_v3')
            if confirmed and area > 0:
                activity = pd.DataFrame([dict(zip(SEPTIC_FIELDS[:8],[site,equip,kind,area,hours,days,seats,staff])) | overrides])
        else:
            upload = flow.upload('上傳化糞池活動數據 CSV',type=['csv'],key=upload_key('sep_upload_v3'))
            st.download_button('下載化糞池 CSV 範本',pd.DataFrame(columns=['廠區名稱','建築用途','面積(m2)','每日使用時數','年度使用日數','固定席位數','工作人員數']).to_csv(index=False).encode('utf-8-sig'),'化糞池匯入範本.csv','text/csv')
            st.caption('每列指定建築用途；旅館可留空時數，餐飲須填席位及人員數（無固定席位可填0）。設備名稱與自訂參數欄可省略；同廠區有多個化糞池時請填設備名稱。')
            if upload is not None:
                try:
                    raw = pd.read_csv(upload,encoding='utf-8-sig')
                    with st.expander('預覽原始資料'):
                        st.dataframe(raw,hide_index=True,width='stretch')
                    if confirmed: activity = raw
                except (ValueError,OSError,UnicodeError) as e:
                    st.error(f'CSV 讀取失敗：{e}')
        st.markdown('**資料檢查**')
        cleaned = None
        details = None
        if activity is None:
            st.info('請填寫完整資料或上傳 CSV；化糞池須確認適用條件。')
        else:
            try:
                cleaned, details = clean_septic(validate_csv_year(activity, year), year, factor_table)
                if cleaned is not None:
                    st.success(f'已完成 {len(cleaned)} 筆資料的欄位、單位及數值檢查。')
                    with st.expander('查看驗證後資料'):
                        st.dataframe(details[['廠區名稱','建築用途','估算使用人數','年度BOD(t)','提醒']], hide_index=True, width='stretch')
                    with st.expander('查看完整清理資料'):
                        st.dataframe(details.drop(columns=['排放量(tCO2e)','CH4排放量(t)']), hide_index=True, width='stretch')
                    if details['提醒'].ne('').any():
                        st.warning('部分資料 T 超出表列範圍，請核對使用條件。')
            except (ValueError, KeyError, TypeError) as e:
                st.error(f'資料清理失敗：{e}')

        st.caption('依建築用途自動估算使用人數，再計算年度 BOD 與甲烷排放量。')
        with st.expander('查看完整計算公式'):
            st.latex(r'N=\frac{A}{a}\times T\quad\text{(general)}')
            st.latex(r'N=\frac{A}{10}\quad\text{(hotel, default)}')
            st.latex(r'N=\max(A/a,0.75S+W)\times T\quad\text{(restaurant)}')
            st.caption('T = 每日使用時數 / 24；S：固定席位數；W：工作人員數。')
            st.latex(r'BOD_{daily}=\frac{Q\times C}{10^9}')
            st.latex(r'CO_2e\ (t)=N\times D\times BOD_{daily}\times B_o\times MCF\times28')
            st.caption('N：估算人數；A：營業面積；a：每人面積；h：使用時數；D：日數；Q：污水量；C：BOD濃度。')
        ready = cleaned is not None and not cleaned.empty
        fingerprint = hashlib.sha256((cleaned.to_csv(index=False) + (details.to_csv(index=False) if details is not None else '')).encode()).hexdigest() if ready else None
        if st.session_state.get('septic_fingerprint_v2') != fingerprint:
            st.session_state.pop('septic_draft_v2', None)
            st.session_state['septic_fingerprint_v2'] = fingerprint
    with action_col:
        checks = flow_checks(mode, [('廠區名稱', 'sep_site_v3', 'text'), ('建築物用途', 'sep_kind_v3', 'text'), ('面積', 'sep_area_v3', 'positive'), ('年度使用日數', 'sep_days_v3', 'positive')], ready, 'septic')
        flow.summary(checks, ready, len(cleaned) if ready else None)
        if st.button('檢查資料並開始計算', type='primary', use_container_width=True, disabled=not ready, key='septic_calc_v2'):
            st.session_state['septic_draft_v2'] = cleaned.copy()
            flow.calculated(mode, fingerprint, details=details.copy())

        if st.button('查看已確認紀錄', key=flow.key+'_view_records'):
            flow.view_records()

elif flow.step == 2:
    mode = flow.state['mode']
    fingerprint = flow.state.get('fingerprint')
    details = flow.state.get('details')
    st.subheader('計算結果與確認')
    st.info('本批結果尚未新增至紀錄，請核對後按下確認。')
    draft = st.session_state.get('septic_draft_v2')
    if draft is None:
        st.info('尚無待確認的計算結果。')
    else:
        a,b,c = st.columns(3)
        a.metric('盤查廠區', draft['廠區名稱'].nunique())
        b.metric('總排放量 (kgCO₂e)', f'{draft[EM].sum():,.4f}')
        c.metric('總排放量 (tCO₂e)', f'{draft[EM].sum()/1000:,.6f}')
        with st.expander('查看完整計算明細'):
            st.dataframe(draft[['廠區名稱','設備名稱',EM]], hide_index=True, width='stretch')
        with st.expander('查看完整共用紀錄'):
            st.dataframe(draft, hide_index=True, width='stretch')
        if details is not None:
            with st.expander('化糞池計算明細'):
                st.dataframe(details, hide_index=True, width='stretch')
            st.download_button('下載本批化糞池計算明細', details.to_csv(index=False).encode('utf-8-sig'), '化糞池計算明細.csv', 'text/csv')
        old = records(KEY)
        combined = pd.concat([old, draft], ignore_index=True)
        duplicate = combined.duplicated(subset=COLUMNS, keep=False).iloc[len(old):].any()
        if duplicate:
            st.warning('發現完全相同的紀錄（包含本批內重複），請核對，避免重複計入。')
        allow = flow.required_check('確認相同資料屬於不同活動，仍要新增', 'septic_allow_'+fingerprint) if duplicate else True
        reviewed = flow.review()
        b, a = st.columns([1, 2])
        if a.button('確認結果並新增紀錄', type='primary', use_container_width=True, disabled=not (allow and reviewed), key='septic_confirm_v2'):
            st.session_state[KEY+'_data'] = combined
            st.session_state.pop('septic_draft_v2', None)
            st.session_state['septic_notice_v2'] = f'已新增 {len(draft)} 筆紀錄並同步至 Dashboard。'
            flow.saved()
        if b.button('返回修改資料', key='septic_cancel_v2'):
            st.session_state.pop('septic_draft_v2', None)
            flow.back()


else:
    if st.button('＋ 繼續新增活動數據', type='primary', use_container_width=True, key=flow.key+'_new'):
        flow.new_batch()
    st.subheader('碳排放紀錄管理')
    notice = st.session_state.pop('septic_notice_v2', None)
    if notice:
        st.success(notice)
    record_tab, export_tab, history_tab = st.tabs(['紀錄明細', '資料匯出', '歷年紀錄'])
    with record_tab:
        df = records(KEY)
        if df.empty:
            st.info('尚未新增任何紀錄。')
        else:
            selected_year = st.selectbox('紀錄盤查年度', sorted(df['盤查年度'].unique(), reverse=True), key='septic_record_year_v2')
            view = df.loc[df['盤查年度'].eq(selected_year)].copy()
            st.dataframe(view, hide_index=True, width='stretch')
            st.success(f'已確認 {len(view)} 筆，合計 {view[EM].sum():,.4f} kgCO₂e。')
            selected = st.selectbox('選擇要刪除的紀錄', view.index.tolist(), format_func=lambda i: f"第 {i+1} 筆｜{df.loc[i,'廠區名稱']}｜{df.loc[i,'設備名稱']}", key='septic_delete_select_v2')
            if st.button('刪除選定紀錄', key='septic_delete_v2'):
                st.session_state[KEY+'_data'] = df.drop(index=selected).reset_index(drop=True)
                st.rerun()
            site_summary = view.groupby('廠區名稱', as_index=False)[EM].sum()

    with export_tab:
        st.markdown('**資料匯出**')
        if df.empty:
            st.info('尚無可匯出的紀錄。')
        else:
            st.caption('紀錄保留於目前 Streamlit 工作階段，請下載備份。')
            st.download_button('下載化糞池明細 CSV', view.to_csv(index=False).encode('utf-8-sig'), f'化糞池明細_{selected_year}.csv', 'text/csv')
            st.download_button('下載各廠區彙總 CSV', site_summary.to_csv(index=False).encode('utf-8-sig'), f'化糞池彙總_{selected_year}.csv', 'text/csv')
            st.download_button('下載全部年度紀錄 CSV', df.to_csv(index=False).encode('utf-8-sig'), '化糞池全部紀錄.csv', 'text/csv')

    with history_tab:
        flow.history(df, EM, 1)
    st.page_link('page/dashboard.py', label='前往碳排放總覽｜查看圖表分析', icon=':material/dashboard:')
