
import math
import streamlit as st
import pandas as pd

from utils.data_schema import factors, records, append_record, MODULES
from utils.components import header, section, download, bar


# 【修改】新增兩個選擇性參數
def render_calculation(
    key,
    scope,
    description,
    equipment,
    calculate,
    custom_factors=None,
    factor_locked=False
):

    # 先顯示網頁標題
    header(
        MODULES[key] + '排放',
        f'Scope {scope} ｜ {description}'
    )

    # 固定使用 AR5 版本
    gwp_version = "AR5"

    if custom_factors is not None:
        f = custom_factors

    elif key in ["stationary", "mobile"]:
        f = factors(key, gwp_version)

    else:
        f = factors(key)

    # 顯示目前使用的 GWP 版本
    if key in ["stationary", "mobile"]:
        st.caption(f"GWP 版本：{gwp_version}")

    # 【新增】檢查係數資料
    required_columns = ['名稱', '單位', '係數', '來源']

    if f.empty or not all(
        col in f.columns for col in required_columns
    ):
        st.error('排放係數資料不存在或欄位不完整')
        return

    # 非 widget 狀態可跨頁保留
    state = st.session_state.setdefault(
        key + '_input',
        {
            'year': 2026,
            'factory': '桃園廠',
            'equipment': equipment,
            'source': f.iloc[0]['名稱'],
            'quantity': 0.0,
            'factor': float(f.iloc[0]['係數'])
        }
    )

    draft_key = key + '_draft'

    # ==================================
    # 1. 資料讀取
    # ==================================

    section(1, '資料讀取')

    a, b = st.columns(2)

    year = a.number_input(
        '盤查年度',
        2000,
        2100,
        int(state['year']),
        key=key + '_year'
    )

    factory = b.text_input(
        '廠區名稱',
        state['factory'],
        key=key + '_factory'
    )

    equip = a.text_input(
        '設備／排放源名稱',
        state['equipment'],
        key=key + '_equipment'
    )

    choices = f['名稱'].tolist()

    source = b.selectbox(
        '冷媒種類'
        if key == 'refrigerant'
        else '能源／燃料種類',
        choices,
        index=(
            choices.index(state['source'])
            if state['source'] in choices
            else 0
        ),
        key=key + '_source'
    )

    row = f.loc[f['名稱'] == source].iloc[0]

    unit = row['單位']

    quantity = a.number_input(
        f"{'實際逸散冷媒量' if key == 'refrigerant' else '使用量'}（{unit}）",
        min_value=0.0,
        value=(
            float(state['quantity'])
            if source == state['source']
            else 0.0
        ),
        key=key + '_quantity_' + source
    )

    # 【修改】支援自動帶入或手動輸入係數
    if factor_locked:

        factor = float(row['係數'])

        b.metric(
            f'排放係數（kgCO₂e/{unit}）',
            f'{factor:.6f}'
        )

        b.caption('系統自動帶入係數')

    else:

        factor = b.number_input(
            'GWP 示範值'
            if key == 'refrigerant'
            else f'排放係數（kgCO₂e/{unit}）',
            min_value=0.0,
            value=(
                float(state['factor'])
                if source == state['source']
                else float(row['係數'])
            ),
            key=key + '_factor_' + source,
            format='%.6f'
        )

    # 【新增】統一取得係數來源
    factor_source = (
        str(row['來源'])
        if factor == float(row['係數'])
        else '手動輸入（未驗證）'
    )

    st.caption(f'係數來源：{factor_source}')

    st.warning(
        '排放係數尚未核對正式來源及適用年度。'
        + (
            ' 請輸入實際逸散量，而非總填充量。'
            if key == 'refrigerant'
            else ''
        )
    )

    # 【修改】增加單位及係數來源
    current = dict(
        year=year,
        factory=factory,
        equipment=equip,
        source=source,
        quantity=quantity,
        factor=factor,
        unit=unit,
        factor_source=factor_source
    )

    if current != state:
        st.session_state.pop(draft_key, None)

    st.session_state[key + '_input'] = current

    # ==================================
    # 2. 資料清理（輸入驗證）
    # ==================================

    section(2, '資料清理')

    valid = bool(
        factory.strip()
        and equip.strip()
        and quantity > 0
        and factor > 0
        and math.isfinite(quantity * factor)
    )

    if valid:
        st.success('資料格式與數值檢查通過')
    else:
        st.info('請填寫完整資料，使用量及係數須大於零。')

    # ==================================
    # 3. 碳排放計算
    # ==================================

    section(3, '碳排放計算')

    st.latex(
        r'\mathrm{CO_2e}=\mathrm{Activity}\times\mathrm{Factor}'
    )

    if st.button(
        '開始計算',
        type='primary',
        disabled=not valid,
        key=key + '_calc'
    ):

        emission = calculate(quantity, factor)

        st.session_state[draft_key] = {
            '盤查年度': year,
            '廠區名稱': factory.strip(),
            '設備名稱': equip.strip(),
            '排放範疇': scope,
            '排放類別': MODULES[key],
            '排放來源': source,
            '活動數據': quantity,
            '活動數據單位': unit,
            '排放係數': factor,
            '排放量_kgCO2e': emission,
            '係數來源': factor_source
        }

    # ==================================
    # 4. 計算結果
    # ==================================

    section(4, '計算結果')

    draft = st.session_state.get(draft_key)

    if draft is None:

        st.info('尚無待確認的計算結果')

    else:

        a, b = st.columns(2)

        a.metric(
            '待確認排放量',
            f"{draft['排放量_kgCO2e']:,.4f} kgCO₂e"
        )

        b.metric(
            '換算公噸',
            f"{draft['排放量_kgCO2e'] / 1000:,.6f} tCO₂e"
        )

        st.dataframe(
            pd.DataFrame([draft]),
            hide_index=True,
            use_container_width=True
        )

        a, b = st.columns(2)

        if a.button(
            '確認結果並新增紀錄',
            type='primary',
            key=key + '_confirm'
        ):

            append_record(key, draft)

            st.session_state.pop(draft_key, None)

            st.rerun()

        if b.button(
            '取消',
            key=key + '_cancel'
        ):

            st.session_state.pop(draft_key, None)

            st.rerun()

    # ==================================
    # 5. 碳排放紀錄表
    # ==================================

    df = records(key)

    section(5, '碳排放紀錄表')

    if df.empty:

        st.info('尚未新增任何紀錄')

        return

    st.dataframe(
        df,
        hide_index=True,
        use_container_width=True
    )

    st.success(
        f"已確認 {len(df)} 筆，"
        f"合計 {df['排放量_kgCO2e'].sum():,.4f} kgCO₂e，"
        "已同步至 Dashboard。"
    )

    selected = st.selectbox(
        '選擇要刪除的紀錄',
        list(range(len(df))),
        format_func=lambda i:
            f"第 {i + 1} 筆｜{df.iloc[i]['排放來源']}",
        key=key + '_delete_select'
    )

    if st.button(
        '刪除選定紀錄',
        key=key + '_delete'
    ):

        st.session_state[key + '_data'] = (
            df.drop(df.index[selected])
            .reset_index(drop=True)
        )

        st.rerun()

    # ==================================
    # 6. 資料匯出
    # ==================================

    section(6, '資料匯出')

    download(df, key + '.csv')

    # ==================================
    # 7. 圖表分析
    # ==================================

    section(7, '圖表分析')

    bar(df, '排放來源')
