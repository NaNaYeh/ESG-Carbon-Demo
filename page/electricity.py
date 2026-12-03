import math
import hashlib
import pandas as pd
import streamlit as st
from utils.inventory_year import current_year, upload_key, validate_csv_year
from utils.workflow import Workflow, flow_checks
from utils.components import required
from calculators.electricity import calculate
from utils.data_schema import factors, records, COLUMNS

KEY = 'electricity'
DRAFT_KEY = 'electricity_batch_draft_v2'
EM = '排放量_kgCO2e'
Q = '用電量 (kWh)'

def section(n, title):
    st.markdown(f'<div style="background:#e5efe9;color:#203c36;padding:12px 16px;border-radius:6px;font-size:23px;font-weight:700;margin:24px 0 16px">{n:02d}　{title}</div>', unsafe_allow_html=True)

def load_factor_table():

    df = factors(KEY).copy()

    required = [
        '名稱',
        '單位',
        '係數',
        '來源',
        '適用年度'
    ]

    df.columns = df.columns.str.strip()

    if df.empty or not all(
        col in df.columns for col in required
    ):
        raise ValueError('電力係數 CSV 欄位不完整')

    df = df[required].copy()

    # 排除完全空白的資料列
    df = df.replace(r'^\s*$', pd.NA, regex=True)
    df = df.dropna(how='all')

    if df.empty:
        raise ValueError('CSV 沒有可使用的資料')

    if df.isna().any().any():
        raise ValueError('CSV 有未填寫的必要資料')

    # 轉換數值格式
    df['適用年度'] = pd.to_numeric(
        df['適用年度'].astype(str)
        .str.strip().str.removesuffix('年'),
        errors='raise'
    )

    df['係數'] = pd.to_numeric(
        df['係數'],
        errors='raise'
    )

    # 檢查年度
    if not df['適用年度'].map(
        lambda x: math.isfinite(x) and x == int(x)
    ).all():
        raise ValueError('適用年度須為整數')

    df['適用年度'] = df['適用年度'].astype(int)

    # 檢查年度是否重複
    if df['適用年度'].duplicated().any():
        raise ValueError('同一年度不可有重複排放係數')

    # 檢查係數
    if not df['係數'].map(
        lambda x: math.isfinite(x) and x > 0
    ).all():
        raise ValueError('排放係數須大於零且為有限數值')

    # 檢查單位
    if not df['單位'].eq('kWh').all():
        raise ValueError('電力單位須為 kWh')

    return df.sort_values(
        '適用年度',
        ascending=False
    ).reset_index(drop=True)



def clean_data(activity, year):
    df = activity.copy()
    df.columns = df.columns.str.strip()
    df = df.replace(r'^\s*$', pd.NA, regex=True).dropna(how='all')
    aliases = ['用電量（kWh）', '用電量(kWh)', '用電量', '活動數據']
    if Q not in df.columns:
        matches = [c for c in aliases if c in df.columns]
        if len(matches) == 1:
            df = df.rename(columns={matches[0]: Q})
    if df.empty or not {'廠區名稱', Q}.issubset(df.columns):
        raise ValueError(f'CSV 不可為空，且須包含廠區名稱、{Q}。')
    df['廠區名稱'] = df['廠區名稱'].astype('string').str.strip()
    df[Q] = pd.to_numeric(df[Q].astype('string').str.replace(',', '', regex=False), errors='coerce')
    bad = df['廠區名稱'].isna() | df['廠區名稱'].eq('').fillna(True) | ~df[Q].map(lambda x: pd.notna(x) and math.isfinite(float(x)) and x > 0)
    if '盤查年度' in df:
        bad |= pd.to_numeric(df['盤查年度'].astype('string').str.strip().str.removesuffix('年'), errors='coerce').ne(year).fillna(True)
    for col in ['單位', '活動數據單位']:
        if col in df:
            bad |= ~df[col].astype('string').str.strip().str.lower().isin(['kwh', '度', '度電'])
    bad |= df['廠區名稱'].duplicated(keep=False)
    if bad.any():
        st.error('以下資料有空值、無效用電量、年度／單位不符或廠區重複。本批不計算。')
        st.dataframe(df.loc[bad], hide_index=True, width='stretch')
        return None
    return df[['廠區名稱', Q]].reset_index(drop=True)


def conflicts(df, year, existing):
    if existing.empty:
        return []
    sites = existing.loc[pd.to_numeric(existing['盤查年度'], errors='coerce').eq(year), '廠區名稱'].astype(str).str.strip()
    return sorted(set(df['廠區名稱']) & set(sites))


def calculate_batch(df, year, row):
    factor = float(row['係數'])
    result = []
    for _, r in df.iterrows():
        quantity = float(r[Q])
        result.append(dict(zip(COLUMNS, [int(year), str(r['廠區名稱']), '外購電力', 2, '外購電力', str(row['名稱']), quantity, 'kWh', factor, calculate(quantity, factor), str(row['來源'])])))
    out = pd.DataFrame(result, columns=COLUMNS)
    if not math.isfinite(float(out[EM].sum())):
        raise ValueError('合計排放量超出可計算範圍')
    return out


def display(df):
    out = df.drop(columns=['設備名稱', '月份'], errors='ignore').copy()
    out['排放量_tCO2e'] = out[EM] / 1000
    return out


def download(label, df, filename, key):
    st.download_button(label, df.to_csv(index=False).encode('utf-8-sig'), filename, 'text/csv', key=key, width='stretch')


def render():
    st.title('外購電力排放')
    st.caption('Scope 2 ｜ 外購電力間接排放')
    st.divider()
    year = current_year()
    flow = Workflow('electricity', 'electricity_batch_draft_v2', ['elec_mode_v2', 'elec_site_v2', 'elec_qty_v2'])
    flow.progress()

    if flow.step == 1:
        flow.restore_inputs()
        st.subheader('活動數據輸入')
        try:
            f = load_factor_table()
        except (ValueError, OSError, KeyError) as e:
            st.error(f'無法讀取排放係數：{e}')
            return
        matching = f.loc[f['適用年度'].eq(year)]
        if matching.empty:
            st.error(f'{year} 年沒有適用電力係數，請切換左側盤查年度。')
            return
        row = matching.iloc[0]
        factor = float(row['係數'])
        mode = flow.mode('elec_mode_v2')
        input_col, action_col = st.columns([3, 2], gap="large")
        with input_col:
            st.caption('參數來源：data/electricity_factors.csv（自動讀取）')
            with st.expander('查看歷年電力排放係數'):
                st.dataframe(f, hide_index=True, width='stretch')
            activity = None
            if st.session_state.pop('elec_reset_v2', False):
                st.session_state['elec_qty_v2'] = 0.0
            if mode == '手動輸入':
                a, b = st.columns(2)
                site = a.text_input(required('廠區名稱'), '桃園廠', key='elec_site_v2').strip()
                quantity = b.number_input(required('用電量（kWh）'), min_value=0.0, value=0.0, step=100.0, key='elec_qty_v2')
                if site and quantity > 0:
                    activity = pd.DataFrame([{'廠區名稱': site, Q: quantity}])
            else:
                upload = flow.upload('上傳各廠區用電量 CSV', type=['csv'], key=upload_key('elec_upload_v2'))
                download('下載 CSV 欄位範本', pd.DataFrame(columns=['廠區名稱', Q]), '電力匯入範本.csv', 'elec_template_v2')
                if upload is not None:
                    try:
                        upload.seek(0)
                        activity = pd.read_csv(upload, encoding='utf-8-sig')
                        with st.expander('預覽原始資料'):
                            st.dataframe(activity, hide_index=True, width='stretch')
                    except (ValueError, UnicodeError, OSError) as e:
                        st.error(f'CSV 讀取失敗：{e}')
            st.text_input('排放係數（自動帶入，kgCO₂e/kWh）', value=f'{factor:.6f}', disabled=True)
            st.caption(f"排放來源：{row['名稱']}｜係數來源：{row['來源']}")
            st.markdown('**資料檢查**')
            cleaned = None
            if activity is None:
                st.info('請填寫完整資料，用電量須大於零，或上傳 CSV。')
            else:
                try:
                    cleaned = clean_data(validate_csv_year(activity, year), year)
                    if cleaned is not None:
                        duplicates = conflicts(cleaned, year, records(KEY))
                        if duplicates:
                            st.warning('相同年度已有用電紀錄：' + '、'.join(duplicates) + '。請先刪除原紀錄或修正 CSV。')
                            cleaned = None
                        else:
                            st.success('資料格式、數值及年度＋廠區唯一性檢查通過。')
                            with st.expander('查看驗證後資料'):
                                st.dataframe(cleaned, hide_index=True, width='stretch')
                except (ValueError, TypeError, KeyError) as e:
                    st.error(f'資料清理失敗：{e}')
            with st.expander('查看計算公式'):
                st.latex(r'\mathrm{CO_2e}=\mathrm{Activity}\times\mathrm{Factor}')
                st.caption('1 度電 = 1 kWh；排放量單位為 kgCO₂e，除以 1,000 換算為 tCO₂e。')
            ready = cleaned is not None and not cleaned.empty
            fingerprint = hashlib.sha256((str(year)+mode+str(row.to_dict())+cleaned.to_csv(index=False)).encode()).hexdigest() if ready else None
            if st.session_state.get('elec_fingerprint_v2') != fingerprint or not ready:
                st.session_state.pop(DRAFT_KEY, None)
        with action_col:
            checks = flow_checks(mode, [('廠區名稱', 'elec_site_v2', 'text'), ('用電量', 'elec_qty_v2', 'positive')], ready, 'electricity')
            flow.summary(checks, ready, len(cleaned) if ready else None)
            if st.button('檢查資料並開始計算', type='primary', use_container_width=True, disabled=not ready, key='elec_calc_v2') and ready:
                try:
                    st.session_state[DRAFT_KEY] = calculate_batch(cleaned, year, row)
                    st.session_state['elec_fingerprint_v2'] = fingerprint
                    flow.calculated(mode, fingerprint)

                except (ValueError, ArithmeticError) as e:
                    st.session_state.pop(DRAFT_KEY, None)
                    st.error(f'計算失敗：{e}')

            if st.button('查看已確認紀錄', key=flow.key+'_view_records'):
                flow.view_records()

    elif flow.step == 2:
        mode = flow.state['mode']
        fingerprint = flow.state.get('fingerprint')
        details = flow.state.get('details')
        st.subheader('計算結果與確認')
        st.info('本批結果尚未新增至紀錄，請核對後按下確認。')
        draft = st.session_state.get(DRAFT_KEY)
        if draft is None:
            st.info('尚無待確認的計算結果。')
        else:
            total = draft[EM].sum()
            a, b, c = st.columns(3)
            a.metric('盤查廠區', len(draft))
            b.metric('排放量 (kgCO₂e)', f'{total:,.4f}')
            c.metric('排放量 (tCO₂e)', f'{total/1000:,.6f}')
            with st.expander('查看完整計算明細'):
                st.dataframe(display(draft), hide_index=True, width='stretch')
            reviewed = flow.review()
            b, a = st.columns([1, 2])
            if a.button('確認結果並新增紀錄', type='primary', use_container_width=True, disabled=not reviewed, key='elec_confirm_v2'):
                old = records(KEY)
                if conflicts(draft, year, old):
                    st.error('已有相同年度及廠區紀錄，無法新增。')
                else:
                    st.session_state[KEY+'_data'] = pd.concat([old, draft], ignore_index=True) if not old.empty else draft.copy()
                    st.session_state.pop(DRAFT_KEY, None)
                    st.session_state['elec_notice_v2'] = f'已新增 {len(draft)} 筆，並同步至 Dashboard。'
                    if mode == '手動輸入':
                        st.session_state['elec_reset_v2'] = True
                    flow.saved()
            if b.button('返回修改資料', key='elec_cancel_v2'):
                st.session_state.pop(DRAFT_KEY, None)
                flow.back()

    else:
        if st.button('＋ 繼續新增活動數據', type='primary', use_container_width=True, key=flow.key+'_new'):
            flow.new_batch()
        st.subheader('碳排放紀錄管理')
        notice = st.session_state.pop('elec_notice_v2', None)
        if notice:
            st.success(notice)
        record_tab, export_tab, history_tab = st.tabs(['紀錄明細', '資料匯出', '歷年紀錄'])
        with record_tab:
            df = records(KEY).reset_index(drop=True)
            selected = pd.DataFrame()
            summary = pd.DataFrame()
            if df.empty:
                st.info('尚未新增任何紀錄。')
            else:
                years = sorted(df['盤查年度'].unique().tolist(), reverse=True)
                record_year = st.selectbox('紀錄盤查年度', years, key='elec_record_year_v2')
                selected = df.loc[df['盤查年度'].eq(record_year)].copy()
                total = selected[EM].sum()
                st.dataframe(display(selected), hide_index=True, width='stretch')
                st.success(f'已確認 {len(selected)} 筆，合計 {total:,.4f} kgCO₂e（{total/1000:,.6f} tCO₂e）。')
                idx = st.selectbox('選擇要刪除的紀錄', selected.index.tolist(), format_func=lambda i: f"{df.loc[i,'盤查年度']} 年｜{df.loc[i,'廠區名稱']}", key='elec_delete_select_v2')
                if st.button('刪除選定紀錄', key='elec_delete_v2'):
                    st.session_state[KEY+'_data'] = df.drop(index=idx).reset_index(drop=True)
                    st.rerun()
                summary = selected.groupby('廠區名稱', as_index=False)[['活動數據', EM]].sum().rename(columns={'活動數據': Q})
                summary['排放量_tCO2e'] = summary[EM]/1000
                summary['排放占比 (%)'] = summary[EM]/total*100 if total > 0 else 0.0
                st.caption('各廠區彙總')
                st.dataframe(summary, hide_index=True, width='stretch')
        with export_tab:
            st.markdown('**資料匯出**')
            if selected.empty:
                st.info('確認紀錄後即可下載。')
            else:
                st.caption('紀錄保留於目前 Streamlit 工作階段，請下載備份。')
                download('下載電力碳排放明細 CSV', display(selected), f'電力明細_{record_year}.csv', 'elec_detail_dl_v2')
                download('下載各廠區彙總 CSV', summary, f'電力廠區彙總_{record_year}.csv', 'elec_summary_dl_v2')
                download('下載全部年度紀錄 CSV', display(df), '電力全部年度.csv', 'elec_all_dl_v2')

        with history_tab:
            flow.history(df, EM, 1)
        st.page_link('page/dashboard.py', label='前往碳排放總覽｜查看圖表分析', icon=':material/dashboard:')


if __name__ == '__main__':
    render()
