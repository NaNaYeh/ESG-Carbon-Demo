from pathlib import Path
import hashlib
import math
import pandas as pd
import streamlit as st
from utils.inventory_year import current_year, upload_key, validate_csv_year
from utils.workflow import Workflow, flow_checks
from utils.components import required
from utils.data_schema import factors, records, COLUMNS
from calculators.mobile import normalize_quantity, calculate_mobile_emissions, FUEL_SPECS

KEY = 'mobile'
GWP = 'AR5'
FIELDS = ['廠區名稱', '設備名稱', '燃料種類', '使用量', '單位']
EM = '排放量_kgCO2e'
DATA = Path(__file__).resolve().parents[1] / 'data'


def section(number, title):
    st.markdown(f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">{number:02d}　{title}</div>', unsafe_allow_html=True)


def fuel_name(value):
    return str(value).strip().replace(' ', '').replace('（', '(').replace('）', ')')


def unit_name(value):
    return str(value).strip().lower().replace('³', '3').replace('公升', 'l').replace('公秉', 'kl')


def clean_data(activity, table, year):
    activity = activity.dropna(how='all').copy()
    activity.columns = activity.columns.str.strip()
    if '設備名稱' not in activity.columns and '車輛編號' in activity.columns:
        activity = activity.rename(columns={'車輛編號': '設備名稱'})
    if activity.empty or not set(FIELDS).issubset(activity.columns):
        raise ValueError('活動數據為空或缺少欄位：' + '、'.join(FIELDS))
    lookup = {fuel_name(r['名稱']): r for _, r in table.iterrows()}
    rows, errors = [], []
    for i, (_, r) in enumerate(activity.iterrows(), 2):
        try:
            if any(pd.isna(r[c]) or not str(r[c]).strip() for c in FIELDS):
                raise ValueError('必要欄位不得空白')
            if '盤查年度' in activity.columns and float(r['盤查年度']) != year:
                raise ValueError('CSV 年度與選定盤查年度不符')
            name = fuel_name(r['燃料種類'])
            if name not in lookup:
                raise ValueError('無對應燃料參數：' + name)
            f = lookup[name]
            amount = float(str(r['使用量']).replace(',', ''))
            if not math.isfinite(amount) or amount <= 0:
                raise ValueError('使用量須為有限且大於零的數字')
            quantity = normalize_quantity(amount, unit_name(r['單位']), unit_name(f['單位']))
            factor = float(f['係數'])
            if not math.isfinite(quantity * factor) or factor <= 0:
                raise ValueError('排放量或係數異常')
            rows.append(dict(zip(COLUMNS, [int(year), str(r['廠區名稱']).strip(), str(r['設備名稱']).strip(), 1, '移動燃燒', str(f['名稱']), quantity, str(f['單位']), factor, 0.0, str(f['來源'])])))
        except (ValueError, TypeError, KeyError, OverflowError) as e:
            errors.append({'CSV 資料列（含表頭）': i, '問題': str(e)})
    if errors:
        st.error('資料檢查失敗，請修正後重新匯入；本批不進行計算。')
        st.dataframe(pd.DataFrame(errors), hide_index=True, width="stretch")
        return None
    return pd.DataFrame(rows, columns=COLUMNS)



def calculate_batch(cleaned, table):
    result = cleaned.copy()
    lookup = {fuel_name(r['名稱']): r for _, r in table.iterrows()}
    specs = {fuel_name(v.name): k for k, v in FUEL_SPECS.items()}
    for i, row in result.iterrows():
        name = fuel_name(row['排放來源'])
        f = lookup[name]
        calc = calculate_mobile_emissions(
            fuel_key=specs[name], amount=float(row['活動數據']),
            unit=unit_name(row['活動數據單位']), gwp_version=GWP,
            custom_lhv_kcal=float(f['低位熱值']),
            custom_ef_kg_per_tj={gas: float(f[gas+'係數']) for gas in ('CO2','CH4','N2O')},
        )
        total = calc['total_co2e_kg']
        if not math.isfinite(total) or not math.isclose(total, float(row['活動數據'])*float(row['排放係數']), rel_tol=1e-10):
            raise ValueError('排放量與綜合係數不一致')
        result.loc[i, EM] = total
    return result


st.title('移動燃燒排放')
st.caption('Scope 1 ｜ 公司車輛及移動設備燃料使用')
st.divider()
year = current_year()
flow = Workflow('mobile', 'mob_draft_v2', ['mob_mode_v2', 'mob_site_v2', 'mob_fuel_v2', 'mob_equip_v2', 'mob_qty_v2_*'])
flow.progress()

if flow.step == 1:
    flow.restore_inputs()
    st.subheader('活動數據輸入')
    mode = flow.mode('mob_mode_v2')
    input_col, action_col = st.columns([3, 2], gap="large")
    with input_col:
        activity = None
        table = None
        try:
            table = factors(KEY, GWP)
            if table.empty or table['名稱'].map(fuel_name).duplicated().any():
                raise ValueError('燃料參數表為空或名稱重複')
            for col in ['低位熱值', 'CO2係數', 'CH4係數', 'N2O係數', '係數']:
                if not table[col].map(lambda x: math.isfinite(float(x)) and float(x) >= 0).all():
                    raise ValueError('燃料參數包含異常數值：' + col)
            if not table['係數'].gt(0).all():
                raise ValueError('排放係數須大於零')
            specs = {fuel_name(v.name): v for v in FUEL_SPECS.values()}
            for _, f in table.iterrows():
                spec = specs.get(fuel_name(f['名稱']))
                if spec is None or unit_name(f['單位']) != unit_name(spec.default_unit):
                    raise ValueError('CSV 燃料或單位與計算模組不符：' + str(f['名稱']))
            st.caption('參數來源：data/mobile_factors.csv（自動讀取）｜GWP：AR5')
            with st.expander('查看燃料排放參數表'):
                st.dataframe(table, hide_index=True, width="stretch")
            if mode == '手動輸入':
                a, b = st.columns(2)
                site = a.text_input(required('廠區名稱'), '桃園廠', key='mob_site_v2')
                name = b.selectbox(required('燃料種類'), table['名稱'].tolist(), key='mob_fuel_v2')
                equip = a.text_input(required('車輛／移動設備名稱'), '公務車 A', key='mob_equip_v2')
                f = table.loc[table['名稱'].eq(name)].iloc[0]
                qty = b.number_input(required(f"使用量（{f['單位']}）"), min_value=0.0, step=0.1, format='%.3f', key='mob_qty_v2_'+name)
                a.text_input('低位熱值（自動帶入）', value=f"{f['低位熱值']:,.0f} kcal/{f['單位']}", disabled=True)
                b.text_input('排放係數（自動帶入）', value=f"{f['係數']:.6f} kgCO₂e/{f['單位']}", disabled=True)
                st.caption(str(f['來源']))
                if qty > 0:
                    activity = pd.DataFrame([[site,equip,name,qty,f['單位']]], columns=FIELDS)
            else:
                upload = flow.upload('上傳移動燃燒活動數據 CSV', type=['csv'], key=upload_key('mob_upload_v2'))
                st.download_button('下載 CSV 欄位範本', pd.DataFrame(columns=FIELDS).to_csv(index=False).encode('utf-8-sig'), '移動燃燒匯入範本.csv', 'text/csv')
                if upload is not None:
                    activity = pd.read_csv(upload, encoding='utf-8-sig')
                    with st.expander('預覽原始資料'):
                        st.dataframe(activity, hide_index=True, width="stretch")
        except (OSError, ValueError, KeyError, TypeError, UnicodeError) as e:
            st.error(f'資料讀取失敗：{e}')
            activity = None

        st.markdown('**資料檢查**')
        cleaned = None
        if activity is None:
            st.info('請填寫完整資料或上傳 CSV，使用量須大於零。')
        else:
            try:
                cleaned = clean_data(validate_csv_year(activity, year), table, year)
                if cleaned is not None:
                    st.success(f'已完成 {len(cleaned)} 筆資料的燃料比對、單位轉換及數值檢查。')
                    with st.expander('查看驗證後資料'):
                        st.dataframe(cleaned.drop(columns=[EM]), hide_index=True, width="stretch")
            except (ValueError, KeyError, TypeError) as e:
                st.error(f'資料清理失敗：{e}')

        st.warning('本頁採用移動燃燒 CSV 係數及 AR5。正式盤查前請核對燃料、車輛適用性、係數來源及年度。')
        if table is not None and '適用年度' in table and not table['適用年度'].astype(str).str.strip().eq(str(year)).all():
            st.warning('盤查年度與部分係數適用年度不同，目前僅供試算。')
        with st.expander('查看計算公式'):
            st.latex(r'EF=LHV\times 4.1868\times10^{-9}\times(EF_{CO_2}+28EF_{CH_4}+265EF_{N_2O})')
            st.latex(r'CO_2e\ (kg)=Q\times EF')
            st.caption('Q 為轉換至係數對應單位的使用量；EF 為綜合排放係數。')
        ready = cleaned is not None and not cleaned.empty
        fingerprint = hashlib.sha256(cleaned.to_csv(index=False).encode()).hexdigest() if ready else None
        if st.session_state.get('mob_fingerprint_v2') != fingerprint:
            st.session_state.pop('mob_draft_v2', None)
            st.session_state['mob_fingerprint_v2'] = fingerprint
    with action_col:
        checks = flow_checks(mode, [('廠區名稱', 'mob_site_v2', 'text'), ('車輛／移動設備名稱', 'mob_equip_v2', 'text'), ('燃料種類', 'mob_fuel_v2', 'text'), ('使用量', 'mob_qty_v2_', 'prefix')], ready, 'mobile')
        flow.summary(checks, ready, len(cleaned) if ready else None)
        if st.button('檢查資料並開始計算', type='primary', use_container_width=True, disabled=not ready, key='mob_calc_v2'):
            try:
                result = calculate_batch(cleaned, table)
                st.session_state['mob_draft_v2'] = result
                flow.calculated(mode, fingerprint)

            except (ValueError, KeyError, TypeError, OverflowError) as e:
                st.session_state.pop('mob_draft_v2', None)
                st.error(f'計算失敗：{e}')


        if st.button('查看已確認紀錄', key=flow.key+'_view_records'):
            flow.view_records()

elif flow.step == 2:
    mode = flow.state['mode']
    fingerprint = flow.state.get('fingerprint')
    details = flow.state.get('details')
    st.subheader('計算結果與確認')
    st.info('本批結果尚未新增至紀錄，請核對後按下確認。')
    draft = st.session_state.get('mob_draft_v2')
    if draft is None:
        st.info('尚無待確認的計算結果。')
    else:
        a,b,c = st.columns(3)
        a.metric('盤查廠區', draft['廠區名稱'].nunique())
        b.metric('總排放量 (kgCO₂e)', f'{draft[EM].sum():,.4f}')
        c.metric('總排放量 (tCO₂e)', f'{draft[EM].sum()/1000:,.6f}')
        with st.expander('查看完整計算明細'):
            st.dataframe(draft, hide_index=True, width="stretch")
        old = records(KEY)
        combined = pd.concat([old, draft], ignore_index=True)
        duplicate = combined.duplicated(subset=COLUMNS, keep=False).iloc[len(old):].any()
        if duplicate:
            st.warning('發現完全相同的紀錄（包含本批內重複），請核對，避免重複計入。')
        allow = flow.required_check('確認相同資料屬於不同活動，仍要新增', 'mob_allow_'+fingerprint) if duplicate else True
        reviewed = flow.review()
        b, a = st.columns([1, 2])
        if a.button('確認結果並新增紀錄', type='primary', use_container_width=True, disabled=not (allow and reviewed), key='mob_confirm_v2'):
            st.session_state[KEY+'_data'] = combined
            st.session_state.pop('mob_draft_v2', None)
            st.session_state['mob_notice_v2'] = f'已新增 {len(draft)} 筆紀錄並同步至 Dashboard。'
            flow.saved()
        if b.button('返回修改資料', key='mob_cancel_v2'):
            st.session_state.pop('mob_draft_v2', None)
            flow.back()


else:
    if st.button('＋ 繼續新增活動數據', type='primary', use_container_width=True, key=flow.key+'_new'):
        flow.new_batch()
    st.subheader('碳排放紀錄管理')
    notice = st.session_state.pop('mob_notice_v2', None)
    if notice:
        st.success(notice)
    record_tab, export_tab, history_tab = st.tabs(['紀錄明細', '資料匯出', '歷年紀錄'])
    with record_tab:
        df = records(KEY)
        if df.empty:
            st.info('尚未新增任何紀錄。')
        else:
            selected_year = st.selectbox('紀錄盤查年度', sorted(df['盤查年度'].unique(), reverse=True), key='mob_record_year_v2')
            view = df.loc[df['盤查年度'].eq(selected_year)].copy()
            st.dataframe(view, hide_index=True, width="stretch")
            st.success(f'已確認 {len(view)} 筆，合計 {view[EM].sum():,.4f} kgCO₂e。')
            selected = st.selectbox('選擇要刪除的紀錄', view.index.tolist(), format_func=lambda i: f"第 {i+1} 筆｜{df.loc[i,'廠區名稱']}｜{df.loc[i,'設備名稱']}", key='mob_delete_select_v2')
            if st.button('刪除選定紀錄', key='mob_delete_v2'):
                st.session_state[KEY+'_data'] = df.drop(index=selected).reset_index(drop=True)
                st.rerun()
            site_summary = view.groupby('廠區名稱', as_index=False)[EM].sum()

    with export_tab:
        st.markdown('**資料匯出**')
        if df.empty:
            st.info('尚無可匯出的紀錄。')
        else:
            st.caption('紀錄保留於目前 Streamlit 工作階段，請下載備份。')
            st.download_button('下載移動燃燒明細 CSV', view.to_csv(index=False).encode('utf-8-sig'), f'移動燃燒明細_{selected_year}.csv', 'text/csv')
            st.download_button('下載各廠區彙總 CSV', site_summary.to_csv(index=False).encode('utf-8-sig'), f'移動燃燒彙總_{selected_year}.csv', 'text/csv')
            st.download_button('下載全部年度紀錄 CSV', df.to_csv(index=False).encode('utf-8-sig'), '移動燃燒全部紀錄.csv', 'text/csv')

    with history_tab:
        flow.history(df, EM, 1)
    st.page_link('page/dashboard.py', label='前往碳排放總覽｜查看圖表分析', icon=':material/dashboard:')
