"""Drinking-water quality limits used by JalDrishti.

Every threshold in this file is taken from a published standard:

  BIS  - Bureau of Indian Standards, IS 10500:2012 "Drinking Water - Specification"
         (second revision). The standard lists an *acceptable limit* and, for some
         parameters, a *permissible limit in the absence of an alternate source*.
  WHO  - World Health Organization, "Guidelines for Drinking-water Quality",
         4th edition (2017) plus the 2022 addendum.

JalDrishti uses three bands per parameter:

  PASS      value is inside the acceptable limit                     -> 0 risk
  MARGINAL  acceptable limit < value <= permissible limit            -> elevated risk,
            water is usable only when no better source exists
  FAIL      value is beyond the permissible limit, or a health-based
            parameter is exceeded, or any coliform is detected        -> unsafe

The label rule used to build the training set is intentionally simple and fully
auditable: a sample is UNSAFE when at least one parameter is in the FAIL band.
A sample that is only MARGINAL is still labelled SAFE (it is drinkable when no
alternate source exists) but carries a higher modelled risk score.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, asdict
from typing import Dict, List, Literal


Direction = Literal["max", "range"]


@dataclass(frozen=True)
class Parameter:
    key: str
    label: str
    unit: str
    # "max": a one-sided limit (value must stay below); "range": two-sided (pH)
    direction: Direction
    acceptable_low: float | None
    acceptable_high: float | None
    permissible_high: float | None
    bis_ref: str
    who_ref: str
    health_based: bool
    note: str

    def band(self, value: float) -> str:
        """Return 'pass', 'marginal' or 'fail' for a measured value."""
        if self.direction == "range":
            lo = self.acceptable_low if self.acceptable_low is not None else float("-inf")
            hi = self.acceptable_high if self.acceptable_high is not None else float("inf")
            # pH has no relaxation beyond the 6.5-8.5 band in IS 10500, so a value
            # outside the band is treated as a failure of the acceptable limit.
            if lo <= value <= hi:
                return "pass"
            # Treat a deviation of more than 0.5 pH units as an outright failure.
            if value < lo - 0.5 or value > hi + 0.5:
                return "fail"
            return "marginal"

        hi = self.acceptable_high
        if hi is None:
            return "pass"
        if value <= hi:
            return "pass"
        ph = self.permissible_high
        if ph is None:
            # Health-based parameter with no relaxation: any exceedance fails.
            return "fail"
        return "marginal" if value <= ph else "fail"

    def excess_ratio(self, value: float) -> float:
        """How far past the acceptable limit the value sits (1.0 = at the limit)."""
        if self.direction == "range":
            lo = self.acceptable_low if self.acceptable_low is not None else 0.0
            hi = self.acceptable_high if self.acceptable_high is not None else 0.0
            if lo <= value <= hi:
                return 1.0 if value > 0 else 1.0
            span = max(hi - lo, 1e-9)
            dist = (lo - value) if value < lo else (value - hi)
            return 1.0 + dist / span
        hi = self.acceptable_high or 0.0
        if hi <= 0:
            return 1.0
        return max(value / hi, 1.0)

    def limit_text(self) -> str:
        if self.direction == "range":
            return f"{self.acceptable_low:g} – {self.acceptable_high:g} {self.unit}".strip()
        base = f"<= {self.acceptable_high:g} {self.unit}".strip()
        if self.permissible_high is not None:
            base += f" · max {self.permissible_high:g}"
        return base


PARAMETERS: List[Parameter] = [
    Parameter(
        key="ph", label="pH", unit="",
        direction="range", acceptable_low=6.5, acceptable_high=8.5,
        permissible_high=None, bis_ref="IS 10500:2012, acceptable 6.5-8.5, no relaxation",
        who_ref="WHO 2017: 6.5-8.5 (operational)", health_based=False,
        note="Corrosion and disinfection efficiency both depend on pH.",
    ),
    Parameter(
        key="turbidity", label="Turbidity", unit="NTU",
        direction="max", acceptable_low=None, acceptable_high=1.0, permissible_high=5.0,
        bis_ref="IS 10500:2012, acceptable 1, permissible 5 NTU",
        who_ref="WHO 2017: <= 5 NTU, < 1 NTU for effective disinfection", health_based=False,
        note="Cloudiness shields microbes from chlorine and signals filter failure.",
    ),
    Parameter(
        key="tds", label="Total dissolved solids", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=500, permissible_high=2000,
        bis_ref="IS 10500:2012, acceptable 500, permissible 2000 mg/L",
        who_ref="WHO 2017: < 1000 mg/L for palatability", health_based=False,
        note="Salts and minerals; high TDS makes water taste bad and signals salinity ingress.",
    ),
    Parameter(
        key="hardness", label="Total hardness (as CaCO3)", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=200, permissible_high=600,
        bis_ref="IS 10500:2012, acceptable 200, permissible 600 mg/L",
        who_ref="WHO 2017: no health-based guideline, 100-300 mg/L palatability", health_based=False,
        note="Calcium and magnesium; scaling in pipes, soap that will not lather.",
    ),
    Parameter(
        key="chloride", label="Chloride", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=250, permissible_high=1000,
        bis_ref="IS 10500:2012, acceptable 250, permissible 1000 mg/L",
        who_ref="WHO 2017: 250 mg/L (taste threshold)", health_based=False,
        note="A marker of sewage or seawater contamination and a taste problem.",
    ),
    Parameter(
        key="sulphate", label="Sulphate", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=200, permissible_high=400,
        bis_ref="IS 10500:2012, acceptable 200, permissible 400 mg/L",
        who_ref="WHO 2017: 250 mg/L (health-based, laxative effect)", health_based=True,
        note="Above the permissible limit sulphate causes diarrhoea in new users.",
    ),
    Parameter(
        key="nitrate", label="Nitrate (as NO3)", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=45, permissible_high=None,
        bis_ref="IS 10500:2012, acceptable 45 mg/L, no relaxation",
        who_ref="WHO 2017: 50 mg/L as NO3 (11 mg/L as N)", health_based=True,
        note="Fertiliser and sewage origin; causes blue-baby syndrome in infants.",
    ),
    Parameter(
        key="fluoride", label="Fluoride", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=1.0, permissible_high=1.5,
        bis_ref="IS 10500:2012, acceptable 1.0, permissible 1.5 mg/L",
        who_ref="WHO 2017: 1.5 mg/L", health_based=True,
        note="Above 1.5 mg/L causes dental and skeletal fluorosis.",
    ),
    Parameter(
        key="iron", label="Iron", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=0.3, permissible_high=None,
        bis_ref="IS 10500:2012, acceptable 0.3 mg/L, no relaxation",
        who_ref="WHO 2017: 0.3 mg/L (aesthetic)", health_based=False,
        note="Stains clothes and taps, gives a metallic taste, promotes iron bacteria.",
    ),
    Parameter(
        key="arsenic", label="Arsenic", unit="mg/L",
        direction="max", acceptable_low=None, acceptable_high=0.01, permissible_high=0.05,
        bis_ref="IS 10500:2012, acceptable 0.01, permissible 0.05 mg/L",
        who_ref="WHO 2017: 0.01 mg/L (provisional guideline value)", health_based=True,
        note="Carcinogenic; long-term exposure causes skin lesions and cancers.",
    ),
    Parameter(
        key="coliform", label="Total coliform", unit="CFU/100 mL",
        direction="max", acceptable_low=None, acceptable_high=0, permissible_high=None,
        bis_ref="IS 10500:2012, shall not be detectable in 100 mL",
        who_ref="WHO 2017: 0 E. coli or thermotolerant coliforms in 100 mL", health_based=True,
        note="Any faecal indicator means the water may carry cholera, typhoid or dysentery.",
    ),
]

PARAM_BY_KEY: Dict[str, Parameter] = {p.key: p for p in PARAMETERS}
PARAM_KEYS: List[str] = [p.key for p in PARAMETERS]


def band_map(values: Dict[str, float]) -> Dict[str, str]:
    return {k: PARAM_BY_KEY[k].band(float(values[k])) for k in PARAM_KEYS if k in values}


def label_from_values(values: Dict[str, float]) -> int:
    """1 = unsafe, 0 = safe, from the published-threshold rule."""
    return 1 if any(b == "fail" for b in band_map(values).values()) else 0


def parameter_severity(key: str, value: float) -> float:
    """Severity contribution of one parameter on a 0-1 scale.

    A marginal breach contributes 0.2-0.4; a breach of a permissible limit starts
    at 0.45 and grows with the logarithm of how far past the limit the value sits,
    so 2x the limit is worse than 1.2x but 20x does not dwarf everything else.
    Coliform is scored on the count because a single organism already fails.
    """
    p = PARAM_BY_KEY[key]
    v = float(value)
    if key == "coliform":
        if v < 1:
            return 0.0
        if v >= 100:
            return 1.0
        if v >= 10:
            return 0.8
        return 0.6

    band = p.band(v)
    if band == "pass":
        return 0.0

    if p.direction == "range":
        lo, hi = p.acceptable_low or 0.0, p.acceptable_high or 0.0
        span = max(hi - lo, 1e-9)
        over = (lo - v) if v < lo else (v - hi)
        frac = min(over / (span / 2), 1.0)
        return 0.2 + 0.4 * frac

    if band == "marginal":
        frac = 1.0 if not p.permissible_high else (v - p.acceptable_high) / max(
            p.permissible_high - p.acceptable_high, 1e-9
        )
        return 0.2 + 0.2 * min(max(frac, 0.0), 1.0)

    ref = p.permissible_high or p.acceptable_high or 1.0
    ratio = max(v / ref, 1.0)
    return 0.45 + 0.4 * min(1.0, math.log10(ratio) / 1.4)


def severity_by_param(values: Dict[str, float]) -> Dict[str, float]:
    return {k: parameter_severity(k, float(values[k])) for k in PARAM_KEYS if k in values}


def severity_score(values: Dict[str, float]) -> float:
    """The worst single-parameter severity in the sample (0-1)."""
    scores = severity_by_param(values)
    return max(scores.values()) if scores else 0.0


def closeness(key: str, value: float) -> float:
    """How close a passing value sits to its limit (0 = at the limit)."""
    p = PARAM_BY_KEY[key]
    if p.direction == "range":
        lo, hi = p.acceptable_low or 0.0, p.acceptable_high or 0.0
        span = max(hi - lo, 1e-9)
        return min(abs(value - lo), abs(value - hi)) / span
    if not p.acceptable_high:
        return 0.0
    return max(0.0, (p.acceptable_high - value) / p.acceptable_high)


def primary_driver(values: Dict[str, float]) -> Dict[str, str] | None:
    """The one parameter that most explains this sample's result."""
    scores = severity_by_param(values)
    worst = max(scores.values()) if scores else 0.0
    if worst > 0:
        key = max(scores, key=lambda k: scores[k])
    else:
        # Nothing is failing: report the passing parameter closest to its limit.
        # Coliform has a zero limit, so it is only meaningful when it is non-zero.
        candidates = [k for k in scores if PARAM_BY_KEY[k].acceptable_high] or list(scores)
        key = min(candidates, key=lambda k: closeness(k, float(values[k])))
    p = PARAM_BY_KEY[key]
    return {"key": key, "label": p.label}


def thresholds_payload() -> List[dict]:
    out = []
    for p in PARAMETERS:
        row = asdict(p)
        row["limit_text"] = p.limit_text()
        out.append(row)
    return out
