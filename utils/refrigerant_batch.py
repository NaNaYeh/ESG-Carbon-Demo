"""共用批次驗證與計算：由原計算頁移出，供原頁與體驗包共同使用。"""
import math
import pandas as pd
import streamlit as st
EMISSION = '碳排放量 (tCO2e)'
QUANTITY = '總原始填充量 (kg)'


def calculate(quantity, rate, gwp):
    return quantity * rate * gwp / 1000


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
