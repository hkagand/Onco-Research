"""Plan donor accrual for estimating both class-specific recalls."""
import argparse
import math
from pathlib import Path
from statistics import NormalDist

from scipy.stats import binom

from common_auc import write

Z = NormalDist().inv_cdf(.975)


def count_for_precision(half_width):
    # The largest Wilson half-width occurs at an observed recall of 0.5.
    return math.ceil(Z**2 * (1 / (4 * half_width**2) - 1))


def chance_of_two_classes(n, target, prevalence):
    return binom.sf(target - 1, n, prevalence) - binom.sf(n - target, n, prevalence)


def required_total(target, prevalence):
    lower, upper = 2 * target - 1, 2 * target
    while chance_of_two_classes(upper, target, prevalence) < .90:
        upper *= 2
    while upper - lower > 1:
        midpoint = (upper + lower) // 2
        if chance_of_two_classes(midpoint, target, prevalence) >= .90:
            upper = midpoint
        else:
            lower = midpoint
    return upper


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    rows = []
    for half_width in (.10, .075, .05):
        target = count_for_precision(half_width)
        for prevalence in (.50, .25, .10, .05):
            total = required_total(target, prevalence)
            rows.append(dict(wilson_half_width=half_width, donors_per_class=target,
                             assumed_smaller_class_fraction=prevalence,
                             eligible_donors_needed=total,
                             probability_both_targets=chance_of_two_classes(total, target, prevalence)))
    write(args.output, rows, list(rows[0]))


if __name__ == "__main__":
    main()
