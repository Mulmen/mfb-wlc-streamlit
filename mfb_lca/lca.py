
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Optional

import math

from .geometry import Geometry
from .energy import AnnualEnergyNeeds
from . import defaults

@dataclass(frozen=True)
class DeliveredEnergy:
    electricity_kwh_y: float
    district_heat_kwh_y: float
    gas_kwh_y: float
    pv_gen_kwh_y: float
    net_electricity_kwh_y: float  # after PV (can be negative if export credited)

@dataclass(frozen=True)
class OperationalCO2:
    electricity_kg: float
    district_heat_kg: float
    gas_kg: float
    total_kg: float

def _avg_linear(ef0: float, ef_end: float) -> float:
    return 0.5 * (ef0 + ef_end)

def compute_pv_generation_kwh_y(
    pv_area_m2: float,
    roof_area_m2: float,
    *,
    power_Wp_per_m2: float,
    specific_yield_kwh_per_kwp_y: float,
    degradation_per_year: float = 0.0,
    study_years: float = defaults.DEFAULT_STUDY_PERIOD_YEARS,
) -> float:
    """
    Annual PV generation (kWh/y). Uses a simple specific yield.
    Optionally applies an average degradation factor over the period.
    """
    pv_area_m2 = max(0.0, min(float(pv_area_m2), float(roof_area_m2)))
    if pv_area_m2 <= 0:
        return 0.0
    kwp = pv_area_m2 * power_Wp_per_m2 / 1000.0
    gen0 = kwp * specific_yield_kwh_per_kwp_y

    # average over study period with linear degradation
    d = max(0.0, float(degradation_per_year))
    if d <= 0:
        return gen0
    # mean factor over N years for linear degradation ~ 1 - d*(N-1)/2
    mean_factor = max(0.0, 1.0 - d * (study_years - 1.0) / 2.0)
    return gen0 * mean_factor

def compute_delivered_energy(
    *,
    needs: AnnualEnergyNeeds,
    geom: Geometry,
    heating_system_key: str,
    cooling_system_key: str,
    pv_area_m2: float,
    pv_specific_yield_kwh_per_kwp_y: float,
    allow_pv_export_credit: bool,
    # system losses as fraction of demand (Shadram Table 6 used 10%)
    hvac_loss_fraction: float = 0.10,
) -> DeliveredEnergy:
    heat = defaults.HEATING_SYSTEMS[heating_system_key]
    cool = defaults.COOLING_SYSTEMS[cooling_system_key]

    # Apply a simple HVAC system loss factor (distribution losses etc.)
    q_heat = needs.space_heating_kwh_y * (1.0 + hvac_loss_fraction)
    q_dhw = needs.dhw_kwh_y * (1.0 + hvac_loss_fraction)

    # Heating + DHW carrier demand
    carrier = heat["carrier"]
    eff = heat["eff_or_cop"]
    if carrier is None:
        raise ValueError("Heating system must have a carrier")
    if eff is None or eff <= 0:
        raise ValueError("Heating system eff/COP must be > 0")

    delivered_elec = 0.0
    delivered_dh = 0.0
    delivered_gas = 0.0

    if carrier == "electricity":
        delivered_elec += (q_heat + q_dhw) / eff
    elif carrier == "district_heat":
        delivered_dh += (q_heat + q_dhw) / eff
    elif carrier == "gas":
        delivered_gas += (q_heat + q_dhw) / eff
    else:
        raise ValueError(f"Unknown heating carrier: {carrier}")

    # Cooling carrier demand
    if cool["carrier"] is not None:
        cop_c = cool["eff_or_cop"]
        if cop_c is None or cop_c <= 0:
            raise ValueError("Cooling COP must be > 0")
        delivered_elec += needs.space_cooling_kwh_y / cop_c

    # Base electricity loads
    delivered_elec += needs.domestic_elec_kwh_y + needs.property_elec_kwh_y

    # PV generation
    pv_gen = compute_pv_generation_kwh_y(
        pv_area_m2=pv_area_m2,
        roof_area_m2=geom.roof_m2,
        power_Wp_per_m2=defaults.PV_DEFAULTS["power_Wp_per_m2"],
        specific_yield_kwh_per_kwp_y=pv_specific_yield_kwh_per_kwp_y,
        degradation_per_year=defaults.PV_DEFAULTS["degradation_per_year"],
        study_years=defaults.DEFAULT_STUDY_PERIOD_YEARS,
    )

    net_elec = delivered_elec - pv_gen
    if not allow_pv_export_credit:
        net_elec = max(0.0, net_elec)

    return DeliveredEnergy(
        electricity_kwh_y=delivered_elec,
        district_heat_kwh_y=delivered_dh,
        gas_kwh_y=delivered_gas,
        pv_gen_kwh_y=pv_gen,
        net_electricity_kwh_y=net_elec,
    )

def compute_operational_co2(
    *,
    delivered: DeliveredEnergy,
    study_years: float,
    ef_electricity_kg_per_kwh: float,
    ef_district_heat_kg_per_kwh: float,
    ef_gas_kg_per_kwh: float,
    ef_electricity_end: Optional[float] = None,
    ef_district_heat_end: Optional[float] = None,
    ef_gas_end: Optional[float] = None,
    use_linear_decarbonisation: bool = False,
) -> OperationalCO2:
    if study_years <= 0:
        raise ValueError("study_years must be > 0")

    if use_linear_decarbonisation:
        e_e = _avg_linear(ef_electricity_kg_per_kwh, ef_electricity_end if ef_electricity_end is not None else ef_electricity_kg_per_kwh)
        e_dh = _avg_linear(ef_district_heat_kg_per_kwh, ef_district_heat_end if ef_district_heat_end is not None else ef_district_heat_kg_per_kwh)
        e_g = _avg_linear(ef_gas_kg_per_kwh, ef_gas_end if ef_gas_end is not None else ef_gas_kg_per_kwh)
    else:
        e_e, e_dh, e_g = ef_electricity_kg_per_kwh, ef_district_heat_kg_per_kwh, ef_gas_kg_per_kwh

    elec_kg = delivered.net_electricity_kwh_y * e_e * study_years
    dh_kg = delivered.district_heat_kwh_y * e_dh * study_years
    gas_kg = delivered.gas_kwh_y * e_g * study_years

    total = elec_kg + dh_kg + gas_kg
    return OperationalCO2(
        electricity_kg=elec_kg,
        district_heat_kg=dh_kg,
        gas_kg=gas_kg,
        total_kg=total,
    )

@dataclass(frozen=True)
class WLCResult:
    study_years: float
    bta_m2: float

    embodied_kg: float
    operational_kg: float
    total_kg: float

    total_ton_per_m2: float

    # Breakdowns
    embodied_breakdown: dict
    operational_breakdown: dict
    delivered_energy: dict

def assemble_wlc_result(
    *,
    study_years: float,
    geom: Geometry,
    embodied_co2_breakdown: dict,
    operational: OperationalCO2,
    delivered: DeliveredEnergy,
) -> WLCResult:
    embodied_total = float(embodied_co2_breakdown["total_kg"])
    operational_total = float(operational.total_kg)
    total = embodied_total + operational_total
    ton_per_m2 = total / geom.bta_m2 / 1000.0

    return WLCResult(
        study_years=study_years,
        bta_m2=geom.bta_m2,
        embodied_kg=embodied_total,
        operational_kg=operational_total,
        total_kg=total,
        total_ton_per_m2=ton_per_m2,
        embodied_breakdown=embodied_co2_breakdown,
        operational_breakdown={
            "electricity_kg": operational.electricity_kg,
            "district_heat_kg": operational.district_heat_kg,
            "gas_kg": operational.gas_kg,
            "total_kg": operational.total_kg,
        },
        delivered_energy={
            "electricity_kwh_y": delivered.electricity_kwh_y,
            "district_heat_kwh_y": delivered.district_heat_kwh_y,
            "gas_kwh_y": delivered.gas_kwh_y,
            "pv_gen_kwh_y": delivered.pv_gen_kwh_y,
            "net_electricity_kwh_y": delivered.net_electricity_kwh_y,
        },
    )
