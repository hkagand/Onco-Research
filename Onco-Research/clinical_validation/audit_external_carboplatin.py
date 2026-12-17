"""Audit public CALGB sample fields and approximate independent-study capacity."""
import argparse
import hashlib
import json
from math import sqrt
from pathlib import Path

from audit_gse163882 import load_sample_metadata
from plan_brightness_interaction import plan, power, target_noncentrality


def audit(calgb_files, arms):
    public = []
    accessions = set()
    for filename in calgb_files:
        ids, fields = load_sample_metadata(filename)
        samples = set(fields["!Sample_geo_accession"])
        if len(samples) != len(ids) or accessions & samples:
            raise ValueError("Repeated GEO sample accession across CALGB platform files")
        accessions.update(samples)
        public.append(dict(file=filename.name, samples=len(ids),
                           characteristics=sorted(key for key in fields if not key.startswith("!")),
                           sha256=hashlib.sha256(filename.read_bytes()).hexdigest()))
    design = plan(arms)
    rates = design["pcr_rates"]
    variance = 2 * sum(value * (1 - value) for value in rates.values())
    # Published RNA-seq analysis populations, Felsheim et al., DOI 10.1200/OA-26-00101.
    published_counts = {"CALGB_40603": 351, "GeparSixto": 262}
    scenarios = {}
    for key, n in {**published_counts, "both_optimistic_ceiling": sum(published_counts.values())}.items():
        se = sqrt(variance / n)
        scenarios[key] = dict(published_n=n, approximate_power_for_10pp=power(0.10 / se),
                              detectable_slope_at_80pct_power=target_noncentrality(0.8) * se)
    return dict(calgb_public_geo_samples=len(accessions), public_platform_files=public,
                published_counts_source="10.1200/OA-26-00101",
                idealized_capacity=scenarios)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm_audit", type=Path)
    parser.add_argument("calgb_platform_files", nargs="+", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.calgb_platform_files, args.arm_audit), indent=2))
