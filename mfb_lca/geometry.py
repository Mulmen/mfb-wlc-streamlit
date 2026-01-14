
from __future__ import annotations
from dataclasses import dataclass

import math

@dataclass(frozen=True)
class Geometry:
    """Simple rectangular building geometry based on BTA and number of floors."""
    bta_m2: float
    n_floors: int
    floor_to_floor_m: float
    shape_ratio_l_over_w: float
    wwr: float  # window-to-wall ratio

    footprint_m2: float
    length_m: float
    width_m: float
    perimeter_m: float

    wall_gross_m2: float
    window_m2: float
    wall_opaque_m2: float

    roof_m2: float
    ground_floor_m2: float
    volume_m3: float

def compute_geometry(
    bta_m2: float,
    n_floors: int,
    floor_to_floor_m: float,
    shape_ratio_l_over_w: float,
    wwr: float,
) -> Geometry:
    if n_floors < 1:
        raise ValueError("n_floors must be >= 1")
    if bta_m2 <= 0:
        raise ValueError("bta_m2 must be > 0")
    if floor_to_floor_m <= 0:
        raise ValueError("floor_to_floor_m must be > 0")
    if shape_ratio_l_over_w <= 0:
        raise ValueError("shape_ratio_l_over_w must be > 0")
    if not (0 <= wwr < 1):
        raise ValueError("wwr must be in [0, 1)")

    footprint = bta_m2 / n_floors
    width = math.sqrt(footprint / shape_ratio_l_over_w)
    length = width * shape_ratio_l_over_w
    perimeter = 2 * (length + width)

    wall_gross = perimeter * floor_to_floor_m * n_floors
    window_area = wall_gross * wwr
    wall_opaque = max(0.0, wall_gross - window_area)

    roof = footprint
    ground_floor = footprint
    volume = footprint * floor_to_floor_m * n_floors

    return Geometry(
        bta_m2=bta_m2,
        n_floors=n_floors,
        floor_to_floor_m=floor_to_floor_m,
        shape_ratio_l_over_w=shape_ratio_l_over_w,
        wwr=wwr,
        footprint_m2=footprint,
        length_m=length,
        width_m=width,
        perimeter_m=perimeter,
        wall_gross_m2=wall_gross,
        window_m2=window_area,
        wall_opaque_m2=wall_opaque,
        roof_m2=roof,
        ground_floor_m2=ground_floor,
        volume_m3=volume,
    )
