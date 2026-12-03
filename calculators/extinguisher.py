from pathlib import Path
import math
import pandas as pd

ROOT_DIR = Path(__file__).resolve().parent.parent
FACTOR_CSV_PATH = ROOT_DIR / 'data' / 'extinguisher_factors.csv'
SAMPLE_CSV_PATH = ROOT_DIR / 'data' / 'extinguisher_sample.csv'
DEFAULT_SITES = ['台北總部','新北廠','桃園廠','新竹廠','台中廠','彰化廠','嘉義廠','台南廠','高雄廠','花蓮廠']
FIELDS = ['廠區','滅火器種類','數量','單支重量_kg','備註說明']
EF = '排放係數_kgCO2e_per_kg'
EM = '排放量_kgCO2e'

def load_factors(csv_path=FACTOR_CSV_PATH):
    f = pd.read_csv(csv_path, encoding='utf-8-sig').dropna(how='all')
    f.columns = f.columns.str.strip()
    required = ['滅火器種類','主要成分','計算邏輯','GWP',EF]
    if f.empty or not set(required).issubset(f.columns):
        raise ValueError('滅火器係數表缺少必要欄位或資料')
    for c in required[:3]:
        f[c] = f[c].astype('string').str.strip()
        if f[c].isna().any() or f[c].eq('').any():
            raise ValueError(f'{c} 不可空白')
    if f['滅火器種類'].duplicated().any():
        raise ValueError('係數表有重複滅火器種類')
    for c in ['GWP', EF]:
        f[c] = pd.to_numeric(f[c], errors='raise')
        if not f[c].map(lambda v: math.isfinite(v) and v >= 0).all():
            raise ValueError(f'{c} 必須為非負有限數值')
    return f

def load_sample_data(csv_path=SAMPLE_CSV_PATH):
    return pd.read_csv(csv_path, encoding='utf-8-sig') if Path(csv_path).exists() else pd.DataFrame(columns=FIELDS)

def clean_activity(input_df, factor_df):
    d = input_df.copy().dropna(how='all')
    d.columns = d.columns.str.strip()
    if '廠區' not in d and '廠區名稱' in d:
        d = d.rename(columns={'廠區名稱':'廠區'})
    if d.empty or not set(FIELDS[:4]).issubset(d.columns):
        raise ValueError('活動數據為空或缺少欄位：'+'、'.join(FIELDS[:4]))
    if '備註說明' not in d: d['備註說明'] = ''
    d = d[FIELDS].copy()
    for c in FIELDS[:2]: d[c] = d[c].astype('string').str.strip()
    d['備註說明'] = d['備註說明'].fillna('').astype(str).str.strip()
    for c in FIELDS[2:4]:
        d[c] = pd.to_numeric(d[c].astype(str).str.replace(',','',regex=False), errors='coerce')
    bad = d['廠區'].isna() | d['廠區'].eq('').fillna(True) | ~d['滅火器種類'].isin(factor_df['滅火器種類'])
    bad |= ~d['數量'].map(lambda x: math.isfinite(x) and x > 0 and x == int(x))
    bad |= ~d['單支重量_kg'].map(lambda x: math.isfinite(x) and x > 0)
    if bad.any(): raise ValueError('以下資料列有空白、未知種類或不合法數量／重量：'+', '.join(str(i+2) for i in d.index[bad]))
    return d.merge(factor_df, on='滅火器種類', how='left', validate='many_to_one')

def run_ghg_calculation(input_df, factor_df=None):
    if factor_df is None: factor_df = load_factors()
    d = clean_activity(input_df, factor_df)
    d['總藥劑重_kg'] = d['數量'] * d['單支重量_kg']
    d[EM] = d['總藥劑重_kg'] * d[EF]
    d['排放量_tCO2e'] = d[EM] / 1000
    if not all(d[c].map(math.isfinite).all() and math.isfinite(d[c].sum()) for c in ['數量','總藥劑重_kg', EM]):
        raise ValueError('計算結果超出數值範圍')
    s = d.groupby('廠區',as_index=False)[['數量','總藥劑重_kg',EM,'排放量_tCO2e']].sum()
    s = s.sort_values('廠區').reset_index(drop=True)
    k = {'總支數':int(d['數量'].sum()),'總藥劑重_kg':float(d['總藥劑重_kg'].sum()),'總排放量_kgCO2e':float(d[EM].sum()),'總排放量_tCO2e':float(d[EM].sum()/1000)}
    return d,s,k

def to_shared_rows(detail, year):
    rows=[]
    for _,r in detail.iterrows():
        rows.append({'盤查年度':int(year),'廠區名稱':r['廠區'],'設備名稱':r['備註說明'] or '滅火器','排放範疇':1,'排放類別':'滅火器逸散','排放來源':r['滅火器種類'],'活動數據':float(r['總藥劑重_kg']),'活動數據單位':'kg','排放係數':float(r[EF]),EM:float(r[EM]),'係數來源':f"extinguisher_factors.csv｜{r['計算邏輯']}｜GWP={r['GWP']}（版本待核對）｜支數={r['數量']}｜單支藥劑重={r['單支重量_kg']} kg｜全量排放估算"})
    return pd.DataFrame(rows)
