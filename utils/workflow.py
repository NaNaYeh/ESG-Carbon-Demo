"""共用三階段操作流程；不修改已確認的盤查紀錄。"""
from io import BytesIO
import streamlit as st
from html import escape
from utils.theme import ACTIVE, SUCCESS, RING, BORDER, MUTED, WARNING, WARNING_BG, CATEGORY_COLORS, MODULE_CATEGORY



class Workflow:
    def __init__(self, module, draft_key, prefix):
        self.module = module
        self.draft_key = draft_key
        self.prefix = prefix
        self.key = '_workflow_' + module
        epoch = st.session_state.get('inventory_epoch', 0)
        year = st.session_state['inventory_year']
        state = st.session_state.get(self.key)
        if state is None or state.get('epoch') != epoch or state.get('year') != year:
            state = {'step': 1, 'epoch': epoch, 'year': year, 'inputs': {}, 'upload': None, 'upload_seq': 0}
            st.session_state[self.key] = state
            st.session_state.pop(draft_key, None)
        self.state = state
        if self.step == 2 and st.session_state.get(draft_key) is None:
            self.state['step'] = 1

    @property
    def step(self):
        return self.state['step']

    def progress(self):
        category = MODULE_CATEGORY[self.module]
        color = CATEGORY_COLORS[category]
        st.markdown(f'<div style="border-left:4px solid {color};padding-left:10px;font-size:13px;font-weight:600">{category} ｜ {self.state["year"]} 年度盤查</div>', unsafe_allow_html=True)
        parts = ['<div role="list" class="ec-stepper">']
        # 紀錄瀏覽不等同完成一批計算。
        browse = self.step == 3 and self.state.get('browsing', False)
        for n, label in enumerate(['資料輸入', '計算與確認', '紀錄管理'], 1):
            active = self.step == n
            done = self.step > n and not browse
            bg = ACTIVE if active else SUCCESS if done else '#FFFFFF'
            fg = '#FFFFFF' if active or done else MUTED
            status = '目前步驟' if active else '已完成' if done else '尚未開始'
            ring = f'box-shadow:0 0 0 6px {RING};' if active else ''
            parts.append(f'<div role="listitem" style="flex:1;text-align:center;min-width:0"><div style="width:44px;height:44px;line-height:40px;box-sizing:border-box;border:2px solid {bg if active or done else BORDER};border-radius:50%;background:{bg};color:{fg};{ring}margin:8px auto 12px;font-size:20px;font-weight:700">{"✓" if done else n}</div><div style="font-weight:700;color:{ACTIVE if active else MUTED};font-size:15px">{label}</div><div style="font-size:12px;color:{MUTED}">{status}</div></div>')
            if n<3:
                parts.append(f'<div aria-hidden="true" style="flex:0.65;height:3px;background:{SUCCESS if done else BORDER};margin-top:29px"></div>')
        parts.append('</div>')
        st.markdown(''.join(parts), unsafe_allow_html=True)

    def mode(self, key):
        st.caption('選擇資料輸入方式（可切換）｜紅色 ＊ 為必填欄位')
        options = ['手動輸入', 'CSV 批次匯入']
        if hasattr(st, 'segmented_control'):
            # 保留原有 widget key 與返回修改時的選取值。
            kwargs = {} if key in st.session_state else {'default': options[0]}
            value = st.segmented_control('資料輸入方式', options, key=key, label_visibility='collapsed', **kwargs)
            if value is None:
                st.info('請選擇手動輸入或 CSV 批次匯入。')
                st.stop()
            return value
        return st.radio('資料輸入方式', options, horizontal=True, key=key)

    def summary(self, checks, ready, count=None):
        with st.container(border=True):
            st.markdown('<div class="ec-summary-title">本次操作摘要</div>',unsafe_allow_html=True)
            done = sum(bool(v) for _, v in checks)
            st.metric('必要資料完成度', f'{done} / {len(checks)}')
            st.progress(done / len(checks))
            for name, ok in checks:
                st.markdown(('✅ ' if ok else '○ ') + name)
            if ready:
                st.success(f'{count} 筆資料驗證通過，可以開始計算。' if count is not None else '資料驗證通過，可以開始計算。')
            else:
                st.caption('請完成未勾選項目，並修正左側資料檢查訊息。')

    def required_check(self, text, key):
        with st.container(border=True):
            st.markdown('<div class="ec-required-title">必要條件確認 ＊</div>',unsafe_allow_html=True)
            value = st.checkbox(text, key=key)
            if value:
                st.success('已完成確認')
            else:
                st.warning('必須勾選此項目才能繼續。')
        return value

    def review(self):
        return self.required_check('我已核對本批活動數據、盤查年度及計算結果。', self.key + '_review_' + str(self.state.get('upload_seq', 0)) + '_' + str(self.state.get('review_seq', 0)))

    def remember_inputs(self):
        # 僅保存普通輸入元件值；不嘗試寫入 file_uploader 或 button 的 widget state。
        keys = self.prefix
        self.state['inputs'] = {k: st.session_state[k] for k in list(st.session_state.keys())
                                if any(k == p or (p.endswith('*') and k.startswith(p[:-1])) for p in keys)
                                and isinstance(st.session_state[k], (str, int, float, bool))}

    def restore_inputs(self):
        if self.state.pop('restore', False):
            for k, v in self.state['inputs'].items():
                st.session_state[k] = v

    def upload(self, label, *, type, key):
        # 返回修改時可沿用原上傳內容；新的一批必須重新上傳。
        item = st.file_uploader(label, type=type, key=f"{key}_wf_{self.state['upload_seq']}")
        if item is not None:
            self.state['upload'] = (item.name, item.getvalue())
        cached = self.state.get('upload')
        if cached is None:
            return None
        st.caption(f'目前使用檔案：{cached[0]}')
        if st.button('移除目前 CSV', key=self.key+'_remove_upload', help='清除本次上傳的檔案'):
            self.state['upload'] = None
            self.state['upload_seq'] += 1
            st.rerun()
        return BytesIO(cached[1])

    def calculated(self, mode, fingerprint=None, details=None):
        self.remember_inputs()
        self.state.update(step=2, mode=mode, fingerprint=fingerprint, details=details, browsing=False, review_seq=self.state.get('review_seq', 0)+1)
        st.rerun()

    def back(self):
        st.session_state.pop(self.draft_key, None)
        self.state.update(step=1, restore=True, details=None, fingerprint=None)
        st.rerun()

    def saved(self):
        self.state.update(step=3, inputs={}, upload=None, details=None, fingerprint=None, browsing=False)
        self.state['upload_seq'] += 1
        st.rerun()

    def view_records(self):
        self.remember_inputs()
        self.state.update(step=3, browsing=True)
        st.rerun()

    def new_batch(self):
        st.session_state.pop(self.draft_key, None)
        self.state.update(step=1, inputs={}, upload=None, details=None, fingerprint=None, restore=False)
        self.state['upload_seq'] += 1
        st.rerun()

    def history(self, frame, emission_col, multiplier):
        if frame.empty:
            st.info('尚無歷年紀錄。')
            return
        result = frame.groupby('盤查年度')[emission_col].agg(['size','sum']).reset_index()
        result.columns = ['盤查年度','紀錄筆數','排放量_kgCO2e']
        result['排放量_kgCO2e'] *= multiplier
        result['排放量_tCO2e'] = result['排放量_kgCO2e'] / 1000
        st.dataframe(result.sort_values('盤查年度', ascending=False), hide_index=True, use_container_width=True)


def flow_checks(mode, fields, ready, module):
    import math
    state = st.session_state
    def number(value, positive=True):
        try:
            value = float(value)
            return math.isfinite(value) and (value > 0 if positive else value >= 0)
        except (ValueError, TypeError):
            return False
    if mode == '手動輸入':
        checks = []
        for name, key, rule in fields:
            val = state.get(key)
            if rule == 'prefix':
                fuel_key = 'sta_fuel_v2' if module == 'stationary' else 'mob_fuel_v2'
                ok = number(state.get(key + str(state.get(fuel_key, ''))))
            elif rule == 'text':
                ok = val is not None and bool(str(val).strip())
            else:
                ok = number(val, rule == 'positive')
            checks.append((name, ok))
        if module == 'septic' and 'sep_hours_v3' in state and state.get('sep_kind_v3') != '旅館客房':
            checks.append(('每日使用時數', number(state.get('sep_hours_v3'))))
        if module == 'septic' and state.get('sep_custom_v3'):
            checks.append(('自訂參數原因及來源', bool(str(state.get('sep_reason_v3','')).strip())))
    else:
        cached = state.get('_workflow_' + module, {}).get('upload')
        sample = module == 'refrigerant' and state.get('ref_sample', False)
        checks = [('CSV 檔案／示範資料', bool(cached or sample))]
    if module in ('septic', 'fire'):
        checks.append(('必要適用條件確認', bool(state.get('septic_septic_applicable' if module == 'septic' else 'fire_applicable'))))
    checks.append(('資料格式、數值與係數驗證', bool(ready)))
    return checks
