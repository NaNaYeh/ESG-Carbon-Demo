
import math
from decimal import Decimal


def calculate(quantity, factor):

    quantity = Decimal(str(quantity))
    factor = Decimal(str(factor))

    # 檢查用電量
    if not quantity.is_finite() or quantity < 0:
        raise ValueError('用電量須為大於或等於零的有限數值')

    # 檢查排放係數
    if not factor.is_finite() or factor <= 0:
        raise ValueError('排放係數須為大於零的有限數值')

    # 計算碳排放量
    emission = float(quantity * factor)

    if not math.isfinite(emission):
        raise ValueError('排放量超出可計算範圍')

    return emission
