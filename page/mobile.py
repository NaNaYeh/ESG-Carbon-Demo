from utils.calculation import render_calculation

# TODO：組員依正式資料修正公式及輸入欄位；保留共用輸出欄位。
def calculate(quantity, factor):
    return quantity * factor

render_calculation('mobile', 1, '公司車輛及移動設備燃料使用', '公務車 A', calculate)
