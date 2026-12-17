"""Approximate power for a one-SD treatment-by-score risk-difference slope."""
import argparse
import json
from math import ceil, sqrt
from pathlib import Path
from statistics import NormalDist

ALPHA = 0.05
TARGETS = (0.80, 0.90)
SLOPES = (0.05, 0.075, 0.10, 0.15, 0.20)
COMPLETE_FRACTION = 0.90
NORMAL = NormalDist()
CRITICAL = NORMAL.inv_cdf(1 - ALPHA / 2)


def power(noncentrality):
    return NORMAL.cdf(noncentrality - CRITICAL) + NORMAL.cdf(-noncentrality - CRITICAL)


def target_noncentrality(probability):
    low, high = 0.0, 10.0
    for _ in range(60):
        midpoint = (low + high) / 2
        if power(midpoint) < probability:
            low = midpoint
        else:
            high = midpoint
    return high


def plan(filename):
    arms = json.loads(filename.read_text())["arms"]
    p_b, p_c = (arms[arm]["rate"] for arm in ("B", "C"))
    n_b, n_c = (arms[arm]["n"] for arm in ("B", "C"))
    variance_b, variance_c = (p * (1 - p) for p in (p_b, p_c))
    existing_se = sqrt(variance_b / n_b + variance_c / n_c)
    balanced_variance = 2 * (variance_b + variance_c)
    rows = []
    for slope in SLOPES:
        row = dict(risk_difference_slope=slope, current_power=power(slope / existing_se))
        for probability in TARGETS:
            required = balanced_variance * (target_noncentrality(probability) / slope) ** 2
            # Round up to an even number for equal allocation.
            complete = 2 * ceil(required / 2)
            suffix = str(round(probability * 100))
            row["evaluable_n_" + suffix] = complete
            row["recruit_n_" + suffix] = 2 * ceil(complete / (2 * COMPLETE_FRACTION))
        rows.append(row)
    return dict(contrast="B versus C", alpha_two_sided=ALPHA,
                evaluable_fraction=COMPLETE_FRACTION, pcr_rates=dict(B=p_b, C=p_c),
                current_n=n_b + n_c, current_standard_error=existing_se,
                detectable_slope={str(p): target_noncentrality(p) * existing_se for p in TARGETS},
                scenarios=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm_audit", type=Path)
    print(json.dumps(plan(parser.parse_args().arm_audit), indent=2))
