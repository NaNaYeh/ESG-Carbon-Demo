from utils.calculation import render_calculation

# TODO：組員依正式資料修正公式及輸入欄位；保留共用輸出欄位。
def calculate(quantity, factor):
    return quantity * factor

render_calculation('electricity', 2, '外購電力間接排放', '電表 A', calculate)
