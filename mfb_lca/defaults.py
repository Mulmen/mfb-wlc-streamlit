
"""
Defaults and parameter ranges for the Streamlit whole-life carbon (WLC) model.

Most default ranges are grounded in:
- Shadram & Mukkavaara (2024): optimisation variables and ranges (Table 3), and embodied energy data (Tables 4–6).
- Johari et al. (2024): archetype U-values for Swedish multi-family buildings by construction period (Table 3), and retrofit targets for BBR/PASSIVE HOUSE.
- Li et al. (2025): review insights on life-cycle stages and importance of replacements and system lifetimes.

NOTE:
This tool is intentionally a *simplified* model designed for early-stage screening and optimisation.
Users should replace default factors with project-specific EPD/LCA data when available.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, Literal, Optional

# ---------------------------
# Reference study period
# ---------------------------
DEFAULT_STUDY_PERIOD_YEARS = 50

# ---------------------------
# Geometry defaults (BTA is kept constant in optimisation)
# ---------------------------
DEFAULT_BTA_M2 = 6000
DEFAULT_N_FLOORS = 5
DEFAULT_FLOOR_TO_FLOOR_M = 3.0
DEFAULT_SHAPE_RATIO_L_OVER_W = 2.0  # length/width
DEFAULT_WWR = 0.25  # window-to-wall ratio

# ---------------------------
# Climate (degree-day) defaults
# ---------------------------
# These are *approximate* and editable by the user in the UI.
DEFAULT_HDD_KDAY = 3500  # heating degree days, base ~17°C (user-adjustable)
DEFAULT_CDD_KDAY = 100   # cooling degree days, base ~24°C (user-adjustable)

DEFAULT_DESIGN_DELTA_T_K = 36.0  # for peak load sizing, e.g., 20°C indoor, -16°C outdoor (user-adjustable)

# ---------------------------
# Operational intensity defaults (kWh/m2·yr)
# From Shadram & Mukkavaara (2024), Table 6.
# ---------------------------
DEFAULT_DHW_KWH_PER_M2Y = 25.0
DEFAULT_DOMESTIC_ELEC_KWH_PER_M2Y = 30.0
DEFAULT_PROPERTY_ELEC_KWH_PER_M2Y = 7.7

# Net heating demand factor to account (crudely) for internal + solar gains.
DEFAULT_NET_HEATING_FACTOR = 0.80

# ---------------------------
# Emission factors defaults (kgCO2e/kWh) - editable
# ---------------------------
DEFAULT_EF_ELECTRICITY = 0.05
DEFAULT_EF_DISTRICT_HEATING = 0.08
DEFAULT_EF_GAS = 0.23

# Linear decarbonisation defaults (end-of-period factors)
DEFAULT_EF_ELECTRICITY_END = 0.02
DEFAULT_EF_DISTRICT_HEATING_END = 0.05
DEFAULT_EF_GAS_END = 0.20

# ---------------------------
# Embodied-energy-to-CO2 conversion (kgCO2e per MJ)
# Shadram tables provide embodied energy in MJ/FU. Users can override.
# ---------------------------
DEFAULT_KGCO2_PER_MJ_EMBODIED = 0.07

# ---------------------------
# Passive envelope measure ranges (Shadram & Mukkavaara, 2024, Table 3)
# ---------------------------
RANGE_FLOOR_INS_THK_M = (0.0, 0.4)
RANGE_WALL_INS_THK_M = (0.0, 0.3)
RANGE_ROOF_DECK_INS_THK_M = (0.0, 0.4)
RANGE_ROOF_ADD_INS_THK_M = (0.0, 0.4)

# ---------------------------
# Archetype U-values for Swedish multi-family buildings (Johari et al., 2024, Table 3)
# Units: W/m2K
# ---------------------------
ARCHETYPE_UVALUES_MFB = {
    "Before 1960": {"wall": 0.55, "roof": 0.35, "floor": 0.53, "window": 2.9},
    "1961–1975":   {"wall": 0.35, "roof": 0.30, "floor": 0.40, "window": 2.4},
    "1976–1985":   {"wall": 0.32, "roof": 0.20, "floor": 0.30, "window": 2.0},
    "1986–1995":   {"wall": 0.28, "roof": 0.17, "floor": 0.25, "window": 1.8},
    "1996–2005":   {"wall": 0.20, "roof": 0.14, "floor": 0.20, "window": 1.5},
    "2006–2010":   {"wall": 0.19, "roof": 0.13, "floor": 0.15, "window": 1.7},
    "2011–2020":   {"wall": 0.19, "roof": 0.13, "floor": 0.15, "window": 1.7},
    "After 2021":  {"wall": 0.19, "roof": 0.13, "floor": 0.15, "window": 1.7},
}

# Retrofit target packages from Johari et al. (2024)
RETROFIT_TARGETS = {
    "BBR (U-targets)": {"wall": 0.18, "roof": 0.13, "floor": 0.15, "window": 1.2, "hrv_eff_min": None},
    "Passive House":   {"wall": 0.10, "roof": 0.10, "floor": 0.10, "window": 0.8, "hrv_eff_min": 0.75},
    "Custom":          {"wall": None, "roof": None, "floor": None, "window": None, "hrv_eff_min": None},
}

# ---------------------------
# Materials (Shadram & Mukkavaara, 2024, Table 4)
# Embodied energy units:
# - insulation: MJ per m3
# - windows: MJ per m2
# ---------------------------
INSULATION_MATERIALS = {
    "Cellulose":     {"lambda": 0.042, "embodied_MJ_per_m3": 106.0,   "lifespan_years": None},
    "Mineral wool":  {"lambda": 0.039, "embodied_MJ_per_m3": 830.0,   "lifespan_years": None},
    "EPS":           {"lambda": 0.035, "embodied_MJ_per_m3": 2658.0,  "lifespan_years": None},
    "PIR":           {"lambda": 0.028, "embodied_MJ_per_m3": 3063.0,  "lifespan_years": None},
    "VIP":           {"lambda": 0.007, "embodied_MJ_per_m3": 40634.0, "lifespan_years": None},
}

WINDOW_TYPES = {
    "Standard triple (U=1.2)": {"U": 1.2, "embodied_MJ_per_m2": 1462.0, "lifespan_years": 30},
    "High-perf triple (U=0.9)": {"U": 0.9, "embodied_MJ_per_m2": 1585.0, "lifespan_years": 30},
}

# ---------------------------
# HVAC + PV (Shadram & Mukkavaara, 2024, Table 5)
# ---------------------------
HEATING_SYSTEMS = {
    "District heating": {"carrier": "district_heat", "eff_or_cop": 0.95, "capacity_kw": None, "embodied_MJ_per_unit": 0.0, "lifespan_years": 25},
    "Direct electric":  {"carrier": "electricity",   "eff_or_cop": 1.00, "capacity_kw": None, "embodied_MJ_per_unit": 0.0, "lifespan_years": 25},
    "Air/air heat pump": {"carrier": "electricity", "eff_or_cop": 3.0,  "capacity_kw": 5.24, "embodied_MJ_per_unit": 35100.0, "lifespan_years": 20},
    "Geothermal heat pump": {"carrier": "electricity", "eff_or_cop": 4.0, "capacity_kw": 46.52, "embodied_MJ_per_unit": 103000.0, "lifespan_years": 20},
    "Gas boiler": {"carrier": "gas", "eff_or_cop": 0.9, "capacity_kw": 24.0, "embodied_MJ_per_unit": 5190.0, "lifespan_years": 20},
}

COOLING_SYSTEMS = {
    "None": {"carrier": None, "eff_or_cop": None, "capacity_kw": None, "embodied_MJ_per_unit": 0.0, "lifespan_years": None},
    "Air/air heat pump": {"carrier": "electricity", "eff_or_cop": 3.0, "capacity_kw": 5.24, "embodied_MJ_per_unit": 35100.0, "lifespan_years": 20},
    "Internal AC unit": {"carrier": "electricity", "eff_or_cop": 3.0, "capacity_kw": 4.5, "embodied_MJ_per_unit": 5320.0, "lifespan_years": 20},
}

VENTILATION_SYSTEMS = {
    "Natural ventilation": {"hrv_eff": 0.0, "embodied_MJ_per_unit": 0.0, "lifespan_years": None},
    "HRV (80%)": {"hrv_eff": 0.80, "embodied_MJ_per_unit": 6950.0, "lifespan_years": 25},
}

PV_DEFAULTS = {
    "power_Wp_per_m2": 230.0,
    "embodied_MJ_per_m2": 3860.0,
    "lifespan_years": 25,
    "specific_yield_kwh_per_kwp_y": 900.0,  # user editable
    "degradation_per_year": 0.005,  # optional
}

# ---------------------------
# Very simple layer-resistance defaults (m2K/W).
# These represent non-insulation layers + surface resistances.
# ---------------------------
R_FIXED = {
    "wall": 0.20,
    "roof": 0.20,
    "floor": 0.17,
}

# Default baseline insulation material for back-calculating baseline thickness from archetype U-values
DEFAULT_BASELINE_INSULATION = {
    "wall": "Mineral wool",
    "roof": "Mineral wool",
    "floor": "Mineral wool",
}

