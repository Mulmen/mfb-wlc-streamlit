
from __future__ import annotations
from dataclasses import dataclass
import math
from typing import Dict, Optional, Tuple

from .geometry import Geometry
from .energy import EnvelopeState, HeatLossCoefficients
from . import defaults

def replacement_count(study_years: float, lifespan_years: Optional[float]) -> int:
    """
    Number of installations over the study period, including the initial one.
    If lifespan is None -> assume it lasts the whole building/study period -> 1.
    """
    if lifespan_years is None or lifespan_years <= 0:
        return 1
    return max(1, int(math.ceil(study_years / lifespan_years)))

@dataclass(frozen=True)
class EmbodiedMJBreakdown:
    structure_MJ: float
    insulation_MJ: float
    windows_MJ: float
    hvac_MJ: float
    pv_MJ: float
    lighting_MJ: float
    total_MJ: float

@dataclass(frozen=True)
class EmbodiedCO2Breakdown:
    structure_kg: float
    envelope_kg: float
    hvac_kg: float
    pv_kg: float
    lighting_kg: float
    total_kg: float

def compute_embodied_energy_MJ(
    *,
    geom: Geometry,
    env: EnvelopeState,
    add_insulation_m: Dict[str, float],
    baseline_insulation_material: Dict[str, str],
    add_insulation_material: Dict[str, str],
    window_type_key: str,
    include_baseline_envelope: bool,
    include_windows: bool,
    study_years: float,
    # HVAC selection
    heating_system_key: str,
    cooling_system_key: str,
    ventilation_system_key: str,
    H_total_W_per_K: float,
    design_deltaT_K: float,
    peak_cooling_W_per_m2: float,
    ach_vent: float,
    hrv_unit_max_flow_m3h: float,
    # PV
    pv_area_m2: float,
    # Optional lighting
    include_lighting: bool,
    lux_required: float = 150.0,
    lumens_per_bulb: float = 1055.0,
    bulb_embodied_MJ_per_unit: float = 256.4,
    bulb_lifespan_years: float = 10.0,
    # Structure proxy (handled in CO2 space, but we allow MJ too)
    structure_MJ: float = 0.0,
) -> EmbodiedMJBreakdown:
    """
    Compute embodied energy (MJ) based on Shadram & Mukkavaara (2024) tables (MJ/FU),
    scaled to the building geometry and service life.

    Note: For structure we keep a placeholder (structure_MJ) because the input in the UI
    is typically done as kgCO2e/m2, not MJ.
    """
    # ---- Insulation ----
    insulation_MJ = 0.0
    for el, area in [("wall", geom.wall_opaque_m2), ("roof", geom.roof_m2), ("floor", geom.ground_floor_m2)]:
        t_add = max(0.0, float(add_insulation_m.get(el, 0.0)))
        mat_add = add_insulation_material[el]
        ee_add = defaults.INSULATION_MATERIALS[mat_add]["embodied_MJ_per_m3"]

        # Added insulation (retrofit or extra for new build)
        if t_add > 0:
            vol_add = area * t_add
            insulation_MJ += vol_add * ee_add  # lifespan same as building in Shadram Table 4

        # Baseline insulation included only for new build
        if include_baseline_envelope:
            mat_base = baseline_insulation_material[el]
            ee_base = defaults.INSULATION_MATERIALS[mat_base]["embodied_MJ_per_m3"]
            # baseline thickness stored in env (effective)
            t_base = getattr(env, f"t_{el}_base_m")
            vol_base = area * t_base
            insulation_MJ += vol_base * ee_base

    # ---- Windows ----
    windows_MJ = 0.0
    if include_windows:
        if window_type_key not in defaults.WINDOW_TYPES:
            raise KeyError(f"Unknown window_type_key: {window_type_key}")
        win = defaults.WINDOW_TYPES[window_type_key]
        ee_win = win["embodied_MJ_per_m2"]
        life = win["lifespan_years"]
        n = replacement_count(study_years, life)
        windows_MJ = geom.window_m2 * ee_win * n

    # ---- HVAC systems ----
    hvac_MJ = 0.0
    # heating
    heat = defaults.HEATING_SYSTEMS[heating_system_key]
    if heat["embodied_MJ_per_unit"] > 0:
        P_peak_kw = H_total_W_per_K * design_deltaT_K / 1000.0
        cap = heat["capacity_kw"]
        units = 1 if cap is None else int(math.ceil(P_peak_kw / cap))
        nrep = replacement_count(study_years, heat["lifespan_years"])
        hvac_MJ += units * heat["embodied_MJ_per_unit"] * nrep

    # cooling
    cool = defaults.COOLING_SYSTEMS[cooling_system_key]
    if cool["embodied_MJ_per_unit"] > 0:
        P_cool_peak_kw = geom.bta_m2 * peak_cooling_W_per_m2 / 1000.0
        cap = cool["capacity_kw"]
        units = 1 if cap is None else int(math.ceil(P_cool_peak_kw / cap))
        nrep = replacement_count(study_years, cool["lifespan_years"])
        hvac_MJ += units * cool["embodied_MJ_per_unit"] * nrep

    # ventilation
    vent = defaults.VENTILATION_SYSTEMS[ventilation_system_key]
    if vent["embodied_MJ_per_unit"] > 0:
        flow_m3h = ach_vent * geom.volume_m3  # ACH * volume gives m3/h
        units = max(1, int(math.ceil(flow_m3h / max(1.0, hrv_unit_max_flow_m3h))))
        nrep = replacement_count(study_years, vent["lifespan_years"])
        hvac_MJ += units * vent["embodied_MJ_per_unit"] * nrep

    # ---- PV ----
    pv_MJ = 0.0
    pv_area_m2 = max(0.0, min(float(pv_area_m2), geom.roof_m2))
    if pv_area_m2 > 0:
        ee_pv = defaults.PV_DEFAULTS["embodied_MJ_per_m2"]
        nrep = replacement_count(study_years, defaults.PV_DEFAULTS["lifespan_years"])
        pv_MJ = pv_area_m2 * ee_pv * nrep

    # ---- Lighting (optional) ----
    lighting_MJ = 0.0
    if include_lighting:
        bulbs = int(math.ceil((geom.bta_m2 * lux_required) / max(1.0, lumens_per_bulb)))
        nrep = replacement_count(study_years, bulb_lifespan_years)
        lighting_MJ = bulbs * bulb_embodied_MJ_per_unit * nrep

    total = structure_MJ + insulation_MJ + windows_MJ + hvac_MJ + pv_MJ + lighting_MJ
    return EmbodiedMJBreakdown(
        structure_MJ=structure_MJ,
        insulation_MJ=insulation_MJ,
        windows_MJ=windows_MJ,
        hvac_MJ=hvac_MJ,
        pv_MJ=pv_MJ,
        lighting_MJ=lighting_MJ,
        total_MJ=total,
    )

def embodied_MJ_to_CO2kg(
    emb: EmbodiedMJBreakdown,
    *,
    kgCO2_per_MJ: float,
    structure_kg_override: float = 0.0,
) -> EmbodiedCO2Breakdown:
    """
    Convert embodied energy (MJ) to embodied CO2e using an adjustable conversion factor.

    Structure is usually handled with a project-specific kgCO2e input (override), since the
    Shadram paper does not provide structure embodied energy for multi-family concrete/timber systems.
    """
    k = max(0.0, float(kgCO2_per_MJ))

    insulation_kg = emb.insulation_MJ * k
    windows_kg = emb.windows_MJ * k
    hvac_kg = emb.hvac_MJ * k
    pv_kg = emb.pv_MJ * k
    lighting_kg = emb.lighting_MJ * k

    # If user provides structure kg explicitly, use that.
    structure_kg = max(0.0, float(structure_kg_override)) if structure_kg_override > 0 else emb.structure_MJ * k

    total = structure_kg + insulation_kg + windows_kg + hvac_kg + pv_kg + lighting_kg

    return EmbodiedCO2Breakdown(
        structure_kg=structure_kg,
        envelope_kg=insulation_kg + windows_kg,
        hvac_kg=hvac_kg,
        pv_kg=pv_kg,
        lighting_kg=lighting_kg,
        total_kg=total,
    )
