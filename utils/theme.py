"""方案 A：全站品牌、操作及排放分類色彩。"""
ACTIVE = '#164E43'
SUCCESS = '#287D68'
ACTION = '#B85C18'
ACTION_HOVER = '#96470F'
HEADING = '#203C36'
MUTED = '#52665D'
RING = '#DCECE5'
BACKGROUND = '#F5F8F6'
SECTION_BG = '#E5EFE9'
BORDER = '#CBD5D0'
DISABLED = '#DCE1DE'
ERROR = '#B94A48'
WARNING_BG = '#FFF8E5'
WARNING = '#795516'
INFO_BG = '#E8F0F9'
CATEGORY_COLORS = {'固定燃燒':'#287D68','移動燃燒':'#D49A46','冷媒逸散':'#48A9B5',
 '化糞池逸散':'#9B85B6','滅火器逸散':'#C46C61','外購電力':'#527FA8'}
MODULE_CATEGORY = {'stationary':'固定燃燒','mobile':'移動燃燒','refrigerant':'冷媒逸散','septic':'化糞池逸散','fire':'滅火器逸散','electricity':'外購電力'}
SITE_COLORS = {'桃園廠':'#287D68','新竹廠':'#527FA8','林口廠':'#D4A64F'}
SOURCE_COLORS = {'天然氣(NG1)':'#287D68','天然氣(NG2)':'#527FA8','柴油':'#D4A64F','液化石油氣':'#9B85B6'}
PALETTE = ['#287D68','#527FA8','#D49A46','#9B85B6','#48A9B5','#C46C61','#687B83','#A5A34B']
SCOPE_COLORS = {'範疇一':'#287D68','範疇二':'#527FA8','其他／未分類':'#687B83'}

# Eco Tech chart palette (also applied inside isolated Plotly iframes).
ECO_CHART_BG = '#172D26'
ECO_CHART_TEXT = '#E6F2E7'
ECO_CHART_GRID = '#355247'


# Dashboard categorical colors: distinct hues, independent of brand/UI colors.
DASHBOARD_PALETTE = [
    '#287D68', '#527FA8', '#D98B40', '#8B6AB8',
    '#258EAA', '#C45C72', '#80752B', '#596579',
    '#A85D36', '#417A38', '#A04E9A', '#3875C4',
    '#B84545', '#8771A0', '#157D83', '#A38A35',
]

def dashboard_colors(names, preferred=None):
    """Allocate distinct colors in input order, reserving known colors first."""
    import colorsys
    names = list(dict.fromkeys(str(n) for n in names))
    preferred = preferred or {}
    result, used = {}, set()
    for name in names:
        color = preferred.get(name)
        if color and color.upper() not in used:
            result[name] = color
            used.add(color.upper())
    for name in names:
        if name in result:
            continue
        color = next((c for c in DASHBOARD_PALETTE if c.upper() not in used), None)
        if color is None:
            i = 0
            while True:
                r, g, b = colorsys.hls_to_rgb((i * 0.61803398875) % 1,
                                               (0.40, 0.53, 0.65)[i % 3], 0.57)
                color = '#{:02X}{:02X}{:02X}'.format(round(r*255), round(g*255), round(b*255))
                if color.upper() not in used:
                    break
                i += 1
        result[name] = color
        used.add(color.upper())
    return result

def dashboard_text_color(color):
    """Pick black or white with greater WCAG contrast on a hex fill."""
    rgb = [int(color[i:i+2], 16)/255 for i in (1, 3, 5)]
    linear = [v/12.92 if v <= 0.04045 else ((v+0.055)/1.055)**2.4 for v in rgb]
    lum = sum(v*w for v,w in zip(linear, (0.2126, 0.7152, 0.0722)))
    return '#FFFFFF' if 1.05/(lum+0.05) >= (lum+0.05)/0.05 else '#000000'
