
from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Literal, Optional

from . import defaults
from .geometry import compute_geometry, Geometry
from .energy import compute_envelope_state, compute_heat_loss_coefficients, compute_annual_energy_needs, EnvelopeState
from .embodied import compute_embodied_energy_MJ, embodied_MJ_to_CO2kg, EmbodiedCO2Breakdown
from .lca import compute_delivered_energy, compute_operational_co2, assemble_wlc_result, WLCResult

ScenarioType = Literal["New construction", "Renovation"]

@dataclass(frozen=True)
class CaseInputs:
    scenario: ScenarioType

    # Geometry
    bta_m2: float = defaults.DEFAULT_BTA_M2
    n_floors: int = defaults.DEFAULT_N_FLOORS
    floor_to_floor_m: float = defaults.DEFAULT_FLOOR_TO_FLOOR_M
    shape_ratio_l_over_w: float = defaults.DEFAULT_SHAPE_RATIO_L_OVER_W
    wwr: float = defaults.DEFAULT_WWR

    # Baseline archetype
    archetype: str = "After 2021"

    # Envelope measures
    baseline_insulation_material: Dict[str, str] = None  # wall/roof/floor
    add_insulation_m: Dict[str, float] = None  # wall/roof/floor
    add_insulation_material: Dict[str, str] = None  # wall/roof/floor

    window_type_key: str = "Standard triple (U=1.2)"  # used for embodied energy and U
    keep_existing_windows: bool = False  # for renovation

    # Ventilation + airtightness
    ventilation_system_key: str = "HRV (80%)"
    ach_vent: float = 0.5
    ach_infil: float = 0.1
    hrv_unit_max_flow_m3h: float = 5000.0
    hrv_eff_override: Optional[float] = None

    # HVAC
    heating_system_key: str = "District heating"
    cooling_system_key: str = "None"
    peak_cooling_W_per_m2: float = 20.0

    # PV
    pv_area_m2: float = 0.0
    pv_specific_yield_kwh_per_kwp_y: float = defaults.PV_DEFAULTS["specific_yield_kwh_per_kwp_y"]
    allow_pv_export_credit: bool = True

    # Climate / degree days
    hdd_Kday: float = defaults.DEFAULT_HDD_KDAY
    cdd_Kday: float = defaults.DEFAULT_CDD_KDAY
    net_heating_factor: float = defaults.DEFAULT_NET_HEATING_FACTOR
    design_deltaT_K: float = defaults.DEFAULT_DESIGN_DELTA_T_K

    # Loads
    dhw_kwh_per_m2y: float = defaults.DEFAULT_DHW_KWH_PER_M2Y
    domestic_elec_kwh_per_m2y: float = defaults.DEFAULT_DOMESTIC_ELEC_KWH_PER_M2Y
    property_elec_kwh_per_m2y: float = defaults.DEFAULT_PROPERTY_ELEC_KWH_PER_M2Y

    # Study period
    study_years: float = defaults.DEFAULT_STUDY_PERIOD_YEARS

    # Embodied factors
    kgCO2_per_MJ_embodied: float = defaults.DEFAULT_KGCO2_PER_MJ_EMBODIED
    structure_kgCO2_per_m2: float = 0.0  # user input, covers A1-A5 structure + remaining non-modelled components

    include_lighting: bool = False

    # Operational emission factors
    ef_electricity: float = defaults.DEFAULT_EF_ELECTRICITY
    ef_district_heat: float = defaults.DEFAULT_EF_DISTRICT_HEATING
    ef_gas: float = defaults.DEFAULT_EF_GAS

    use_linear_decarbonisation: bool = False
    ef_electricity_end: float = defaults.DEFAULT_EF_ELECTRICITY_END
    ef_district_heat_end: float = defaults.DEFAULT_EF_DISTRICT_HEATING_END
    ef_gas_end: float = defaults.DEFAULT_EF_GAS_END

def run_case(inputs: CaseInputs) -> dict:
    """
    Run the full simplified WLC pipeline for the given case.
    Returns a dictionary with geometry, envelope state, energy, embodied, operational and WLC result.
    """
    # Defaults for dict fields
    baseline_ins = inputs.baseline_insulation_material or defaults.DEFAULT_BASELINE_INSULATION
    add_ins_m = inputs.add_insulation_m or {"wall": 0.0, "roof": 0.0, "floor": 0.0}
    add_ins_mat = inputs.add_insulation_material or {"wall": "EPS", "roof": "Mineral wool", "floor": "EPS"}

    # Geometry
    geom = compute_geometry(
        bta_m2=inputs.bta_m2,
        n_floors=inputs.n_floors,
        floor_to_floor_m=inputs.floor_to_floor_m,
        shape_ratio_l_over_w=inputs.shape_ratio_l_over_w,
        wwr=inputs.wwr,
    )

    # Baseline U-values from archetype (Johari et al. 2024)
    if inputs.archetype not in defaults.ARCHETYPE_UVALUES_MFB:
        raise KeyError(f"Unknown archetype: {inputs.archetype}")
    U_base = defaults.ARCHETYPE_UVALUES_MFB[inputs.archetype].copy()

    # Window U: for renovation keep existing or replace
    winU = U_base["window"] if (inputs.scenario == "Renovation" and inputs.keep_existing_windows) else defaults.WINDOW_TYPES[inputs.window_type_key]["U"]

    # HRV efficiency:
    hrv_eff = defaults.VENTILATION_SYSTEMS[inputs.ventilation_system_key]["hrv_eff"]
    if inputs.hrv_eff_override is not None:
        hrv_eff = max(0.0, min(1.0, float(inputs.hrv_eff_override)))

    env = compute_envelope_state(
        U_base=U_base,
        baseline_insulation=baseline_ins,
        add_insulation_m=add_ins_m,
        add_insulation_material=add_ins_mat,
        window_U=winU,
        hrv_eff=hrv_eff,
    )

    # Heat loss coefficients
    hlc = compute_heat_loss_coefficients(
        geom=geom,
        env=env,
        ach_vent=inputs.ach_vent,
        ach_infil=inputs.ach_infil,
    )

    # Annual energy needs (before HVAC efficiencies)
    needs = compute_annual_energy_needs(
        H_total_W_per_K=hlc.H_total_W_per_K,
        hdd_Kday=inputs.hdd_Kday,
        cdd_Kday=inputs.cdd_Kday,
        net_heating_factor=inputs.net_heating_factor,
        bta_m2=geom.bta_m2,
        dhw_kwh_per_m2y=inputs.dhw_kwh_per_m2y,
        domestic_elec_kwh_per_m2y=inputs.domestic_elec_kwh_per_m2y,
        property_elec_kwh_per_m2y=inputs.property_elec_kwh_per_m2y,
    )

    # Delivered energy (carriers) incl PV
    delivered = compute_delivered_energy(
        needs=needs,
        geom=geom,
        heating_system_key=inputs.heating_system_key,
        cooling_system_key=inputs.cooling_system_key,
        pv_area_m2=inputs.pv_area_m2,
        pv_specific_yield_kwh_per_kwp_y=inputs.pv_specific_yield_kwh_per_kwp_y,
        allow_pv_export_credit=inputs.allow_pv_export_credit,
        hvac_loss_fraction=0.10,
    )

    # Operational CO2
    op = compute_operational_co2(
        delivered=delivered,
        study_years=inputs.study_years,
        ef_electricity_kg_per_kwh=inputs.ef_electricity,
        ef_district_heat_kg_per_kwh=inputs.ef_district_heat,
        ef_gas_kg_per_kwh=inputs.ef_gas,
        ef_electricity_end=inputs.ef_electricity_end,
        ef_district_heat_end=inputs.ef_district_heat_end,
        ef_gas_end=inputs.ef_gas_end,
        use_linear_decarbonisation=inputs.use_linear_decarbonisation,
    )

    # Embodied energy (MJ) -> CO2
    include_baseline_envelope = inputs.scenario == "New construction"
    include_windows = inputs.scenario == "New construction" or (inputs.scenario == "Renovation" and not inputs.keep_existing_windows)

    # Avoid double counting of air/air HP if selected for both heating and cooling
    cooling_key_for_embodied = inputs.cooling_system_key
    if inputs.cooling_system_key == "Air/air heat pump" and inputs.heating_system_key == "Air/air heat pump":
        cooling_key_for_embodied = "None"

    emb_MJ = compute_embodied_energy_MJ(
        geom=geom,
        env=env,
        add_insulation_m=add_ins_m,
        baseline_insulation_material=baseline_ins,
        add_insulation_material=add_ins_mat,
        window_type_key=inputs.window_type_key,
        include_baseline_envelope=include_baseline_envelope,
        include_windows=include_windows,
        study_years=inputs.study_years,
        heating_system_key=inputs.heating_system_key,
        cooling_system_key=cooling_key_for_embodied,
        ventilation_system_key=inputs.ventilation_system_key,
        H_total_W_per_K=hlc.H_total_W_per_K,
        design_deltaT_K=inputs.design_deltaT_K,
        peak_cooling_W_per_m2=inputs.peak_cooling_W_per_m2,
        ach_vent=inputs.ach_vent,
        hrv_unit_max_flow_m3h=inputs.hrv_unit_max_flow_m3h,
        pv_area_m2=inputs.pv_area_m2,
        include_lighting=inputs.include_lighting,
        structure_MJ=0.0,  # structure handled via kg override below
    )

    structure_kg = max(0.0, inputs.structure_kgCO2_per_m2) * geom.bta_m2
    emb_co2 = embodied_MJ_to_CO2kg(
        emb=emb_MJ,
        kgCO2_per_MJ=inputs.kgCO2_per_MJ_embodied,
        structure_kg_override=structure_kg,
    )

    wlc = assemble_wlc_result(
        study_years=inputs.study_years,
        geom=geom,
        embodied_co2_breakdown={
            "structure_kg": emb_co2.structure_kg,
            "envelope_kg": emb_co2.envelope_kg,
            "hvac_kg": emb_co2.hvac_kg,
            "pv_kg": emb_co2.pv_kg,
            "lighting_kg": emb_co2.lighting_kg,
            "total_kg": emb_co2.total_kg,
        },
        operational=op,
        delivered=delivered,
    )

    return {
        "geometry": geom,
        "envelope": env,
        "heat_loss": hlc,
        "needs": needs,
        "delivered": delivered,
        "embodied_MJ": emb_MJ,
        "embodied_CO2": emb_co2,
        "operational_CO2": op,
        "wlc": wlc,
    }
