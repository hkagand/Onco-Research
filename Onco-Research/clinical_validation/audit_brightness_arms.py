"""Describe observed pCR by randomized assignment in the GEO RNA-seq subset."""
import argparse
from collections import Counter
import hashlib
import json
from math import hypot, sqrt
from pathlib import Path
from statistics import NormalDist

from audit_gse163882 import load_sample_metadata


def wilson(events, n):
    z = NormalDist().inv_cdf(0.975)
    p = events / n
    denominator = 1 + z**2 / n
    center = (p + z**2 / (2 * n)) / denominator
    radius = z * sqrt(p * (1 - p) / n + z**2 / (4 * n**2)) / denominator
    return [center - radius, center + radius]


def audit(path):
    ids, fields = load_sample_metadata(path)
    assignments = fields["planned_arm_code"]
    outcomes = fields["pathologic_complete_response"]
    if set(assignments) != {"A", "B", "C"} or not set(outcomes) <= {"pCR", "RD"}:
        raise ValueError("Unexpected randomized assignment or response label")
    counts = Counter(zip(assignments, outcomes, strict=True))
    summaries = {}
    for arm in sorted(set(assignments)):
        events, residual = counts[arm, "pCR"], counts[arm, "RD"]
        n = events + residual
        summaries[arm] = dict(n=n, pcr=events, residual=residual, rate=events / n,
                              wilson_95pct=wilson(events, n))
    differences = {}
    for first, second in (("A", "C"), ("B", "C"), ("A", "B")):
        a, b = summaries[first], summaries[second]
        pa, pb = a["rate"], b["rate"]
        alo, ahi = a["wilson_95pct"]
        blo, bhi = b["wilson_95pct"]
        differences[f"{first}-{second}"] = dict(
            difference=pa - pb,
            newcombe_95pct=[pa - pb - hypot(pa - alo, bhi - pb),
                            pa - pb + hypot(ahi - pa, pb - blo)])
    return dict(accession="GSE164458", n=len(ids), arms=summaries,
                descriptive_unadjusted_contrasts=differences,
                source_sha256=hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("series_matrix", type=Path)
    print(json.dumps(audit(parser.parse_args().series_matrix), indent=2))
