"""2025 體驗包：使用原計算函式，標記來源，避免重複及混用。"""
from pathlib import Path
import math
import pandas as pd
import streamlit as st
from utils.data_schema import COLUMNS, factors, records
from utils.inventory_year import current_year, validate_csv_year
from utils import stationary_batch as sta, mobile_batch as mob, refrigerant_batch as ref, septic_batch as sep, electricity_batch as elec
from calculators import extinguisher as fire

YEAR = 2025
DATA = Path(__file__).resolve().parents[1] / 'data' / 'demo'
TAG = '【企業體驗包2025】'
SCOPE1 = ('stationary','mobile','refrigerant','septic','extinguisher')
KEYS = (*SCOPE1,'electricity')
LABELS = dict(zip(KEYS, ['固定燃燒','移動燃燒','冷媒逸散','化糞池逸散','滅火器逸散','外購電力']))
DETAIL = 'ref_confirmed_records'
EM = '排放量_kgCO2e'


def tagged(df, column='係數來源'):
    if column not in df:
        return pd.Series(False, index=df.index, dtype=bool)
    return df[column].fillna('').astype(str).str.startswith(TAG)


def activity(key):
    return validate_csv_year(pd.read_csv(DATA / f'{key}.csv', encoding='utf-8-sig'), YEAR)


def fuel_table(key, module):
    t = factors(key, 'AR5')
    if t.empty or t['名稱'].map(module.fuel_name).duplicated().any():
        raise ValueError('燃料係數表為空或重複')
    for col in ['低位熱值','CO2係數','CH4係數','N2O係數','係數']:
        if not t[col].map(lambda x: math.isfinite(float(x)) and float(x)>=0).all():
            raise ValueError('燃料係數異常')
    if not t['係數'].gt(0).all():
        raise ValueError('燃料係數須大於零')
    return t


def calculate_case(key):
    a = activity(key); detail = None
    if key == 'stationary':
        result = sta.clean_data(a, fuel_table(key,sta), YEAR)
    elif key == 'mobile':
        t = fuel_table(key,mob); cleaned = mob.clean_data(a,t,YEAR)
        result = None if cleaned is None else mob.calculate_batch(cleaned,t)
    elif key == 'refrigerant':
        detail = ref.clean_data(a,pd.read_csv(DATA.parent/'refrigerant_factors.csv',encoding='utf-8-sig').rename(columns=lambda x:x.strip()))
        if detail is None: raise ValueError('冷媒資料驗證失敗')
        detail['估算逸散量 (kg)'] = detail[ref.QUANTITY]*detail['逸散率']
        detail[ref.EMISSION] = ref.calculate(detail[ref.QUANTITY],detail['逸散率'],detail['GWP'])
        detail.insert(0,'盤查年度',YEAR)
        result = pd.DataFrame(ref.to_shared_rows(detail),columns=COLUMNS)
        detail['體驗資料來源'] = TAG+'模擬活動數據；初始逸散率試算'
    elif key == 'septic':
        result,_ = sep.clean_septic(a,YEAR,sep.load_parameters())
    elif key == 'extinguisher':
        d,_,_ = fire.run_ghg_calculation(a,fire.load_factors()); result = fire.to_shared_rows(d,YEAR)
    elif key == 'electricity':
        t = elec.load_factor_table(); t = t[t['適用年度'].eq(YEAR)]
        if len(t)!=1: raise ValueError('缺少唯一 2025 年電力係數')
        cleaned = elec.clean_data(a,YEAR)
        result = None if cleaned is None else elec.calculate_batch(cleaned,YEAR,t.iloc[0])
    else: raise ValueError('未知模組')
    if result is None or result.empty or not result[EM].map(lambda x: math.isfinite(x) and x>=0).all():
        raise ValueError(f'{LABELS[key]}：資料驗證失敗')
    result = result[COLUMNS].copy()
    origin = '公開用電資料（專案所附CSV）' if key=='electricity' else '模擬活動數據（非企業實際資料）'
    result['係數來源'] = TAG+origin+'｜'+result['係數來源'].astype(str)
    return result,detail


def load_case(keys):
    if current_year()!=YEAR: raise ValueError('請先切換左側盤查年度至 2025 年。')
    keys = tuple(keys)
    # 全部試算與衝突檢查完成後才寫入，避免半套資料。
    power,_ = calculate_case('electricity')
    existing = {k:records(k).copy() for k in KEYS}
    updates = {}; detail_update = None; added=0; reused=0
    for k,old in existing.items():
        manual = old.loc[~tagged(old) & pd.to_numeric(old['盤查年度'],errors='coerce').eq(YEAR)]
        if manual.empty: continue
        if k!='electricity':
            raise ValueError(f'2025 年已有自行匯入的{LABELS[k]}紀錄。為避免混入模擬資料，請使用新的瀏覽器工作階段。原資料未變更。')
        # 僅接受與案例相同的手動電力紀錄；完整案例會補足缺少的據點。
        for _,r in manual.iterrows():
            match=power[power['廠區名稱'].eq(r['廠區名稱'])]
            if len(match)!=1 or str(r['活動數據單位'])!='kWh' or any(not math.isclose(float(r[c]),float(match.iloc[0][c]),rel_tol=1e-9,abs_tol=1e-7) for c in ['活動數據','排放係數',EM]):
                raise ValueError('已有非本案例的 2025 年電力紀錄，請使用新的工作階段。原資料未變更。')
        if manual['廠區名稱'].duplicated().any(): raise ValueError('既有電力紀錄廠區重複，請先核對。')
    for k in keys:
        result,detail=calculate_case(k)
        old=existing[k]; base=old.loc[~tagged(old)].copy()
        if k=='electricity':
            same_year=base[pd.to_numeric(base['盤查年度'],errors='coerce').eq(YEAR)]
            mask=result['廠區名稱'].isin(same_year['廠區名稱']); reused+=int(mask.sum()); result=result.loc[~mask]
        updates[k+'_data']=(result.reset_index(drop=True) if base.empty else base.reset_index(drop=True) if result.empty else pd.concat([base,result],ignore_index=True))
        added+=len(result)
        if k=='refrigerant':
            old_detail=st.session_state.get(DETAIL,pd.DataFrame())
            detail_update=pd.concat([old_detail.loc[~tagged(old_detail,'體驗資料來源')],detail],ignore_index=True)
    if detail_update is not None: updates[DETAIL]=detail_update
    for k,v in updates.items(): st.session_state[k]=v
    return added,reused


def clear_case():
    removed=0
    for k in KEYS:
        key=k+'_data'; old=st.session_state.get(key)
        if old is not None:
            mask=tagged(old); removed+=int(mask.sum()); st.session_state[key]=old.loc[~mask].reset_index(drop=True)
    if DETAIL in st.session_state:
        old=st.session_state[DETAIL]; st.session_state[DETAIL]=old.loc[~tagged(old,'體驗資料來源')].reset_index(drop=True)
    return removed


def render_demo():
    with st.container(border=True,key='eco_demo_pack'):
        st.markdown('<div class="ec-demo-eyebrow">CARBON INVENTORY / SIMULATION</div><div class="ec-demo-title">企業碳盤查情境模擬</div>', unsafe_allow_html=True)
        st.write('以製造業公開用電數據結合模擬營運情境，展示從活動數據、排放計算到碳排分析的完整流程。')
        a,b,c=st.columns(3)
        a.metric('盤查年度','2025 年'); b.metric('營運據點','3 個'); c.metric('排放類別','6 種')
        st.caption('僅供教學試算，非企業正式盤查。沿用現有係數表及公式；冷媒逸散率、GWP、化糞池及滅火器適用條件仍須核對。')
        valid=current_year()==YEAR
        if not valid: st.info('請先在左側選擇 2025 年，再載入案例資料。')
        full=st.button('啟動完整案例模擬 →',type='primary',use_container_width=True,disabled=not valid,key='demo_full')
        a,b=st.columns(2)
        one=a.button('載入 Scope 1｜直接排放',use_container_width=True,disabled=not valid,key='demo_scope1')
        two=b.button('載入 Scope 2｜外購電力',use_container_width=True,disabled=not valid,key='demo_scope2')
        if full or one or two:
            try:
                n,reused=load_case(KEYS if full else SCOPE1 if one else ('electricity',))
                st.session_state['demo_notice']=f'案例資料載入完成：本次建立或更新 {n} 筆案例紀錄；保留既有相同電力紀錄 {reused} 筆。'
                if full: st.switch_page('page/dashboard.py')
            except (ValueError,TypeError,KeyError,OSError,OverflowError) as e: st.error(str(e))
        if st.button('重置案例紀錄（保留自行匯入紀錄）',key='demo_clear'):
            n=clear_case(); st.session_state['demo_notice']=f'已清除 {n} 筆案例紀錄；自行匯入的紀錄不受影響。'
        if st.session_state.get('demo_notice'): st.success(st.session_state.pop('demo_notice'))
        count=sum(int(tagged(records(k)).sum()) for k in KEYS)
        st.caption(f'已載入 {count} 筆案例紀錄。')
        st.page_link('page/dashboard.py',label='查看碳排放分析 →',icon=':material/dashboard:')
        with st.expander('案例數據與資料來源（CSV 下載）'):
            st.caption('外購電力來自專案提供的智通科創 CSV；其他五類由測試範本改編，全部為模擬活動數據。')
            cols=st.columns(3)
            for i,k in enumerate(KEYS):
                cols[i%3].download_button(LABELS[k],(DATA/f'{k}.csv').read_bytes(),f'demo_2025_{k}.csv','text/csv',key=f'demo_csv_{k}',use_container_width=True)
