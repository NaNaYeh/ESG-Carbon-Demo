"""化糞池逸散排放計算，依使用者提供的百貨公司案例。"""
import math

GWP_CH4 = 28.0  # AR5


def calculate_septic_emissions(area, space, hours, days, water, bod, bo, mcf):
    """面積 m²、每人面積 m²/人、時數 h、日數 d、污水 L/人日、BOD mg/L。"""
    values = [area, space, hours, days, water, bod, bo, mcf]
    if not all(math.isfinite(x) and x > 0 for x in values):
        raise ValueError('所有參數須為大於零的有限數值')
    if hours > 24:
        raise ValueError('每日使用時數不可超過24小時')
    if days > 366 or days != int(days):
        raise ValueError('年度使用日數須為整數且不得超過366日')
    if mcf > 1:
        raise ValueError('MCF 不可大於1')

    people = area / space * (hours / 24)
    daily_bod = water * bod / 1e9  # t BOD / 人日
    annual_bod = people * days * daily_bod  # t BOD
    methane_factor = bo * mcf  # t CH4 / t BOD
    methane_t = annual_bod * methane_factor
    co2e_tonnes = methane_t * GWP_CH4
    co2e_kg = co2e_tonnes * 1000
    composite_factor = methane_factor * GWP_CH4 * 1000  # kgCO2e / t BOD
    if not all(math.isfinite(x) for x in (people, daily_bod, annual_bod,
            methane_factor, methane_t, co2e_tonnes, co2e_kg, composite_factor)):
        raise ValueError('計算結果超出數值範圍')
    return {
        'people': people,
        'daily_bod': daily_bod,
        'annual_bod': annual_bod,
        'methane_factor': methane_factor,
        'methane_t': methane_t,
        'gwp_version': 'AR5',
        'gwp': GWP_CH4,
        'composite_factor': composite_factor,
        'total_co2e_kg': co2e_kg,
        'total_co2e_tonnes': co2e_tonnes,
    }


def calculate_building_emissions(area, space, hours, days, water, bod, bo, mcf,
                                 method='area_time', seats=0, staff=0):
    """依表2-6推估人數，再沿用原甲烷公式。旅館不乘時間係數。"""
    if method not in ('area_time', 'area', 'seat_area_time'):
        raise ValueError('未知人數計算方式')
    if not all(math.isfinite(v) and v > 0 for v in (area, space)):
        raise ValueError('面積及每人面積須大於零')
    base = area / space
    if method == 'seat_area_time':
        if not all(math.isfinite(v) and v >= 0 and v == int(v) for v in (seats, staff)):
            raise ValueError('席位及工作人員須為非負整數')
        base = max(base, seats * 0.75 + staff)
    effective_hours = 24 if method == 'area' else hours
    result = calculate_septic_emissions(base, 1, effective_hours, days, water, bod, bo, mcf)
    result['base_people'] = base
    result['time_factor'] = effective_hours / 24
    return result
