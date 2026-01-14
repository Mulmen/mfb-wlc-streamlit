
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Dict, Optional

from .geometry import Geometry
from . import defaults

@dataclass(frozen=True)
class EnvelopeState:
    """Computed U-values after applying insulation additions/replacements."""
    U_wall: float
    U_roof: float
    U_floor: float
    U_window: float
    hrv_eff: float

    # For transparency, also keep computed baseline thicknesses (m)
    t_wall_base_m: float
    t_roof_base_m: float
    t_floor_base_m: float

def _baseline_thickness_from_u(U_base: float, lambda_base: float, R_fixed: float) -> float:
    """
    Back-calculate an *effective* baseline insulation thickness using:
        1/U = R_fixed + t/lambda
    This is a pragmatic simplification for early-stage screening.
    """
    if U_base <= 0:
        raise ValueError("U_base must be > 0")
    R_total = 1.0 / U_base
    R_ins = max(0.0, R_total - R_fixed)
    return R_ins * lambda_base

def compute_envelope_state(
    *,
    U_base: Dict[str, float],
    baseline_insulation: Dict[str, str],
    add_insulation_m: Dict[str, float],
    add_insulation_material: Dict[str, str],
    window_U: float,
    hrv_eff: float,
) -> EnvelopeState:
    """
    Compute U-values after adding extra insulation layers to baseline envelope.

    Parameters
    ----------
    U_base: dict with keys wall, roof, floor, window (W/m2K)
    baseline_insulation: dict with keys wall, roof, floor mapping to material name in defaults.INSULATION_MATERIALS
    add_insulation_m: dict with keys wall, roof, floor (m) thickness added
    add_insulation_material: dict with keys wall, roof, floor mapping to material
    window_U: chosen window U-value after replacement (W/m2K)
    hrv_eff: heat recovery efficiency (0..1)
    """
    # --- Baseline thickness (effective) ---
    t_base = {}
    for el in ["wall", "roof", "floor"]:
        mat_name = baseline_insulation.get(el, defaults.DEFAULT_BASELINE_INSULATION[el])
        lam = defaults.INSULATION_MATERIALS[mat_name]["lambda"]
        t_base[el] = _baseline_thickness_from_u(U_base[el], lam, defaults.R_FIXED[el])

    # --- New U-values with added layer (series resistance) ---
    U_new = {}
    for el in ["wall", "roof", "floor"]:
        lam_base = defaults.INSULATION_MATERIALS[baseline_insulation.get(el, defaults.DEFAULT_BASELINE_INSULATION[el])]["lambda"]
        lam_add = defaults.INSULATION_MATERIALS[add_insulation_material[el]]["lambda"]
        t_add = max(0.0, float(add_insulation_m.get(el, 0.0)))

        R_total = defaults.R_FIXED[el] + (t_base[el] / lam_base) + (t_add / lam_add if t_add > 0 else 0.0)
        U_new[el] = 1.0 / R_total if R_total > 0 else U_base[el]

    return EnvelopeState(
        U_wall=U_new["wall"],
        U_roof=U_new["roof"],
        U_floor=U_new["floor"],
        U_window=float(window_U),
        hrv_eff=max(0.0, min(1.0, float(hrv_eff))),
        t_wall_base_m=t_base["wall"],
        t_roof_base_m=t_base["roof"],
        t_floor_base_m=t_base["floor"],
    )

@dataclass(frozen=True)
class HeatLossCoefficients:
    H_trans_W_per_K: float
    H_vent_W_per_K: float
    H_total_W_per_K: float

def compute_heat_loss_coefficients(
    geom: Geometry,
    env: EnvelopeState,
    ach_vent: float,
    ach_infil: float,
) -> HeatLossCoefficients:
    """
    Calculate heat loss coefficients (W/K) using:
      H_trans = Σ U*A
      H_vent = 0.33 * V * (ACH_infil + ACH_vent*(1-η_HRV))
    """
    if ach_vent < 0 or ach_infil < 0:
        raise ValueError("ACH values must be >= 0")

    H_trans = (
        env.U_wall * geom.wall_opaque_m2
        + env.U_window * geom.window_m2
        + env.U_roof * geom.roof_m2
        + env.U_floor * geom.ground_floor_m2
    )

    ach_effective = ach_infil + ach_vent * (1.0 - env.hrv_eff)
    H_vent = 0.33 * geom.volume_m3 * ach_effective

    return HeatLossCoefficients(
        H_trans_W_per_K=H_trans,
        H_vent_W_per_K=H_vent,
        H_total_W_per_K=H_trans + H_vent,
    )

@dataclass(frozen=True)
class AnnualEnergyNeeds:
    space_heating_kwh_y: float
    space_cooling_kwh_y: float
    dhw_kwh_y: float
    domestic_elec_kwh_y: float
    property_elec_kwh_y: float

def compute_annual_energy_needs(
    *,
    H_total_W_per_K: float,
    hdd_Kday: float,
    cdd_Kday: float,
    net_heating_factor: float,
    bta_m2: float,
    dhw_kwh_per_m2y: float,
    domestic_elec_kwh_per_m2y: float,
    property_elec_kwh_per_m2y: float,
) -> AnnualEnergyNeeds:
    """
    Degree-day based annual space-conditioning needs.
    Q_heat = H_total * HDD * 24 / 1000 * net_heating_factor
    Q_cool = H_total * CDD * 24 / 1000 (very simplified)
    """
    if bta_m2 <= 0:
        raise ValueError("bta_m2 must be > 0")
    net_heating_factor = max(0.0, min(1.0, float(net_heating_factor)))

    q_heat = H_total_W_per_K * hdd_Kday * 24.0 / 1000.0 * net_heating_factor
    q_cool = H_total_W_per_K * cdd_Kday * 24.0 / 1000.0

    return AnnualEnergyNeeds(
        space_heating_kwh_y=max(0.0, q_heat),
        space_cooling_kwh_y=max(0.0, q_cool),
        dhw_kwh_y=max(0.0, dhw_kwh_per_m2y * bta_m2),
        domestic_elec_kwh_y=max(0.0, domestic_elec_kwh_per_m2y * bta_m2),
        property_elec_kwh_y=max(0.0, property_elec_kwh_per_m2y * bta_m2),
    )

