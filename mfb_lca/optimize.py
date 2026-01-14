
from __future__ import annotations

from dataclasses import replace
import math
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from .model import CaseInputs, run_case
from .geometry import compute_geometry

def _get_nested_dict(d: Optional[dict], default: dict) -> dict:
    if d is None:
        return default.copy()
    return {**default, **d}

def _set_nested(ci: CaseInputs, path: str, value: Any) -> CaseInputs:
    """
    Set a nested attribute on CaseInputs.
    Supported paths:
      - "add_insulation_m.wall"
      - "add_insulation_material.roof"
      - "baseline_insulation_material.floor"
    """
    if "." not in path:
        return replace(ci, **{path: value})

    root, key = path.split(".", 1)

    if root == "add_insulation_m":
        base = _get_nested_dict(ci.add_insulation_m, {"wall": 0.0, "roof": 0.0, "floor": 0.0})
        base[key] = float(value)
        return replace(ci, add_insulation_m=base)

    if root == "add_insulation_material":
        base = _get_nested_dict(ci.add_insulation_material, {"wall": "EPS", "roof": "Mineral wool", "floor": "EPS"})
        base[key] = str(value)
        return replace(ci, add_insulation_material=base)

    if root == "baseline_insulation_material":
        base = _get_nested_dict(ci.baseline_insulation_material, {"wall": "Mineral wool", "roof": "Mineral wool", "floor": "Mineral wool"})
        base[key] = str(value)
        return replace(ci, baseline_insulation_material=base)

    raise KeyError(f"Unsupported nested path: {path}")

def sample_value(spec: Dict[str, Any], rng: np.random.Generator) -> Any:
    kind = spec["kind"]
    if kind == "continuous":
        lo, hi = spec["min"], spec["max"]
        return float(rng.uniform(lo, hi))
    if kind == "discrete":
        opts = spec["options"]
        return rng.choice(opts)
    if kind == "integer":
        lo, hi = int(spec["min"]), int(spec["max"])
        return int(rng.integers(lo, hi + 1))
    raise ValueError(f"Unknown spec kind: {kind}")

def pareto_mask_minimise(df: pd.DataFrame, x: str, y: str) -> np.ndarray:
    """
    Boolean mask for non-dominated points when minimising both x and y.
    O(N^2) but ok for a few thousand samples.
    """
    xs = df[x].to_numpy()
    ys = df[y].to_numpy()
    n = len(df)
    keep = np.ones(n, dtype=bool)
    for i in range(n):
        if not keep[i]:
            continue
        # Any point j that is <= in both and < in at least one dominates i
        dom = (xs <= xs[i]) & (ys <= ys[i]) & ((xs < xs[i]) | (ys < ys[i]))
        if np.any(dom):
            keep[i] = False
    return keep

def run_random_search(
    base_inputs: CaseInputs,
    var_specs: List[Dict[str, Any]],
    n_samples: int = 500,
    seed: int = 42,
) -> pd.DataFrame:
    """
    Random search over a variable space. Returns a DataFrame with parameters and results.

    Each spec dict must contain:
      - name: output column name
      - path: CaseInputs attribute or nested path, e.g., "pv_area_m2" or "add_insulation_m.wall"
      - kind: "continuous" | "discrete" | "integer"
      - min/max OR options
    """
    rng = np.random.default_rng(seed)

    # Run baseline once to get geometry (for any dependent ranges)
    base_res = run_case(base_inputs)
    roof_area = base_res["geometry"].roof_m2

    # If any var spec requests pv_area_m2 max='roof', resolve it
    resolved_specs = []
    for s in var_specs:
        s2 = dict(s)
        if s2.get("max") == "roof_area":
            s2["max"] = roof_area
        resolved_specs.append(s2)

    rows = []
    for i in range(n_samples):
        ci = base_inputs
        params = {}
        for spec in resolved_specs:
            v = sample_value(spec, rng)
            ci = _set_nested(ci, spec["path"], v)
            params[spec["name"]] = v

        res = run_case(ci)
        wlc = res["wlc"]
        emb = res["embodied_CO2"]
        op = res["operational_CO2"]

        rows.append({
            **params,
            "total_ton_per_m2": wlc.total_ton_per_m2,
            "embodied_kg_per_m2": emb.total_kg / wlc.bta_m2,
            "operational_kg_per_m2": op.total_kg / wlc.bta_m2,
            "net_electricity_kwh_per_m2y": res["delivered"].net_electricity_kwh_y / wlc.bta_m2,
            "district_heat_kwh_per_m2y": res["delivered"].district_heat_kwh_y / wlc.bta_m2,
            "gas_kwh_per_m2y": res["delivered"].gas_kwh_y / wlc.bta_m2,
        })

    df = pd.DataFrame(rows)
    return df
