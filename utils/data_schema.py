from pathlib import Path
from calculators.stationary import KCAL_TO_TJ, GWP_TABLES
import pandas as pd
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
MODULES = {'stationary':'固定燃燒','mobile':'移動燃燒','refrigerant':'冷媒逸散','electricity':'外購電力'}
COLUMNS = ['盤查年度','廠區名稱','設備名稱','排放範疇','排放類別','排放來源','活動數據','活動數據單位','排放係數','排放量_kgCO2e','係數來源']

def factors(key, gwp_version="AR6"):

    # 讀取原本的 CSV
    df = pd.read_csv(
        ROOT / 'data' / f'{key}_factors.csv',
        encoding='utf-8-sig'
    )

    # 只針對固定燃燒及移動燃燒進行換算
    if key in ['stationary', 'mobile']:

        # 統一欄位名稱
        df.columns = (
            df.columns.str.strip()
            .str.replace(' ', '', regex=False)
            .str.replace('₂', '2', regex=False)
            .str.replace('₄', '4', regex=False)
        )

        # 移除完全空白的資料列
        df = df.dropna(how='all').copy()

        # 確認必要欄位
        required = [
            '名稱', '單位', '低位熱值',
            'CO2係數', 'CH4係數', 'N2O係數',
            '來源', '適用年度'
        ]

        missing = [
            col for col in required
            if col not in df.columns
        ]

        if missing:
            raise ValueError(f'CSV 缺少欄位：{missing}')

        # 檢查空值
        if df[required].isna().any().any():
            raise ValueError('CSV 有未填寫的必要資料')

        # 檢查燃料名稱是否重複
        if df['名稱'].duplicated().any():
            raise ValueError('CSV 有重複的燃料名稱')

        # 將熱值及排放係數轉換成數字
        numeric_columns = [
            '低位熱值',
            'CO2係數',
            'CH4係數',
            'N2O係數'
        ]

        for col in numeric_columns:

            df[col] = pd.to_numeric(
                df[col].astype(str)
                .str.replace(',', '', regex=False),
                errors='raise'
            )

        # 取得 GWP 係數
        gwp = GWP_TABLES[gwp_version]

        # 新增綜合排放係數欄位
        df['係數'] = (
            df['低位熱值']
            * KCAL_TO_TJ
            * (
                df['CO2係數'] * gwp['CO2']
                + df['CH4係數'] * gwp['CH4']
                + df['N2O係數'] * gwp['N2O']
            )
        )

        # 補充係數來源及年度
        df['來源'] = (
            df['來源'].astype(str)
            + '｜適用年度：'
            + df['適用年度'].astype(str)
            + '｜GWP：'
            + gwp_version
        )

    return df

def _migrate_septic_records():
    # Older combined page stored septic records in stationary_data.
    old = st.session_state.get('stationary_data')
    if old is None or old.empty or '排放類別' not in old.columns:
        return
    mask = old['排放類別'].eq('化糞池逸散')
    if mask.any():
        existing = st.session_state.get('septic_data', pd.DataFrame(columns=COLUMNS))
        st.session_state['septic_data'] = pd.concat([existing, old.loc[mask]], ignore_index=True)
        st.session_state['stationary_data'] = old.loc[~mask].reset_index(drop=True)


def records(key):
    if key in ('stationary', 'septic'):
        _migrate_septic_records()
    return st.session_state.get(key+'_data', pd.DataFrame(columns=COLUMNS))
def append_record(key, row):
    old = records(key)
    new = pd.DataFrame([row])
    st.session_state[key+'_data'] = new if old.empty else pd.concat([old,new],ignore_index=True)
def all_records():
    frames = [records(k) for k in (*MODULES, "septic", "extinguisher") if not records(k).empty]
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)
