from utils.calculation import render_calculation

# TODO：組員依正式資料修正公式及輸入欄位；保留共用輸出欄位。
def calculate(quantity, factor):
    return quantity * factor

render_calculation('refrigerant', 1, '冷氣及冷凍設備冷媒逸散', '冷氣機 A', calculate)
