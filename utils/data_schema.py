from pathlib import Path
import pandas as pd
import streamlit as st
ROOT = Path(__file__).resolve().parents[1]
MODULES = {'stationary':'固定燃燒','mobile':'移動燃燒','refrigerant':'冷媒逸散','electricity':'外購電力'}
COLUMNS = ['盤查年度','廠區名稱','設備名稱','排放範疇','排放類別','排放來源','活動數據','活動數據單位','排放係數','排放量_kgCO2e','係數來源']
def factors(key):
    return pd.read_csv(ROOT/'data'/f'{key}_factors.csv')
def records(key):
    return st.session_state.get(key+'_data', pd.DataFrame(columns=COLUMNS))
def append_record(key, row):
    old = records(key)
    new = pd.DataFrame([row])
    st.session_state[key+'_data'] = new if old.empty else pd.concat([old,new],ignore_index=True)
def all_records():
    frames = [records(k) for k in MODULES if not records(k).empty]
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame(columns=COLUMNS)
