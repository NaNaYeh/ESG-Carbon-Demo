"""共用批次驗證與計算：由原計算頁移出，供原頁與體驗包共同使用。"""
from pathlib import Path
import calendar
import math
import pandas as pd
import streamlit as st
from calculators.septic import calculate_building_emissions
from utils.data_schema import COLUMNS
ROOT = Path(__file__).resolve().parents[1]
PARAMS = ['每人面積(m2)','單位污水量(L/人日)','BOD濃度(mg/L)']


def load_parameters():
    f = pd.read_csv(ROOT / 'data' / 'septic_factors.csv', encoding='utf-8-sig')
    f.columns = f.columns.str.strip()
    required = ['建築用途', *PARAMS, '計算方式','T最小值','T最大值','來源']
    if f.empty or not set(required).issubset(f.columns):
        raise ValueError('建築用途參數表缺少必要欄位')
    f['建築用途'] = f['建築用途'].astype('string').str.strip()
    if f['建築用途'].isna().any() or f['建築用途'].eq('').any() or f['建築用途'].duplicated().any():
        raise ValueError('建築用途不得空白或重複')
    for _, r in f.iterrows():
        if not all(math.isfinite(float(r[c])) and float(r[c]) > 0 for c in PARAMS):
            raise ValueError('參數須為正數')
        if r['計算方式'] not in ('area','area_time','seat_area_time') or pd.isna(r['來源']):
            raise ValueError('參數表計算方式或來源不正確')
        if r['計算方式'] != 'area' and not 0 <= float(r['T最小值']) <= float(r['T最大值']) <= 1:
            raise ValueError('T 範圍不正確')
    return f


def clean_septic(activity, year, factors):
    activity = activity.dropna(how='all').copy()
    activity.columns = activity.columns.str.strip()
    if '面積(m2)' not in activity and '營業面積(m2)' in activity:
        activity = activity.rename(columns={'營業面積(m2)':'面積(m2)'})
    required = ['廠區名稱','建築用途','面積(m2)','年度使用日數']
    if activity.empty or not set(required).issubset(activity.columns):
        raise ValueError('資料為空或缺少欄位：' + '、'.join(required))
    lookup = factors.set_index('建築用途')
    rows, details, errors = [], [], []
    for i, (_, r) in enumerate(activity.iterrows(), 2):
        try:
            def text_value(c):
                v = r.get(c)
                return '' if pd.isna(v) else str(v).strip()
            def num(c, default=None):
                v = text_value(c)
                if not v:
                    if default is None: raise ValueError(f'{c} 不得空白')
                    return float(default)
                return float(v.replace(',', ''))
            if any(not text_value(c) for c in required):
                raise ValueError('必要欄位不得空白')
            if text_value('盤查年度') and num('盤查年度') != year:
                raise ValueError('CSV 年度與選定年度不符')
            kind = text_value('建築用途')
            if kind not in lookup.index: raise ValueError(f'未知建築用途：{kind}')
            spec = lookup.loc[kind]
            method = spec['計算方式']
            area = num('面積(m2)'); days = num('年度使用日數')
            if days > (366 if calendar.isleap(year) else 365):
                raise ValueError('使用日數超過盤查年度天數')
            hours = 24.0 if method == 'area' else num('每日使用時數')
            seats = num('固定席位數') if method == 'seat_area_time' else 0
            staff = num('工作人員數') if method == 'seat_area_time' else 0
            space, water, bod = [num(c, spec[c]) for c in PARAMS]
            bo, mcf = num('Bo', .6), num('MCF', .5)
            custom = any(text_value(c) for c in [*PARAMS,'Bo','MCF'])
            reason = text_value('自訂參數原因')
            if custom and not reason: raise ValueError('使用自訂參數時請填寫原因及來源')
            result = calculate_building_emissions(area,space,hours,days,water,bod,bo,mcf,method,seats,staff)
            warning = ''
            if method != 'area' and not float(spec['T最小值']) <= result['time_factor'] <= float(spec['T最大值']):
                warning = 'T 超出表列範圍，請核對'
            site, equip = text_value('廠區名稱'), text_value('設備名稱') or '化糞池'
            note = f"{spec['來源']}｜建築用途={kind}｜面積={area}｜每人面積={space}｜每日時數={hours}｜日數={days}｜席位={seats}｜人員={staff}｜污水量={water}｜BOD={bod}｜Bo={bo}｜MCF={mcf}｜Bo/MCF沿用原案例或自訂｜AR5=28｜適用性待核對"
            if reason: note += '｜自訂原因及來源：'+reason
            if warning: note += '｜'+warning
            rows.append(dict(zip(COLUMNS,[int(year),site,equip,1,'化糞池逸散','化糞池（CH4）',result['annual_bod'],'t BOD',result['composite_factor'],result['total_co2e_kg'],note])))
            details.append({'盤查年度':year,'廠區名稱':site,'設備名稱':equip,'建築用途':kind,'面積(m2)':area,'每人面積(m2)':space,'每日使用時數':hours,'年度使用日數':days,'固定席位數':seats,'工作人員數':staff,'單位污水量(L/人日)':water,'BOD濃度(mg/L)':bod,'Bo':bo,'MCF':mcf,'自訂參數原因':reason,'使用時間係數T':result['time_factor'],'估算使用人數':result['people'],'每日每人BOD(t)':result['daily_bod'],'年度BOD(t)':result['annual_bod'],'CH4係數(t CH4/t BOD)':result['methane_factor'],'CH4排放量(t)':result['methane_t'],'排放量(tCO2e)':result['total_co2e_tonnes'],'提醒':warning})
        except (ValueError, TypeError, OverflowError, KeyError) as e:
            errors.append({'資料列':i,'問題':str(e)})
    if errors:
        st.error('資料檢查失敗，本批不計算。')
        st.dataframe(pd.DataFrame(errors),hide_index=True,width='stretch')
        return None,None
    return pd.DataFrame(rows,columns=COLUMNS),pd.DataFrame(details)
