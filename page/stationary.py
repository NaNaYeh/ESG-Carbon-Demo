from utils.calculation import render_calculation

# TODO：組員依正式資料修正公式及輸入欄位；保留共用輸出欄位。
def calculate(quantity, factor):
    return quantity * factor

render_calculation('stationary', 1, '鍋爐、發電機及固定設備燃料使用', '鍋爐 A', calculate)
