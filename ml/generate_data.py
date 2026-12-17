"""Generate a synthetic (simulated) drinking-water quality training set.

WHY SYNTHETIC
-------------
JalDrishti's ML model is trained on a *simulated* dataset. No real household
survey or laboratory dataset is used, bundled or claimed anywhere. The simulator
is built so that each sample looks like water from a recognisable Indian source
type, with the correlations a field chemist would expect (salinity drives TDS,
chloride and hardness together; arsenic travels with iron in alluvial aquifers;
nitrate in surface water comes with faecal coliform).

WHAT MAKES THE LABELS DEFENSIBLE
--------------------------------
Labels are not invented. Every sample is scored against the published
BIS IS 10500:2012 / WHO 2017 limits in ml/thresholds.py: a sample is UNSAFE if
any parameter is beyond its permissible limit, or if any coliform is detected.
So the model learns a decision surface that is traceable to the standards, not to
an annotator's opinion.

Run:  python ml/generate_data.py --rows 6000 --seed 42
Out:  data/water_quality_synthetic.csv
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from thresholds import PARAM_KEYS, label_from_values  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


# Each profile is a mean vector plus a relative dispersion. Values are drawn from
# a normal (or log-normal for the strongly skewed parameters) around the mean.
PROFILES = {
    "municipal_treated": {
        "weight": 0.30,
        "desc": "Piped municipal supply after coagulation, filtration and chlorination",
        "values": {
            "ph": (7.2, 0.28), "turbidity": (0.45, 0.45), "tds": (270, 110),
            "hardness": (150, 65), "chloride": (42, 26), "sulphate": (28, 18),
            "nitrate": (7, 4), "fluoride": (0.38, 0.18), "iron": (0.05, 0.03),
            "arsenic": (0.0015, 0.0010), "coliform": (0.06, 3.0),
        },
    },
    "groundwater_safe": {
        "weight": 0.20,
        "desc": "Handpump or borewell in a geologically safe block",
        "values": {
            "ph": (7.35, 0.35), "turbidity": (0.75, 0.65), "tds": (470, 170),
            "hardness": (265, 120), "chloride": (88, 55), "sulphate": (48, 32),
            "nitrate": (17, 12), "fluoride": (0.66, 0.30), "iron": (0.12, 0.07),
            "arsenic": (0.0035, 0.0022), "coliform": (0.18, 6.0),
        },
    },
    "arsenic_belt": {
        "weight": 0.10,
        "desc": "Alluvial aquifer in an arsenic-affected block (Ganga-Brahmaputra plain)",
        "values": {
            "ph": (7.6, 0.30), "turbidity": (1.1, 0.9), "tds": (410, 150),
            "hardness": (230, 95), "chloride": (65, 40), "sulphate": (26, 18),
            "nitrate": (12, 9), "fluoride": (0.62, 0.3), "iron": (1.20, 0.65),
            "arsenic": (0.038, 0.026), "coliform": (0.25, 8.0),
        },
    },
    "fluoride_belt": {
        "weight": 0.08,
        "desc": "Hard-rock aquifer with fluoride-bearing minerals (Deccan and granite belts)",
        "values": {
            "ph": (7.8, 0.35), "turbidity": (1.0, 0.8), "tds": (760, 260),
            "hardness": (330, 140), "chloride": (150, 85), "sulphate": (95, 60),
            "nitrate": (26, 20), "fluoride": (2.05, 0.85), "iron": (0.2, 0.12),
            "arsenic": (0.004, 0.003), "coliform": (0.15, 5.0),
        },
    },
    "saline_coastal": {
        "weight": 0.08,
        "desc": "Coastal or inland-salinity aquifer with seawater ingress",
        "values": {
            "ph": (7.75, 0.35), "turbidity": (1.4, 1.1), "tds": (2150, 780),
            "hardness": (520, 200), "chloride": (890, 380), "sulphate": (225, 110),
            "nitrate": (18, 13), "fluoride": (0.9, 0.4), "iron": (0.3, 0.18),
            "arsenic": (0.005, 0.004), "coliform": (0.22, 8.0),
        },
    },
    "agricultural_nitrate": {
        "weight": 0.11,
        "desc": "Shallow open well in an intensively fertilised agricultural belt",
        "values": {
            "ph": (7.3, 0.35), "turbidity": (3.2, 2.5), "tds": (600, 220),
            "hardness": (270, 110), "chloride": (118, 70), "sulphate": (70, 45),
            "nitrate": (58, 30), "fluoride": (0.6, 0.3), "iron": (0.28, 0.16),
            "arsenic": (0.005, 0.004), "coliform": (0.55, 45.0),
        },
    },
    "industrial_borewell": {
        "weight": 0.08,
        "desc": "Borewell beside an industrial estate; mixed effluent and geogenic load",
        "values": {
            "ph": (6.55, 0.55), "turbidity": (2.4, 2.0), "tds": (1320, 480),
            "hardness": (640, 240), "chloride": (520, 250), "sulphate": (395, 170),
            "nitrate": (38, 26), "fluoride": (1.15, 0.55), "iron": (1.4, 0.75),
            "arsenic": (0.019, 0.014), "coliform": (0.40, 25.0),
        },
    },
    "surface_pond": {
        "weight": 0.05,
        "desc": "Unprotected pond or river edge used for drinking and bathing",
        "values": {
            "ph": (7.45, 0.45), "turbidity": (13.0, 8.0), "tds": (360, 150),
            "hardness": (190, 85), "chloride": (75, 50), "sulphate": (42, 30),
            "nitrate": (24, 20), "fluoride": (0.5, 0.3), "iron": (0.5, 0.3),
            "arsenic": (0.006, 0.005), "coliform": (0.95, 170.0),
        },
    },
}

# Physical floors: a laboratory cannot report a negative concentration.
FLOORS = {
    "ph": 5.2, "turbidity": 0.02, "tds": 15.0, "hardness": 4.0, "chloride": 1.0,
    "sulphate": 0.5, "nitrate": 0.1, "fluoride": 0.01, "iron": 0.005,
    "arsenic": 0.0001, "coliform": 0.0,
}

LOG_NORMAL = {"turbidity", "iron", "arsenic", "coliform", "chloride"}


def draw(rng: np.random.Generator, mean: float, sd: float, key: str) -> float:
    if key in LOG_NORMAL:
        # Work in log space so the long right tail of these parameters is realistic
        # while the typical value stays near the profile mean.
        if mean <= 0:
            return 0.0
        sigma = max(sd / max(mean, 1e-9), 0.05)
        value = float(rng.lognormal(mean=np.log(max(mean, 1e-9)), sigma=0.38 * sigma + 0.06))
    else:
        value = float(rng.normal(mean, sd))
    return max(value, FLOORS[key])


def boundary_distance(row: dict) -> float:
    """How close (as a fraction) the sample's nearest parameter is to a limit."""
    from thresholds import PARAM_BY_KEY  # local import keeps the module tidy
    best = 9.9
    for key, value in row.items():
        p = PARAM_BY_KEY.get(key)
        if p is None or not isinstance(value, (int, float)):
            continue
        if p.direction == "range":
            lo, hi = p.acceptable_low or 0.0, p.acceptable_high or 0.0
            span = max(hi - lo, 1e-9)
            d = min(abs(value - lo), abs(value - hi)) / span if lo <= value <= hi else 0.0
            best = min(best, d)
            continue
        ref = p.permissible_high or p.acceptable_high or 0.0
        if ref <= 0:
            if value >= 1:
                best = min(best, 0.0)
            continue
        best = min(best, abs(value - ref) / ref)
    return best


def generate(rows: int, seed: int, boundary_noise: float = 0.05) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    names = list(PROFILES)
    weights = np.array([PROFILES[n]["weight"] for n in names], dtype=float)
    weights = weights / weights.sum()
    pick = rng.choice(len(names), size=rows, p=weights)

    records = []
    for idx in pick:
        name = names[idx]
        profile = PROFILES[name]["values"]
        row = {"source_profile": name}
        for key in PARAM_KEYS:
            mean, sd = profile[key]
            if key == "coliform":
                # Zero-inflated count: most samples of a clean supply test 0, a
                # contaminated source tests positive with counts in the tens.
                p_hit, pos_mean = mean, sd
                if rng.random() < p_hit:
                    row[key] = float(max(1, int(rng.gamma(1.1, pos_mean / 1.1))))
                else:
                    row[key] = 0.0
                continue
            row[key] = draw(rng, mean, sd, key)
        # Round measured values the way a lab report would.
        row["ph"] = round(row["ph"], 2)
        row["turbidity"] = round(row["turbidity"], 2)
        row["tds"] = round(row["tds"], 1)
        row["hardness"] = round(row["hardness"], 1)
        row["chloride"] = round(row["chloride"], 1)
        row["sulphate"] = round(row["sulphate"], 1)
        row["nitrate"] = round(row["nitrate"], 1)
        row["fluoride"] = round(row["fluoride"], 3)
        row["iron"] = round(row["iron"], 3)
        row["arsenic"] = round(row["arsenic"], 4)
        records.append(row)

    df = pd.DataFrame(records)
    labels = []
    flipped = 0
    for r in df.to_dict("records"):
        y = label_from_values(r)
        # Simulated lab disagreement: close to a limit, two accredited labs can
        # honestly report different verdicts. We flip a fraction of those labels
        # so the model is not trained on a perfectly separable toy problem.
        if boundary_noise > 0 and boundary_distance(r) <= 0.12 and rng.random() < boundary_noise:
            y = 1 - y
            flipped += 1
        labels.append(y)
    df["unsafe"] = labels
    df.attrs["flipped"] = flipped
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=6000)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default=str(ROOT / "data" / "water_quality_synthetic.csv"))
    args = ap.parse_args()

    df = generate(args.rows, args.seed)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.out, index=False)

    rate = df["unsafe"].mean()
    print(f"wrote {len(df)} rows -> {args.out}")
    print(f"unsafe rate: {rate:.1%}")
    print(f"labels flipped for boundary ambiguity: {df.attrs.get('flipped', 0)}")
    print(df.groupby('source_profile')['unsafe'].agg(['count', 'mean']).round(3))


if __name__ == "__main__":
    main()
