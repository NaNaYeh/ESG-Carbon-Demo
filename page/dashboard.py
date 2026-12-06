from html import escape
import math
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
import plotly.io as pio
from utils.components import header, download
from utils.data_schema import all_records
from utils.inventory_year import show_year
from utils.demo_data import tagged

VALUE = '排放量_kgCO2e'
from utils.theme import (CATEGORY_COLORS, SITE_COLORS, SOURCE_COLORS, SCOPE_COLORS,
                         dashboard_colors, dashboard_text_color)



# True: Plotly.js events inside an isolated Streamlit HTML component.
# False: original native Streamlit chart (no custom hover motion).
INTERACTIVE_HOVER = True
ENTRANCE_ANIMATION = True
ANIMATION_DURATION = 1000

HOVER_STYLE = """
<style>
html, body { margin:0; padding:0; overflow:hidden; font-family:system-ui,sans-serif; }
.barlayer .point, .pielayer .slice, .scatterlayer .points .point {
    transition: opacity .20s ease, filter .20s ease;
}
.barlayer .point path { transition: filter .20s ease; }
.pielayer .slice { transition: opacity .20s ease, transform .20s ease, filter .20s ease; }
.scatterlayer .points .point { transform-box: fill-box; transform-origin: center; }
.ec-dim { opacity:.32 !important; }
.ec-highlight { filter:brightness(1.12); }
.scatterlayer .points .point.ec-highlight { filter:drop-shadow(0 0 3px rgba(22,78,67,.8)) brightness(1.15); stroke:#164E43 !important; stroke-width:3px !important; }
.barlayer .point.ec-highlight path { filter:drop-shadow(0 1px 3px rgba(22,78,67,.32)); }
@media(prefers-reduced-motion:reduce) {
    .barlayer .point, .barlayer .point path, .pielayer .slice,
    .scatterlayer .points .point { transition:none !important; }
}
</style>
"""

HOVER_JS = r"""
(function () {
    const gd = document.getElementById('{plot_id}');
    if (!gd || !gd.data.length) return;
    const trace = gd.data[0];
    const type = trace.type;
    const selector = type === 'pie' ? '.pielayer .slice' :
        type === 'bar' ? '.barlayer .point' : '.scatterlayer .points .point';
    const reduced = window.matchMedia('(prefers-reduced-motion: reduce)');
    let active = -1;
    let pending = 0;
    function reset() {
        active = -1;
        gd.querySelectorAll(selector).forEach(el => {
            el.classList.remove('ec-dim', 'ec-highlight');
            if (type === 'pie') el.style.transform = '';
        });
    }
    function hover(ev) {
        if (!ev.points || !ev.points.length) return;
        const point = ev.points[0];
        const idx = Number.isInteger(point.pointNumber) ? point.pointNumber : point.pointIndex;
        if (!Number.isInteger(idx)) return;
        window.clearTimeout(pending);
        if (active === idx) return;
        reset();
        const nodes = Array.from(gd.querySelectorAll(selector));
        // For the existing single-trace charts, DOM order is data order.
        // Plotly binds an original point index to bar/scatter data when available.
        const node = nodes.find(el => el.__data__ && el.__data__.i === idx) || nodes[idx];
        if (!node) return;
        active = idx;
        if (type !== 'scatter') nodes.forEach(el => {
            if (el !== node) el.classList.add('ec-dim');
        });
        node.classList.add('ec-highlight');
        if (type === 'pie' && nodes.length > 1 && !reduced.matches) {
            const values = Array.from(trace.values, Number);
            const total = values.reduce((a,b) => a+b, 0);
            if (total > 0) {
                const mid = values.slice(0,idx).reduce((a,b)=>a+b,0) + values[idx]/2;
                const angle = mid / total * 2*Math.PI;
                node.style.transform = `translate(${(Math.sin(angle)*5).toFixed(2)}px,${(-Math.cos(angle)*5).toFixed(2)}px)`;
            }
        }

    }
    gd.on('plotly_hover', hover);
    gd.on('plotly_unhover', () => { pending = window.setTimeout(reset, 45); });
    gd.addEventListener('mouseleave', () => { window.clearTimeout(pending); reset(); });
    gd.on('plotly_afterplot', reset);
})();
"""



ENTRANCE_JS = r"""
(function () {
    const gd = document.getElementById('{plot_id}');
    if (!gd || !gd.data.length || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    const duration = __DURATION__;
    const ease = 'cubic-bezier(.16,1,.3,1)';
    const type = gd.data[0].type;
    function play() {
        if (type === 'bar') {
            gd.querySelectorAll('.barlayer .point path').forEach((el,i) => {
                el.style.transformBox = 'fill-box';
                el.style.transformOrigin = 'left center';
                el.animate([{transform:'scaleX(0)',opacity:0.3},{transform:'scaleX(1)',opacity:1}],
                    {duration:duration,delay:Math.min(i*65,350),easing:ease,fill:'backwards'});
            });
            gd.querySelectorAll('.barlayer .bartext').forEach((el,i) => el.animate(
                [{opacity:0},{opacity:1}],{duration:300,delay:duration*.65+Math.min(i*65,350),fill:'backwards'}));
        } else if (type === 'pie') {
            // Reveal the existing slices without changing their values or angles.
            gd.querySelectorAll('.pielayer .slice').forEach((el,i) => {
                el.animate([{opacity:0},{opacity:1}],{duration:Math.max(250,duration*.55),
                    delay:Math.min(i*110,650),easing:ease,fill:'backwards'});
            });
        } else if (type === 'scatter') {
            gd.querySelectorAll('.scatterlayer .js-line').forEach(el => {
                const len=el.getTotalLength();
                if (len>0) el.animate([{strokeDasharray:`${len} ${len}`,strokeDashoffset:len},
                    {strokeDasharray:`${len} ${len}`,strokeDashoffset:0}],{duration:duration,easing:ease});
            });
            gd.querySelectorAll('.scatterlayer .points .point, .scatterlayer .textpoint').forEach((el,i) =>
                el.animate([{opacity:0},{opacity:1}],{duration:350,delay:Math.min(i*90,650),fill:'backwards'}));
        }
    }
    // Wait until the chart is visible, including charts in an initially hidden tab.
    if ('IntersectionObserver' in window) {
        const observer = new IntersectionObserver(entries => {
            if (entries.some(e => e.isIntersecting)) { observer.disconnect(); play(); }
        },{threshold:0.08});
        observer.observe(gd);
    } else { play(); }
})();
"""

def dashboard_animation():
    # KPI hover only. No change to the shared site theme or sidebar.
    st.markdown("""
    <style>
    .carbon-kpi { transition: transform .22s ease, box-shadow .22s ease; }
    .carbon-kpi:hover { transform:translateY(-3px); box-shadow:0 8px 20px rgba(22,78,67,.13); }
    @media(prefers-reduced-motion:reduce) {
        .carbon-kpi { transition:none !important; }
        .carbon-kpi:hover { transform:none; }
    }
    </style>
    """, unsafe_allow_html=True)


def interactive_chart(fig, key, unit=None):
    config = {'displayModeBar':False, 'responsive':True, 'displaylogo':False}
    if not (INTERACTIVE_HOVER or ENTRANCE_ANIMATION):
        st.plotly_chart(fig, use_container_width=True, key=key, config=config)
        return
    # Inline Plotly.js from the installed Plotly package; no external CDN.
    # The isolated iframe avoids unsupported JavaScript injection into Streamlit.
    height = int(fig.layout.height or 300)
    scripts = []
    if INTERACTIVE_HOVER:
        scripts.append(HOVER_JS)
    if ENTRANCE_ANIMATION:
        scripts.append(ENTRANCE_JS.replace('__DURATION__', str(ANIMATION_DURATION)))
    html = pio.to_html(fig, full_html=False, include_plotlyjs=True,
                       config=config, default_width='100%',
                       default_height=f'{height}px', post_script=scripts)
    components.html(HOVER_STYLE + html, height=height+8, scrolling=False)


COLOR_MAPS = {}
PREFERRED_COLORS = {'排放類別': CATEGORY_COLORS, '廠區名稱': SITE_COLORS,
                    '排放來源': SOURCE_COLORS, '範疇': SCOPE_COLORS}

def prepare_colors(data):
    # Use all confirmed records (not the filtered view) to keep colors consistent
    # between overview, detail, site selection and year selection.
    COLOR_MAPS.clear()
    base = data.copy()
    for col in ['廠區名稱', '排放類別', '排放來源', '設備名稱']:
        base[col] = base[col].fillna('未分類').astype(str)
    base['設備（廠區）'] = base['設備名稱'] + '（' + base['廠區名稱'] + '）'
    base[VALUE] = pd.to_numeric(base[VALUE], errors='coerce')
    base[VALUE] = base[VALUE].where(base[VALUE].map(
        lambda v: pd.notna(v) and math.isfinite(v) and v >= 0), 0)
    for group in ['廠區名稱', '排放類別', '排放來源', '設備（廠區）']:
        # Largest total gets the first available color; ties are alphabetical.
        names = (base.groupby(group, sort=True)[VALUE].sum()
                 .sort_values(ascending=False, kind='stable').index.tolist())
        COLOR_MAPS[group] = dashboard_colors(names, PREFERRED_COLORS.get(group))

def color_for(name, group):
    name = str(name)
    mapping = COLOR_MAPS.setdefault(group, {})
    if name not in mapping:
        preferred = dict(PREFERRED_COLORS.get(group, {}))
        preferred.update(mapping)
        mapping.update(dashboard_colors([*mapping, name], preferred))
    return mapping[name]


def summary(data, group):
    return (data.groupby(group, dropna=False)[VALUE].sum().reset_index()
            .sort_values(VALUE, ascending=False, kind='stable'))


def fmt(value, divisor):
    v = value / divisor
    if 0 < abs(v) < .01:
        return f'{v:.3g}'
    return f'{v:,.2f}'


def chart_layout(fig, height):
    fig.update_layout(height=height, margin=dict(l=12,r=20,t=12,b=15),
                      font=dict(size=13,color='#263D38'), paper_bgcolor='rgba(0,0,0,0)',
                      plot_bgcolor='rgba(0,0,0,0)', showlegend=False,
                      hovermode='closest', hoverlabel=dict(bgcolor='#203C36', bordercolor='#203C36',
                      font=dict(color='#FFFFFF', size=13), align='left'))
    return fig


def ranking(data, group, divisor, unit, key, top=None, height=None):
    s = summary(data, group)
    if top is not None and len(s)>top:
        st.caption(f'顯示前 {top} 名，共 {len(s)} 項。')
        s=s.head(top)
    names=s[group].astype(str).tolist(); vals=(s[VALUE]/divisor).tolist()
    group_total = data[VALUE].sum()
    percentages = [v/group_total*100 if group_total>0 else 0 for v in s[VALUE]]
    fig=go.Figure(go.Bar(x=vals,y=names,orientation='h', marker_color=[color_for(n,group) for n in names],
        text=[fmt(v,1) for v in vals],textposition='outside',cliponaxis=False,
        textfont=dict(size=14,color='#263D38'), customdata=percentages,
        hovertemplate='<b>%{y}</b><br>排放量：%{x:,.6g} '+unit+'<br>占比：%{customdata:.1f}%<extra></extra>'))
    chart_layout(fig,height or max(190, min(650, 100+len(names)*39)))
    fig.update_layout(bargap=.48, margin=dict(l=12,r=36,t=12,b=65))
    fig.update_traces(width=.52)
    fig.update_yaxes(autorange='reversed',automargin=True)
    fig.update_xaxes(title=dict(text=unit,standoff=18),automargin=True,range=[0,max(vals+[0])*1.28 or 1],gridcolor='#E3EBE7',zeroline=False)
    interactive_chart(fig, key, unit)


def donut(data, group, divisor, unit, key, height=280):
    s=summary(data,group); s=s[s[VALUE]>0]
    total=s[VALUE].sum()
    if total<=0:
        st.info('已確認排放量為零，無法計算占比。'); return
    names=s[group].astype(str).tolist()
    if len(s)==1:
        st.metric(names[0],f'{fmt(total,divisor)} {unit}')
        st.caption('目前僅一項有正排放量，無需繪製占比圖。'); return
    colors = [color_for(n,group) for n in names]
    fig=go.Figure(go.Pie(labels=names,values=s[VALUE]/divisor,hole=.67,sort=False,
        marker=dict(colors=colors,line=dict(color='white',width=2)),
        textinfo='percent',textposition='inside',insidetextorientation='horizontal',
        insidetextfont=dict(color=[dashboard_text_color(c) for c in colors],size=13),
        hovertemplate='<b>%{label}</b><br>排放量：%{value:,.6g} '+unit+'<br>占比：%{percent}<extra></extra>'))
    chart_layout(fig,height)
    fig.update_layout(uniformtext=dict(minsize=11,mode='hide'))
    fig.add_annotation(x=.5,y=.5,text=f'<b>{fmt(total,divisor)}</b><br><span style="font-size:11px">{unit}</span>',showarrow=False,font=dict(size=22))
    interactive_chart(fig, key, unit)
    for n,v in zip(names,s[VALUE]):
        a,b,c=st.columns([3,2,1])
        # Escape uploaded labels before rendering HTML; colors are generated internally.
        color = escape(color_for(n, group), quote=True)
        label = escape(n, quote=True)
        a.markdown(f'<span style="display:inline-block;width:12px;height:12px;border-radius:3px;"'
                   f'><span style="display:block;width:12px;height:12px;border-radius:3px;background:{color}"></span></span> '
                   f'{label}', unsafe_allow_html=True)
        b.write(f'{fmt(v,divisor)} {unit}'); c.write(f'{v/total:.1%}')


def kpi(label, value, note, color):
    if not ENTRANCE_ANIMATION:
        _static_kpi(label, value, note, color)
        return
    # Use the existing exact display string for the final frame, including tiny values.
    label, value, note, color = map(lambda x: escape(str(x), quote=True), (label,value,note,color))
    card = f"""<style>
    * {{box-sizing:border-box}}
    body {{margin:0;padding:4px;font-family:system-ui,sans-serif}}
    .carbon-kpi {{border:1px solid #DCE7E1;border-top:4px solid {color};border-radius:10px;
        padding:16px;background:#fff;min-height:136px;transition:box-shadow .22s,transform .22s}}
    .carbon-kpi:hover {{transform:translateY(-2px);box-shadow:0 5px 12px rgba(22,78,67,.13)}}
    .number {{font-size:clamp(24px,7vw,36px);font-weight:750;color:{color};line-height:1.35;
        overflow-wrap:anywhere;font-variant-numeric:tabular-nums}}
    @media(prefers-reduced-motion:reduce) {{.carbon-kpi {{transition:none}} .carbon-kpi:hover {{transform:none}}}}
    </style><div class="carbon-kpi" id="card">
    <div style="font-size:14px;color:#526C63;font-weight:600">{label}</div>
    <div class="number" id="value">{value}</div>
    <div style="font-size:12px;color:#526C63;margin-top:5px">{note}</div></div>"""
    script = r"""<script>
    const card = document.getElementById('card'), el = document.getElementById('value');
    const finalText = el.textContent, target = Number(finalText.replace(/,/g,''));
    function play(){
        if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
        card.animate([{opacity:0,transform:'translateY(8px)'},{opacity:1,transform:'translateY(0)'}],
            {duration:400,easing:'ease-out'});
        if (!Number.isFinite(target) || target===0) return;
        const start=performance.now();
        function frame(now){
            const p=Math.min(1,(now-start)/__DURATION__);
            const v=target*(1-Math.pow(1-p,3));
            el.textContent=p===1?finalText:(Math.abs(target)<.01?v.toPrecision(3):
                v.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}));
            if(p<1) requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
    }
    if ('IntersectionObserver' in window){
        const obs=new IntersectionObserver(entries=>{if(entries.some(e=>e.isIntersecting)){obs.disconnect();play();}});
        obs.observe(card);
    }else play();
    </script>""".replace('__DURATION__',str(ANIMATION_DURATION))
    components.html(card+script,height=178,scrolling=False)

def _static_kpi(label, value, note, color):
    label, value, note, color = map(lambda x: escape(str(x), quote=True), (label,value,note,color))
    st.markdown(f'''<div class="carbon-kpi" style="border:1px solid #DCE7E1;border-top:4px solid {color};border-radius:10px;padding:16px;background:#fff;min-height:136px">
    <div style="font-size:14px;color:#526C63;font-weight:600">{label}</div>
    <div style="font-size:clamp(24px,2.5vw,36px);font-weight:750;color:{color};line-height:1.35;overflow-wrap:anywhere">{value}</div>
    <div style="font-size:12px;color:#526C63;margin-top:5px">{note}</div></div>''',unsafe_allow_html=True)


def main():
    dashboard_animation()
    header('碳排放總覽 Dashboard','自動彙整已確認紀錄｜排放排名、來源分析與管理摘要')
    year=show_year()
    all_df=all_records().copy()
    prepare_colors(all_df)
    all_df['盤查年度']=pd.to_numeric(all_df['盤查年度'],errors='coerce')
    df=all_df.loc[all_df['盤查年度'].eq(year)].copy()
    if df.empty:
        st.info(f'{year} 年尚未確認任何排放紀錄。請先至計算頁面新增紀錄。')
        st.page_link('page/electricity.py',label='前往外購電力計算')
        st.page_link('page/stationary.py',label='前往固定燃燒計算'); return
    a,b=st.columns([2,1])
    sites=sorted(df['廠區名稱'].dropna().astype(str).unique())
    factory=a.selectbox('廠區',['全部']+sites,key=f'dash_v2_factory_{year}')
    unit=b.radio('顯示單位',['tCO₂e','kgCO₂e'],horizontal=True,key='dash_v2_unit')
    divisor=1000 if unit=='tCO₂e' else 1
    if factory!='全部': df=df[df['廠區名稱'].astype(str).eq(factory)].copy()
    raw=df.copy()
    if tagged(df).any():
        st.warning('企業碳盤查情境模擬：本分析含案例紀錄。範疇一為模擬活動數據；範疇二參考專案所附公開用電 CSV。非企業正式盤查結果，請勿與正式資料混用。')
    df[VALUE]=pd.to_numeric(df[VALUE],errors='coerce')
    valid=df[VALUE].map(lambda x: pd.notna(x) and math.isfinite(x) and x>=0)
    if not valid.all(): st.warning(f'{int((~valid).sum())} 筆排放量無效，未納入統計；原始紀錄仍可於明細下載。')
    df=df.loc[valid].copy()
    if df.empty:
        st.info('目前沒有可供統計的有效紀錄。'); st.dataframe(raw,hide_index=True); download(raw,'carbon_summary.csv'); return
    for col in ['廠區名稱','排放類別','排放來源','設備名稱']:
        df[col]=df[col].fillna('未分類').astype(str)
    scope=pd.to_numeric(df['排放範疇'],errors='coerce')
    df['範疇']=scope.map({1:'範疇一',2:'範疇二'}).fillna('其他／未分類')
    total=df[VALUE].sum()
    a,b,c=st.columns(3)
    with a: kpi('已確認總排放量',fmt(total,divisor),f'{unit} ｜ {len(df)} 筆有效紀錄','#203C36')
    for col,name in [(b,'範疇一'),(c,'範疇二')]:
        subset=df[df['範疇'].eq(name)]; value=subset[VALUE].sum()
        with col: kpi(name,fmt(value,divisor) if not subset.empty else '—',f'{unit} ｜ 占比 {value/total:.1%}' if not subset.empty and total>0 else (f'{unit} ｜ 無法計算占比' if not subset.empty else '尚無紀錄，不代表零排放'),SCOPE_COLORS[name])
    if df['範疇'].eq('其他／未分類').any(): st.warning('有未分類範疇紀錄，已納入總量；請核對排放範疇欄位。')
    present=set(df['排放類別']); count=len(present & CATEGORY_COLORS.keys())
    with st.container(border=True):
        st.markdown(f'**已有紀錄的排放模組：{count} / 6**')
        st.progress(count/6)
        cols=st.columns(3)
        for i,n in enumerate(CATEGORY_COLORS): cols[i%3].caption(('✓ ' if n in present else '○ ')+n)
        st.caption('依目前年度及廠區篩選；不是正式盤查完成率。未匯入不代表零排放。')
    overview,detail_tab,records_tab=st.tabs(['整體總覽','詳細分析','紀錄明細'])
    with overview:
        if total>0:
            site_top=summary(df,'廠區名稱').iloc[0]; cat_top=summary(df,'排放類別').iloc[0]
            a,b=st.columns(2)
            with a.container(border=True):
                st.caption('最高排放廠區'); st.subheader(str(site_top['廠區名稱'])); st.metric('排放量',f'{fmt(site_top[VALUE],divisor)} {unit}'); st.caption(f'占目前總排放量 {site_top[VALUE]/total:.1%}')
            with b.container(border=True):
                st.caption('主要排放類別'); st.subheader(str(cat_top['排放類別'])); st.metric('排放量',f'{fmt(cat_top[VALUE],divisor)} {unit}'); st.caption(f'占目前總排放量 {cat_top[VALUE]/total:.1%}')
        # Choose the view from the current valid, filtered records.
        site_count=df['廠區名稱'].nunique()
        positive_categories=int((summary(df,'排放類別')[VALUE]>0).sum())
        if count < 6:
            st.caption('目前分析僅涵蓋已確認的排放紀錄，非完整企業盤查結果。')
        if total<=0:
            st.info('目前有效紀錄的排放量皆為零，無法計算占比。')
        elif positive_categories<=1:
            st.caption('單一有效排放來源分析｜依目前篩選條件自動切換')
            if site_count>1:
                with st.container(border=True):
                    a,b=st.columns(2)
                    h=max(280,min(650,100+min(site_count,12)*39))
                    with a:
                        st.subheader('各廠區排放排名')
                        ranking(df,'廠區名稱',divisor,unit,'dash_single_sites',top=12,height=h)
                    with b:
                        st.subheader('各廠區排放占比')
                        donut(df,'廠區名稱',divisor,unit,'dash_single_site_pie',height=h)
                st.info(f"目前排放量最高的廠區為 {site_top['廠區名稱']}，占已確認排放量 {site_top[VALUE]/total:.1%}。可優先檢視該據點的排放活動。")
            else:
                st.info('目前只有一個廠區及一種正排放類別，請參考上方數值；新增其他紀錄後將自動顯示比較圖表。')
        else:
            with st.container(border=True):
                a,b=st.columns(2)
                with a:
                    st.subheader('排放類別比較')
                    ranking(df,'排放類別',divisor,unit,'dash_cat',height=340)
                with b:
                    st.subheader('排放類別占比')
                    donut(df,'排放類別',divisor,unit,'dash_cat_pie',height=340)
            if site_count>1:
                with st.container(border=True):
                    st.subheader('各廠區排放排名')
                    ranking(df,'廠區名稱',divisor,unit,'dash_sites',top=12)
    with detail_tab:
        category=st.selectbox('排放類別',[n for n in CATEGORY_COLORS if n in present]+sorted(present-set(CATEGORY_COLORS))+[n for n in CATEGORY_COLORS if n not in present],key=f'dash_v2_cat_{year}')
        detail=df[df['排放類別'].eq(category)].copy()
        if detail.empty: st.info('目前篩選範圍尚無此類別紀錄。')
        else:
            subtotal=detail[VALUE].sum()
            kpi('所選類別排放量',fmt(subtotal,divisor),f'{unit} ｜ {len(detail)} 筆紀錄',color_for(category,'排放類別'))
            if subtotal>0:
                source=summary(detail,'排放來源').iloc[0]
                st.write(f"主要排放來源：{source['排放來源']}，占此類別 {source[VALUE]/subtotal:.1%}。")
            with st.container(border=True):
                a,b=st.columns(2)
                with a:
                    st.subheader('各廠區排放排名'); ranking(detail,'廠區名稱',divisor,unit,'dash_detail_sites',top=12,height=340)
                with b:
                    st.subheader('排放來源占比'); donut(detail,'排放來源',divisor,unit,'dash_source_pie',height=340)
            with st.container(border=True):
                st.subheader('排放來源比較'); ranking(detail,'排放來源',divisor,unit,'dash_sources',top=12)
            with st.container(border=True):
                st.subheader('設備／排放源排名'); detail['設備（廠區）']=detail['設備名稱']+'（'+detail['廠區名稱']+'）'; ranking(detail,'設備（廠區）',divisor,unit,'dash_devices',top=12)
        if category=='外購電力':
            history=all_df[all_df['排放類別'].eq(category)].copy()
            if factory!='全部': history=history[history['廠區名稱'].astype(str).eq(factory)]
            history[VALUE]=pd.to_numeric(history[VALUE],errors='coerce')
            history=history[history[VALUE].map(lambda x: pd.notna(x) and math.isfinite(x) and x>=0)]
            trend=history.groupby('盤查年度')[VALUE].sum().sort_index()
            st.subheader('歷年電力排放趨勢')
            st.caption('全部已確認年度，依廠區篩選；各年度盤查範圍可能不同。')
            if trend.empty: st.info('尚無歷年電力紀錄。')
            elif len(trend)==1:
                st.metric(f'{int(trend.index[0])} 年電力排放量',f'{fmt(trend.iloc[0],divisor)} {unit}')
                st.caption('至少需要兩個年度的紀錄才能比較趨勢。')
            else:
                vals=trend.tolist(); fig=go.Figure(go.Scatter(x=[str(int(y)) for y in trend.index],y=[v/divisor for v in vals],mode='lines+markers+text',text=[fmt(v,divisor) for v in vals],textposition='top center',line=dict(color=CATEGORY_COLORS[category],width=3), marker=dict(size=9), hovertemplate='<b>%{x} 年</b><br>排放量：%{y:,.6g} '+unit+'<extra></extra>'))
                chart_layout(fig,300); fig.update_yaxes(title=unit,rangemode='tozero'); fig.update_xaxes(type='category',showspikes=True,spikemode='across',spikesnap='cursor',spikecolor='#829D92',spikethickness=1); interactive_chart(fig, 'dash_history', unit)
    with records_tab:
        st.subheader('碳排放紀錄明細')
        cat=st.selectbox('明細類別',['全部']+sorted(raw['排放類別'].dropna().astype(str).unique()),key=f'dash_v2_records_{year}')
        table=raw if cat=='全部' else raw[raw['排放類別'].astype(str).eq(cat)]
        st.caption(f'{len(table)} 筆原始紀錄｜下載保留原始 kgCO₂e 欄位及精度。')
        st.dataframe(table,hide_index=True,use_container_width=True)
        download(table,'carbon_summary.csv')

main()
