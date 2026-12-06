"""共用批次驗證與計算：由原計算頁移出，供原頁與體驗包共同使用。"""
import math
import pandas as pd
import streamlit as st
from utils.data_schema import COLUMNS
from calculators.mobile import normalize_quantity, calculate_mobile_emissions, FUEL_SPECS
FIELDS = ['廠區名稱', '設備名稱', '燃料種類', '使用量', '單位']
GWP = 'AR5'
EM = '排放量_kgCO2e'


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
