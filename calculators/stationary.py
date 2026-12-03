from dataclasses import dataclass
from typing import Dict
 
KCAL_TO_TJ = 4.1868e-9  # 環境部排放係數表說明：1 kcal = 4.1868e-9 TJ
 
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
 
 
FUEL_SPECS: Dict[str, FuelSpec] = {
    "diesel": FuelSpec(
        key="diesel",
        name="柴油",
        default_unit="L",
        lhv_kcal_per_default_unit=8636.0,
        ef_co2_kg_per_tj=74100.0,
        ef_ch4_kg_per_tj=3.0,
        ef_n2o_kg_per_tj=0.6,
        source_note="LHV: 環境部114年度公告 8,636 kcal/L (2026/2/10)；固定燃燒 EF",
    ),
    "natural_gas_ng1": FuelSpec(
        key="natural_gas_ng1",
        name="天然氣 (NG1)",
        default_unit="m3",
        lhv_kcal_per_default_unit=8067.0,
        ef_co2_kg_per_tj=56100.0,
        ef_ch4_kg_per_tj=1.0,
        ef_n2o_kg_per_tj=0.1,
        source_note="LHV: 環境部114年度公告 NG1 8,067 kcal/m3 (HHV 8,963 × 90%)；固定燃燒 EF",
    ),
    "natural_gas_ng2": FuelSpec(
        key="natural_gas_ng2",
        name="天然氣 (NG2)",
        default_unit="m3",
        lhv_kcal_per_default_unit=8728.0,
        ef_co2_kg_per_tj=56100.0,
        ef_ch4_kg_per_tj=1.0,
        ef_n2o_kg_per_tj=0.1,
        source_note="LHV: 環境部114年度公告 NG2 8,728 kcal/m3 (HHV 9,698 × 90%)；固定燃燒 EF",
    ),
    "lpg_kg": FuelSpec(
        key="lpg_kg",
        name="液化石油氣 (kg)",
        default_unit="kg",
        lhv_kcal_per_default_unit=10972.0,
        ef_co2_kg_per_tj=63100.0,
        ef_ch4_kg_per_tj=1.0,
        ef_n2o_kg_per_tj=0.1,
        source_note="LHV: 環境部114年度公告 10,972 kcal/kg (2026/2/10)；固定燃燒 EF",
    ),
    "lpg_l": FuelSpec(
        key="lpg_l",
        name="液化石油氣 (L)",
        default_unit="L",
        lhv_kcal_per_default_unit=5993.0,
        ef_co2_kg_per_tj=63100.0,
        ef_ch4_kg_per_tj=1.0,
        ef_n2o_kg_per_tj=0.1,
        source_note="LHV: 環境部114年度公告 5,993 kcal/L (2026/2/10)；固定燃燒 EF",
    ),
    "fuel_oil": FuelSpec(
        key="fuel_oil",
        name="燃料油",
        default_unit="L",
        lhv_kcal_per_default_unit=9600.0,
        ef_co2_kg_per_tj=77400.0,
        ef_ch4_kg_per_tj=3.0,
        ef_n2o_kg_per_tj=0.6,
        source_note="預設參考 LHV 9,600 kcal/L；非114年度該公告品項，請依實際油品或盤查案指定核對",
    ),
}
 
 
def normalize_quantity(amount: float, unit: str, target_unit: str) -> float:
    if amount < 0:
        raise ValueError("活動數據不可為負數")
    u = unit.strip().lower()
    t = target_unit.strip().lower()
    if u == t:
        return amount
    if u == "kl" and t == "l":
        return amount * 1000.0
    if u == "l" and t == "kl":
        return amount / 1000.0
    raise ValueError(f"不支援的單位轉換: {unit} -> {target_unit}")
 
 
def calculate_stationary_emissions(
    fuel_key: str,
    amount: float,
    unit: str | None = None,
    gwp_version: str = "AR6",
    custom_lhv_kcal: float | None = None,
    custom_ef_kg_per_tj: Dict[str, float] | None = None,
) -> dict:
    if fuel_key not in FUEL_SPECS:
        raise KeyError(f"未知的燃料鍵值: {fuel_key}")
    if gwp_version not in GWP_TABLES:
        raise KeyError(f"不支援的 GWP 版本: {gwp_version}")
 
    spec = FUEL_SPECS[fuel_key]
    used_unit = unit if unit is not None else spec.default_unit
    norm_amount = normalize_quantity(amount, used_unit, spec.default_unit)
 
    lhv = custom_lhv_kcal if custom_lhv_kcal is not None else spec.lhv_kcal_per_default_unit
    if lhv < 0:
        raise ValueError("低位熱值不可為負數")
 
    energy_tj = norm_amount * lhv * KCAL_TO_TJ
 
    ef = {
        "CO2": (custom_ef_kg_per_tj or {}).get("CO2", spec.ef_co2_kg_per_tj),
        "CH4": (custom_ef_kg_per_tj or {}).get("CH4", spec.ef_ch4_kg_per_tj),
        "N2O": (custom_ef_kg_per_tj or {}).get("N2O", spec.ef_n2o_kg_per_tj),
    }
 
    emissions_kg = {gas: energy_tj * ef[gas] for gas in ("CO2", "CH4", "N2O")}
    gwp = GWP_TABLES[gwp_version]
    co2e_by_gas_kg = {gas: emissions_kg[gas] * gwp[gas] for gas in ("CO2", "CH4", "N2O")}
    total_co2e_kg = sum(co2e_by_gas_kg.values())
 
    return {
        "fuel_key": spec.key,
        "fuel_name": spec.name,
        "input_amount": amount,
        "input_unit": used_unit,
        "normalized_amount": norm_amount,
        "normalized_unit": spec.default_unit,
        "lhv_kcal_per_unit": lhv,
        "energy_tj": energy_tj,
        "gwp_version": gwp_version,
        "emissions_kg": emissions_kg,
        "co2e_by_gas_kg": co2e_by_gas_kg,
        "total_co2e_kg": total_co2e_kg,
        "total_co2e_tonnes": total_co2e_kg / 1000.0,
        "source_note": spec.source_note,
    }
