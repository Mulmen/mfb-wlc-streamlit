
import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

from dataclasses import replace

from mfb_lca import defaults
from mfb_lca.model import CaseInputs, run_case
from mfb_lca.optimize import run_random_search, pareto_mask_minimise


st.set_page_config(
    page_title="Klimatoptimering – Flerbostadshus (WLCA 50 år)",
    layout="wide",
)

st.title("Klimatoptimering av flerbostadshus – nyproduktion & renovering")
st.caption("Förenklad WLCA/WLC-modell (ton CO₂e/m² BTA över 50 år) med interaktiv parametrisering och enkel optimering.")

# -----------------------
# Sidebar inputs
# -----------------------
st.sidebar.header("Scenario & byggnad")

scenario = st.sidebar.selectbox(
    "Scenario",
    ["New construction", "Renovation"],
    index=0,
)

# Geometry
with st.sidebar.expander("Geometri (BTA konstant)", expanded=True):
    bta_m2 = st.number_input("BTA (m²)", min_value=100.0, value=float(defaults.DEFAULT_BTA_M2), step=100.0)
    n_floors = st.slider("Antal våningar", min_value=1, max_value=20, value=int(defaults.DEFAULT_N_FLOORS), step=1)
    floor_to_floor_m = st.slider("Våningshöjd (m)", min_value=2.5, max_value=4.0, value=float(defaults.DEFAULT_FLOOR_TO_FLOOR_M), step=0.1)
    shape_ratio = st.slider("Formfaktor L/B", min_value=1.0, max_value=5.0, value=float(defaults.DEFAULT_SHAPE_RATIO_L_OVER_W), step=0.1)
    wwr = st.slider("Fönsterandel (WWR)", min_value=0.05, max_value=0.60, value=float(defaults.DEFAULT_WWR), step=0.01)

# Baseline archetype (Johari et al. 2024)
st.sidebar.header("Baseline (archetyp)")

archetypes = list(defaults.ARCHETYPE_UVALUES_MFB.keys())
default_archetype = "After 2021" if scenario == "New construction" else "1976–1985"
if default_archetype not in archetypes:
    default_archetype = archetypes[-1]

archetype = st.sidebar.selectbox("Byggperiod (påverkar baseline U-värden)", archetypes, index=archetypes.index(default_archetype))

U_base = defaults.ARCHETYPE_UVALUES_MFB[archetype]

st.sidebar.caption(
    f"Baseline U-värden (W/m²K): vägg {U_base['wall']}, tak {U_base['roof']}, golv {U_base['floor']}, fönster {U_base['window']}."
)

# Climate / degree days
st.sidebar.header("Klimat & drift")

with st.sidebar.expander("Degree-days & laster", expanded=False):
    hdd = st.slider("HDD (K·dag/år)", min_value=1000, max_value=7000, value=int(defaults.DEFAULT_HDD_KDAY), step=50)
    cdd = st.slider("CDD (K·dag/år)", min_value=0, max_value=800, value=int(defaults.DEFAULT_CDD_KDAY), step=10)
    net_heat_factor = st.slider("Netto-värmefaktor (intern + sol-vinster)", 0.50, 1.00, float(defaults.DEFAULT_NET_HEATING_FACTOR), 0.01)
    dhw = st.slider("Tappvarmvatten (kWh/m²·år)", 5.0, 60.0, float(defaults.DEFAULT_DHW_KWH_PER_M2Y), 1.0)
    de = st.slider("Hushållsel (kWh/m²·år)", 5.0, 80.0, float(defaults.DEFAULT_DOMESTIC_ELEC_KWH_PER_M2Y), 1.0)
    pe = st.slider("Fastighetsel (kWh/m²·år)", 0.0, 30.0, float(defaults.DEFAULT_PROPERTY_ELEC_KWH_PER_M2Y), 0.1)

# Envelope measures
st.sidebar.header("Klimatskal")

ins_mats = list(defaults.INSULATION_MATERIALS.keys())

with st.sidebar.expander("Tilläggsisolering (från bilagor: intervall i meter)", expanded=True):
    wall_ins_mat = st.selectbox("Vägg – isolermaterial", ins_mats, index=ins_mats.index("Mineral wool") if "Mineral wool" in ins_mats else 0)
    wall_ins_thk_m = st.slider("Vägg – extra isolertjocklek (m)", 0.0, 0.30, 0.10 if scenario=="Renovation" else 0.05, 0.01)

    roof_ins_mat = st.selectbox("Tak – isolermaterial", ins_mats, index=ins_mats.index("Mineral wool") if "Mineral wool" in ins_mats else 0)
    roof_ins_thk_m = st.slider("Tak – extra isolertjocklek (m)", 0.0, 0.40, 0.15 if scenario=="Renovation" else 0.05, 0.01)

    floor_ins_mat = st.selectbox("Golv – isolermaterial", ins_mats, index=ins_mats.index("EPS") if "EPS" in ins_mats else 0)
    floor_ins_thk_m = st.slider("Golv – extra isolertjocklek (m)", 0.0, 0.40, 0.10 if scenario=="Renovation" else 0.05, 0.01)

# Windows
st.sidebar.header("Fönster")
window_types = list(defaults.WINDOW_TYPES.keys())

keep_existing_windows = False
if scenario == "Renovation":
    keep_existing_windows = st.sidebar.checkbox("Behåll befintliga fönster (ingen fönster-embodied)", value=False)

window_type_key = st.sidebar.selectbox(
    "Nya fönster (typ)",
    window_types,
    index=0,
    disabled=keep_existing_windows,
)

# Ventilation
st.sidebar.header("Ventilation & täthet")
vent_types = list(defaults.VENTILATION_SYSTEMS.keys())
ventilation_system_key = st.sidebar.selectbox("Ventilationssystem", vent_types, index=vent_types.index("HRV (80%)") if "HRV (80%)" in vent_types else 0)

ach_vent = st.sidebar.slider("Ventilationsflöde (ACH)", 0.1, 1.0, 0.5, 0.05)
ach_infil = st.sidebar.slider("Infiltration (ACH)", 0.0, 0.5, 0.10, 0.01)

hrv_eff_override = None
if ventilation_system_key != "Natural ventilation":
    hrv_eff_override = st.sidebar.slider("HRV-verkningsgrad (override)", 0.50, 0.90, 0.80, 0.01)

# HVAC
st.sidebar.header("Värme, kyla, solceller")
heating_system_key = st.sidebar.selectbox("Värmesystem", list(defaults.HEATING_SYSTEMS.keys()), index=0)
cooling_system_key = st.sidebar.selectbox("Kylsystem", list(defaults.COOLING_SYSTEMS.keys()), index=0)

peak_cooling_W_per_m2 = st.sidebar.slider("Toppeffekt kyla (W/m²) – för dimensionering", 0.0, 80.0, 20.0, 1.0)

# PV (as % of roof)
# We need geometry to know roof area; approximate with same formula used in model
from mfb_lca.geometry import compute_geometry
geom_tmp = compute_geometry(bta_m2=bta_m2, n_floors=n_floors, floor_to_floor_m=floor_to_floor_m, shape_ratio_l_over_w=shape_ratio, wwr=wwr)
pv_cover = st.sidebar.slider("PV – takandel (%)", 0, 100, 0, 1)
pv_area_m2 = geom_tmp.roof_m2 * (pv_cover / 100.0)
pv_yield = st.sidebar.slider("PV – specifik årsproduktion (kWh/kWp·år)", 400, 1300, int(defaults.PV_DEFAULTS["specific_yield_kwh_per_kwp_y"]), 25)
allow_export = st.sidebar.checkbox("Kreditera export (tillåt negativ nett-el)", value=True)

# Emissions factors
st.sidebar.header("Emissionsfaktorer (drift)")

use_decarb = st.sidebar.checkbox("Linjär avkarbonisering över 50 år", value=False)

ef_e = st.sidebar.number_input("El (kgCO₂e/kWh)", min_value=0.0, value=float(defaults.DEFAULT_EF_ELECTRICITY), step=0.01, format="%.3f")
ef_dh = st.sidebar.number_input("Fjärrvärme (kgCO₂e/kWh)", min_value=0.0, value=float(defaults.DEFAULT_EF_DISTRICT_HEATING), step=0.01, format="%.3f")
ef_g = st.sidebar.number_input("Gas (kgCO₂e/kWh)", min_value=0.0, value=float(defaults.DEFAULT_EF_GAS), step=0.01, format="%.3f")

ef_e_end = ef_e
ef_dh_end = ef_dh
ef_g_end = ef_g
if use_decarb:
    ef_e_end = st.sidebar.number_input("El slutår (kgCO₂e/kWh)", min_value=0.0, value=float(defaults.DEFAULT_EF_ELECTRICITY_END), step=0.01, format="%.3f")
    ef_dh_end = st.sidebar.number_input("FJV slutår (kgCO₂e/kWh)", min_value=0.0, value=float(defaults.DEFAULT_EF_DISTRICT_HEATING_END), step=0.01, format="%.3f")
    ef_g_end = st.sidebar.number_input("Gas slutår (kgCO₂e/kWh)", min_value=0.0, value=float(defaults.DEFAULT_EF_GAS_END), step=0.01, format="%.3f")

# Embodied conversion & structure proxy
st.sidebar.header("Embodied (material/system)")

kgCO2_per_MJ = st.sidebar.slider("kgCO₂e per MJ (för tabellvärden i MJ/FU)", 0.00, 0.20, float(defaults.DEFAULT_KGCO2_PER_MJ_EMBODIED), 0.005)

default_structure = 250.0 if scenario == "New construction" else 0.0
structure_kg_per_m2 = st.sidebar.slider("Stomme + övrigt ej modellerat (kgCO₂e/m² BTA)", 0.0, 600.0, float(default_structure), 5.0)

include_lighting = st.sidebar.checkbox("Inkludera förenklad belysning (LED, byten)", value=False)

# -----------------------
# Run model
# -----------------------
inputs = CaseInputs(
    scenario=scenario,
    bta_m2=bta_m2,
    n_floors=n_floors,
    floor_to_floor_m=floor_to_floor_m,
    shape_ratio_l_over_w=shape_ratio,
    wwr=wwr,
    archetype=archetype,
    add_insulation_m={"wall": wall_ins_thk_m, "roof": roof_ins_thk_m, "floor": floor_ins_thk_m},
    add_insulation_material={"wall": wall_ins_mat, "roof": roof_ins_mat, "floor": floor_ins_mat},
    baseline_insulation_material={"wall": "Mineral wool", "roof": "Mineral wool", "floor": "Mineral wool"},
    window_type_key=window_type_key,
    keep_existing_windows=keep_existing_windows,
    ventilation_system_key=ventilation_system_key,
    ach_vent=ach_vent,
    ach_infil=ach_infil,
    hrv_eff_override=hrv_eff_override,
    heating_system_key=heating_system_key,
    cooling_system_key=cooling_system_key,
    peak_cooling_W_per_m2=peak_cooling_W_per_m2,
    pv_area_m2=pv_area_m2,
    pv_specific_yield_kwh_per_kwp_y=float(pv_yield),
    allow_pv_export_credit=allow_export,
    hdd_Kday=float(hdd),
    cdd_Kday=float(cdd),
    net_heating_factor=float(net_heat_factor),
    dhw_kwh_per_m2y=float(dhw),
    domestic_elec_kwh_per_m2y=float(de),
    property_elec_kwh_per_m2y=float(pe),
    kgCO2_per_MJ_embodied=float(kgCO2_per_MJ),
    structure_kgCO2_per_m2=float(structure_kg_per_m2),
    include_lighting=include_lighting,
    ef_electricity=float(ef_e),
    ef_district_heat=float(ef_dh),
    ef_gas=float(ef_g),
    use_linear_decarbonisation=use_decarb,
    ef_electricity_end=float(ef_e_end),
    ef_district_heat_end=float(ef_dh_end),
    ef_gas_end=float(ef_g_end),
)

res = run_case(inputs)
wlc = res["wlc"]

# -----------------------
# Layout
# -----------------------
tab1, tab2, tab3 = st.tabs(["Resultat", "Optimering", "Litteratur & antaganden"])

with tab1:
    col1, col2, col3 = st.columns(3)
    col1.metric("Total (50 år)", f"{wlc.total_ton_per_m2:.3f} ton CO₂e/m² BTA")
    col2.metric("Embodied", f"{wlc.embodied_kg/wlc.bta_m2:.0f} kg CO₂e/m²")
    col3.metric("Operational", f"{wlc.operational_kg/wlc.bta_m2:.0f} kg CO₂e/m²")

    st.subheader("Nedbrytning")

    emb = wlc.embodied_breakdown
    op = wlc.operational_breakdown

    breakdown = pd.DataFrame({
        "Komponent": ["Stomme/övrigt", "Klimatskal", "HVAC", "PV", "Belysning", "Drift (el)", "Drift (fjärrvärme)", "Drift (gas)"],
        "kgCO2e": [
            emb["structure_kg"],
            emb["envelope_kg"],
            emb["hvac_kg"],
            emb["pv_kg"],
            emb["lighting_kg"],
            op["electricity_kg"],
            op["district_heat_kg"],
            op["gas_kg"],
        ]
    })
    breakdown["kgCO2e_per_m2"] = breakdown["kgCO2e"] / wlc.bta_m2
    st.dataframe(breakdown, use_container_width=True)

    # Bar chart
    fig, ax = plt.subplots()
    ax.bar(breakdown["Komponent"], breakdown["kgCO2e_per_m2"])
    ax.set_ylabel("kg CO₂e / m² BTA (50 år)")
    ax.set_xticklabels(breakdown["Komponent"], rotation=45, ha="right")
    st.pyplot(fig)

    st.subheader("Energi (levererad) och PV")

    delivered = pd.Series(wlc.delivered_energy)
    energy_df = pd.DataFrame({
        "kWh/m²·år": {
            "El (före PV)": delivered["electricity_kwh_y"] / wlc.bta_m2,
            "PV-produktion": delivered["pv_gen_kwh_y"] / wlc.bta_m2,
            "El (netto)": delivered["net_electricity_kwh_y"] / wlc.bta_m2,
            "Fjärrvärme": delivered["district_heat_kwh_y"] / wlc.bta_m2,
            "Gas": delivered["gas_kwh_y"] / wlc.bta_m2,
        }
    })
    st.dataframe(energy_df, use_container_width=True)

    st.subheader("U-värden och värmeförluster")

    env = res["envelope"]
    hlc = res["heat_loss"]
    u_df = pd.DataFrame({
        "U (W/m²K)": {"Vägg": env.U_wall, "Tak": env.U_roof, "Golv": env.U_floor, "Fönster": env.U_window},
    })
    st.dataframe(u_df, use_container_width=True)

    st.write(
        f"H_trans = {hlc.H_trans_W_per_K:.0f} W/K, H_vent = {hlc.H_vent_W_per_K:.0f} W/K, H_total = {hlc.H_total_W_per_K:.0f} W/K."
    )

    st.info(
        "Tips: om du vill jämföra nyproduktion vs renovering rättvist, tänk igenom hur du vill hantera 'sunk carbon' "
        "(befintlig byggnads stomme) och vilka moduler (A–C, ev D) som ska ingå i jämförelsen."
    )

with tab2:
    st.subheader("Optimering (random search)")

    st.write(
        "Här kan du minimera **ton CO₂e/m²** genom att slumpmässigt testa många kombinationer inom intervall (baserat på bilagornas parameterranger). "
        "Detta är inte en exakt global optimerare, men fungerar bra som screening."
    )

    n_samples = st.slider("Antal prov (samples)", 100, 5000, 800, 100)
    seed = st.number_input("Seed", value=42, step=1)

    st.markdown("**Välj vilka variabler som ska varieras:**")

    cols = st.columns(3)
    vary_wall = cols[0].checkbox("Vägg – extra isolertjocklek", value=True)
    vary_roof = cols[0].checkbox("Tak – extra isolertjocklek", value=True)
    vary_floor = cols[0].checkbox("Golv – extra isolertjocklek", value=False)

    vary_wall_mat = cols[0].checkbox("Vägg – isolermaterial", value=False)
    vary_roof_mat = cols[0].checkbox("Tak – isolermaterial", value=False)
    vary_floor_mat = cols[0].checkbox("Golv – isolermaterial", value=False)

    vary_window = cols[1].checkbox("Fönstertyp", value=True and (not keep_existing_windows))
    vary_heat = cols[1].checkbox("Värmesystem", value=True)
    vary_vent = cols[1].checkbox("Ventilationstyp", value=False)

    vary_pv = cols[2].checkbox("PV-takandel", value=True)
    vary_infil = cols[2].checkbox("Infiltration", value=False)
    vary_wwr = cols[2].checkbox("WWR", value=False)

    var_specs = []

    if vary_wall:
        var_specs.append({"name": "wall_ins_m", "path": "add_insulation_m.wall", "kind": "continuous", "min": 0.0, "max": 0.30})
    if vary_roof:
        var_specs.append({"name": "roof_ins_m", "path": "add_insulation_m.roof", "kind": "continuous", "min": 0.0, "max": 0.40})
    if vary_floor:
        var_specs.append({"name": "floor_ins_m", "path": "add_insulation_m.floor", "kind": "continuous", "min": 0.0, "max": 0.40})

    if vary_wall_mat:
        var_specs.append({"name": "wall_ins_mat", "path": "add_insulation_material.wall", "kind": "discrete", "options": ins_mats})
    if vary_roof_mat:
        var_specs.append({"name": "roof_ins_mat", "path": "add_insulation_material.roof", "kind": "discrete", "options": ins_mats})
    if vary_floor_mat:
        var_specs.append({"name": "floor_ins_mat", "path": "add_insulation_material.floor", "kind": "discrete", "options": ins_mats})

    if vary_window:
        var_specs.append({"name": "window_type", "path": "window_type_key", "kind": "discrete", "options": window_types})

    if vary_heat:
        var_specs.append({"name": "heat_system", "path": "heating_system_key", "kind": "discrete", "options": list(defaults.HEATING_SYSTEMS.keys())})

    if vary_vent:
        var_specs.append({"name": "vent_system", "path": "ventilation_system_key", "kind": "discrete", "options": vent_types})

    if vary_pv:
        var_specs.append({"name": "pv_area_m2", "path": "pv_area_m2", "kind": "continuous", "min": 0.0, "max": "roof_area"})

    if vary_infil:
        var_specs.append({"name": "ach_infil", "path": "ach_infil", "kind": "continuous", "min": 0.0, "max": 0.30})

    if vary_wwr:
        var_specs.append({"name": "wwr", "path": "wwr", "kind": "continuous", "min": 0.10, "max": 0.50})

    run_opt = st.button("Starta optimering")

    if run_opt:
        with st.spinner("Kör optimering..."):
            df = run_random_search(inputs, var_specs, n_samples=n_samples, seed=int(seed))
        st.session_state["opt_df"] = df

    df = st.session_state.get("opt_df", None)

    if df is not None and len(df) > 0:
        st.success(f"Klart! {len(df)} lösningar beräknade.")

        best = df.sort_values("total_ton_per_m2").head(10)
        st.markdown("### Bästa lösningar (lägst total ton CO₂e/m²)")
        st.dataframe(best, use_container_width=True)

        st.markdown("### Pareto (Embodied vs Operational)")
        df2 = df.copy()
        df2["pareto"] = pareto_mask_minimise(df2, "embodied_kg_per_m2", "operational_kg_per_m2")

        fig, ax = plt.subplots()
        ax.scatter(df2["embodied_kg_per_m2"], df2["operational_kg_per_m2"], s=10)
        pareto_df = df2[df2["pareto"]]
        ax.scatter(pareto_df["embodied_kg_per_m2"], pareto_df["operational_kg_per_m2"], s=25)
        ax.set_xlabel("Embodied (kg CO₂e/m²)")
        ax.set_ylabel("Operational (kg CO₂e/m²)")
        st.pyplot(fig)

with tab3:
    st.subheader("Litteratur & antaganden")
    try:
        with open("docs/literature_review.md", "r", encoding="utf-8") as f:
            st.markdown(f.read())
    except FileNotFoundError:
        st.warning("Hittade inte docs/literature_review.md")
