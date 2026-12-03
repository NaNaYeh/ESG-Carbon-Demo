"""全站盤查年度與匯入年度驗證（不變更已確認紀錄）。"""
from pathlib import Path
import pandas as pd
import streamlit as st

YEAR_KEY = 'inventory_year'
DATA = Path(__file__).resolve().parents[1] / 'data'
DRAFT_KEYS = ('sta_draft_v2', 'sta_fingerprint_v2', 'mob_draft_v2',
              'mob_fingerprint_v2', 'ref_result', 'ref_data_key',
              'septic_draft_v2', 'septic_fingerprint_v2', 'fire_draft',
              'fire_fingerprint', 'electricity_batch_draft_v2', 'elec_fingerprint_v2')


def available_years():
    """僅提供電力係數表中有有效係數的年度。"""
    df = pd.read_csv(DATA / 'electricity_factors.csv', encoding='utf-8-sig')
    df.columns = df.columns.str.strip()
    y = pd.to_numeric(df['適用年度'].astype(str).str.strip().str.removesuffix('年'), errors='coerce')
    ef = pd.to_numeric(df['係數'].astype(str).str.replace(',', '', regex=False), errors='coerce')
    valid = y.between(2000, 2100) & y.mod(1).eq(0) & ef.gt(0) & ef.lt(float('inf')) & df['單位'].astype(str).str.strip().str.lower().eq('kwh')
    if not valid.all() or y.duplicated().any() or df.empty:
        raise ValueError('電力係數表有無效或重複年度、單位或係數。')
    return sorted(y.astype(int).tolist(), reverse=True)


def reset_pending():
    for key in list(st.session_state.keys()):
        if key.startswith('_workflow_'):
            st.session_state.pop(key, None)
    for key in DRAFT_KEYS:
        st.session_state.pop(key, None)
    st.session_state['inventory_epoch'] = st.session_state.get('inventory_epoch', 0) + 1
    # 已確認的 *_data 及冷媒明細紀錄均保留。
    # 清除活動量輸入，避免無年度的舊資料被誤計入新年度。
    for key in list(st.session_state.keys()):
        if key.startswith(('sta_qty_v2_', 'mob_qty_v2_')) or key in (
            'ref_qty', 'sep_area_v3', 'fire_qty', 'elec_qty_v2',
            'septic_septic_applicable', 'fire_applicable', 'ref_sample'):
            st.session_state.pop(key, None)


def render_year_selector():
    try:
        years = available_years()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        st.sidebar.error(f'無法建立盤查年度：{exc}')
        st.stop()
    if st.session_state.get(YEAR_KEY) not in years:
        reset_pending()
        st.session_state[YEAR_KEY] = 2025 if 2025 in years else years[0]
    with st.sidebar.container(border=True):
        st.selectbox('全站盤查年度', years, key=YEAR_KEY, on_change=reset_pending,
                     format_func=lambda y: f'{y} 年', label_visibility='visible',
                     help='可選年度依電力係數表；燃料及其他參數仍須核對適用性。')
        st.caption('所有計算模組共用')


def current_year():
    return int(st.session_state[YEAR_KEY])


def show_year():
    year = current_year()
    st.caption(f'盤查年度：{year} 年（同步左側全站設定）')
    return year


def upload_key(base):
    return f'{base}_{current_year()}_{st.session_state.get("inventory_epoch", 0)}'


def validate_csv_year(df, year):
    """CSV 若有盤查年度欄，不接受空白、跨年或不符年度。"""
    df = df.copy()
    df.columns = df.columns.str.strip()
    df = df.dropna(how='all')
    if '盤查年度' in df.columns:
        values = pd.to_numeric(df['盤查年度'].astype('string').str.strip().str.removesuffix('年'), errors='coerce')
        bad = ~values.eq(year).fillna(False)
        if bad.any():
            raise ValueError(f'CSV 盤查年度與全站 {year} 年不符或空白（{int(bad.sum())} 筆）。')
        df['盤查年度'] = values.astype(int)
    return df
