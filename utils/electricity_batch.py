"""共用批次驗證與計算：由原計算頁移出，供原頁與體驗包共同使用。"""
import math
import pandas as pd
import streamlit as st
from calculators.electricity import calculate
from utils.data_schema import factors, COLUMNS
KEY = 'electricity'
EM = '排放量_kgCO2e'
Q = '用電量 (kWh)'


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
