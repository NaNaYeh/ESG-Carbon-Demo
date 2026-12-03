from dataclasses import dataclass
from typing import Dict


# 1 kcal = 4.1868e-9 TJ
KCAL_TO_TJ = 4.1868e-9

GWP_TABLES: Dict[str, Dict[str, float]] = {
    "AR5": {"CO2": 1.0, "CH4": 28.0, "N2O": 265.0},
    "AR6": {"CO2": 1.0, "CH4": 27.9, "N2O": 273.0},
}


@dataclass(frozen=True)
class FuelSpec:
    key: str
    name: str
    default_unit: str
    lhv_kcal_per_default_unit: float
    ef_co2_kg_per_tj: float
    ef_ch4_kg_per_tj: float
    ef_n2o_kg_per_tj: float
    source_note: str
    applicable_year: int


# 移動排放源係數表（使用者提供資料）
# 排放係數單位：kg/TJ；低位熱值單位：kcal/L
FUEL_SPECS: Dict[str, FuelSpec] = {
    "diesel": FuelSpec(
        key="diesel",
        name="柴油",
        default_unit="L",
        lhv_kcal_per_default_unit=8636.0,
        ef_co2_kg_per_tj=74100.0,
        ef_ch4_kg_per_tj=3.9,
        ef_n2o_kg_per_tj=3.9,
        source_note="移動排放係數表；來源：中油；適用年度：2025",
        applicable_year=2025,
    ),
    "fuel_oil": FuelSpec(
        key="fuel_oil",
        name="燃料油",
        default_unit="L",
        lhv_kcal_per_default_unit=7586.0,
        ef_co2_kg_per_tj=69300.0,
        ef_ch4_kg_per_tj=3.8,
        ef_n2o_kg_per_tj=5.7,
        source_note="移動排放係數表；來源：中油；適用年度：2025",
        applicable_year=2025,
    ),
}


def normalize_quantity(amount: float, unit: str, target_unit: str) -> float:
    """將活動數據轉換成燃料規格的預設單位。"""
    if amount < 0:
        raise ValueError("活動數據不可為負數")

    source = unit.strip().lower()
    target = target_unit.strip().lower()

    if source == target:
        return amount
    if source == "kl" and target == "l":
        return amount * 1000.0
    if source == "l" and target == "kl":
        return amount / 1000.0

    raise ValueError(f"不支援的單位轉換: {unit} -> {target_unit}")


def calculate_mobile_emissions(
    fuel_key: str,
    amount: float,
    unit: str | None = None,
    gwp_version: str = "AR6",
    custom_lhv_kcal: float | None = None,
    custom_ef_kg_per_tj: Dict[str, float] | None = None,
) -> dict:
    """
    計算移動排放源 CO2、CH4、N2O 及 CO2e。

    公式：
        活動數據(L) × 低位熱值(kcal/L) × 4.1868e-9 = 能源使用量(TJ)
        各氣體排放量(kg) = 能源使用量(TJ) × 排放係數(kg/TJ)
        CO2e(kg) = CO2(kg)×GWP_CO2 + CH4(kg)×GWP_CH4 + N2O(kg)×GWP_N2O

    custom_ef_kg_per_tj 可傳入 {"CO2": ..., "CH4": ..., "N2O": ...}
    覆寫個別氣體係數；未提供的氣體仍使用燃料預設係數。
    """
    if fuel_key not in FUEL_SPECS:
        raise KeyError(f"未知的燃料鍵值: {fuel_key}")
    if gwp_version not in GWP_TABLES:
        raise KeyError(f"不支援的 GWP 版本: {gwp_version}")

    spec = FUEL_SPECS[fuel_key]
    used_unit = unit if unit is not None else spec.default_unit
    normalized_amount = normalize_quantity(amount, used_unit, spec.default_unit)

    lhv = (
        custom_lhv_kcal
        if custom_lhv_kcal is not None
        else spec.lhv_kcal_per_default_unit
    )
    if lhv < 0:
        raise ValueError("低位熱值不可為負數")

    custom_ef = custom_ef_kg_per_tj or {}
    ef = {
        "CO2": custom_ef.get("CO2", spec.ef_co2_kg_per_tj),
        "CH4": custom_ef.get("CH4", spec.ef_ch4_kg_per_tj),
        "N2O": custom_ef.get("N2O", spec.ef_n2o_kg_per_tj),
    }
    if any(value < 0 for value in ef.values()):
        raise ValueError("排放係數不可為負數")

    energy_tj = normalized_amount * lhv * KCAL_TO_TJ

    emissions_kg = {
        gas: energy_tj * ef[gas] for gas in ("CO2", "CH4", "N2O")
    }
    gwp = GWP_TABLES[gwp_version]
    co2e_by_gas_kg = {
        gas: emissions_kg[gas] * gwp[gas] for gas in ("CO2", "CH4", "N2O")
    }
    total_co2e_kg = sum(co2e_by_gas_kg.values())

    return {
        "source_category": "移動排放源",
        "fuel_key": spec.key,
        "fuel_name": spec.name,
        "input_amount": amount,
        "input_unit": used_unit,
        "normalized_amount": normalized_amount,
        "normalized_unit": spec.default_unit,
        "lhv_kcal_per_unit": lhv,
        "energy_tj": energy_tj,
        "emission_factors_kg_per_tj": ef,
        "gwp_version": gwp_version,
        "emissions_kg": emissions_kg,
        "co2e_by_gas_kg": co2e_by_gas_kg,
        "total_co2e_kg": total_co2e_kg,
        "total_co2e_tonnes": total_co2e_kg / 1000.0,
        "source": "中油",
        "applicable_year": spec.applicable_year,
        "source_note": spec.source_note,
    }


if __name__ == "__main__":
    # 範例：計算 1,000 L 柴油及 500 L 燃料油，採用 AR6 GWP
    for key, quantity in (("diesel", 1000.0), ("fuel_oil", 500.0)):
        result = calculate_mobile_emissions(
            fuel_key=key,
            amount=quantity,
            unit="L",
            gwp_version="AR6",
        )
        print(
            f"{result['fuel_name']}：{result['input_amount']:,.2f} L，"
            f"CO2e = {result['total_co2e_kg']:,.3f} kg "
            f"({result['total_co2e_tonnes']:,.6f} tonnes)"
        ) 