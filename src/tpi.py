"""Physics-informed Tsunami Potential Index (TPI) calculation utilities."""

from __future__ import annotations

import math
from typing import Mapping, Union
import numpy as np
import pandas as pd

DEFAULT_MECH_WEIGHTS: dict[str, float] = {
    "thrust": 1.0,
    "reverse": 1.0,
    "oblique_reverse": 0.9,
    "normal": 0.6,
    "oblique_normal": 0.55,
    "strike_slip": 0.2,
    "unknown": 0.5,
}

CANONICAL_MECHANISMS = ("thrust", "normal", "strike_slip", "unknown")


def canonicalize_mechanism(mechanism: object) -> str:
    """Map heterogeneous focal-mechanism labels onto the four canonical categories."""
    if mechanism is None or (isinstance(mechanism, float) and math.isnan(mechanism)):
        return "unknown"
    text = str(mechanism).strip().lower().replace("-", "_").replace(" ", "_")
    if text in {"thrust", "reverse", "th", "rv", "oblique_reverse"}:
        return "thrust"
    if text in {"normal", "nm", "nf", "oblique_normal"}:
        return "normal"
    if text in {"strike_slip", "strikeslip", "ss", "strike"}:
        return "strike_slip"
    return "unknown"


def mechanism_from_rake(rake: object) -> str:
    """
    Classify faulting mechanism from USGS moment-tensor / focal-mechanism rake angle (degrees, -180 to 180).

    Standard seismological convention (Aki & Richards):
    - Thrust / Reverse: +30 deg <= rake <= +150 deg
    - Normal: -150 deg <= rake <= -30 deg
    - Strike-slip: |rake| < 30 deg or |rake| > 150 deg
    """
    if rake is None or (isinstance(rake, float) and math.isnan(rake)):
        return "unknown"
    try:
        r = float(rake)
    except (TypeError, ValueError):
        return "unknown"
    if not (-360.0 <= r <= 360.0):
        return "unknown"
    # Normalize to (-180, 180]
    r = ((r + 180.0) % 360.0) - 180.0
    if 30.0 <= r <= 150.0:
        return "thrust"
    if -150.0 <= r <= -30.0:
        return "normal"
    return "strike_slip"


def get_mechanism_weight(
    mechanism: object,
    weights: Mapping[str, float] | None = None,
    uniform_weight: float | None = None,
) -> float:
    """Return physical displacement weight W_mech for a faulting mechanism."""
    if uniform_weight is not None:
        return float(uniform_weight)
    table = dict(DEFAULT_MECH_WEIGHTS)
    if weights:
        table.update(weights)
    canon = canonicalize_mechanism(mechanism)
    return float(table.get(canon, table["unknown"]))


def compute_tpi_scalar(
    mw: float,
    depth_km: float,
    mechanism: object = "unknown",
    depth_scale_km: float = 70.0,
    weights: Mapping[str, float] | None = None,
    uniform_weight: float | None = None,
) -> float:
    """
    Compute the physically-motivated Tsunami Potential Index (TPI):

        TPI = 10^(1.5 * (Mw - 5)) * exp(-h / lambda) * W_mech

    where Mw is moment magnitude, h is hypocentral depth (km, clamped >= 0),
    lambda is depth attenuation scale (default 70 km), and W_mech is mechanism weight.
    """
    h = max(0.0, float(depth_km))
    potency = 10.0 ** (1.5 * (float(mw) - 5.0))
    attenuation = math.exp(-h / float(depth_scale_km))
    w_mech = get_mechanism_weight(mechanism, weights=weights, uniform_weight=uniform_weight)
    return float(potency * attenuation * w_mech)


def compute_tpi_series(
    df: pd.DataFrame,
    mag_col: str = "magnitude",
    depth_col: str = "depth_km",
    mech_col: str = "mechanism",
    depth_scale_km: float = 70.0,
    weights: Mapping[str, float] | None = None,
    uniform_weight: float | None = None,
) -> pd.Series:
    """Vectorized TPI computation over an earthquake DataFrame."""
    mw = df[mag_col].astype(float).to_numpy()
    h = np.clip(df[depth_col].astype(float).to_numpy(), 0.0, None)
    if uniform_weight is not None:
        w = np.full(len(df), float(uniform_weight), dtype=float)
    else:
        w = (
            df[mech_col]
            .apply(lambda m: get_mechanism_weight(m, weights=weights))
            .to_numpy(dtype=float)
        )
    tpi = (10.0 ** (1.5 * (mw - 5.0))) * np.exp(-h / float(depth_scale_km)) * w
    return pd.Series(tpi, index=df.index, name="tpi")
