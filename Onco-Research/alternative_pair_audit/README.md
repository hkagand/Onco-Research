# GDSC2–CTRPv2 paired compound coverage

Replay from the repository root:

```sh
python3 audit_alternative_drug_pairs.py GDSC2_fitted_dose_response_27Oct23.xlsx CTRPv2 Model.csv expression.csv fresh_audit
```

Compound names must match after normalization and map to exactly one
compound ID per screen. This is a conservative text match and still
requires compound identity verification for shortlisted experiments.
GDSC2 coverage uses fitted concentration endpoints, without checking
raw wells. CTRPv2 coverage uses finite measured responses and requires
bracketing 0.002–0.010 µM with at least two measured doses inside. Coverage
requires both drugs on the same mapped line and a known donor and expression
profile. Candidate external donors exclude all donors in the candidate
GDSC2 endpoint intersection. This comparison does not exclude every donor
from historical projects, because the intended use here is selection for a
new drug comparison in the existing assays. This is exploratory coverage,
not a count for the frozen prospective paclitaxel/SN-38 protocol.

The shortlist uses 100 training endpoint donors as a practical prioritization
rule and 186 candidate external donors as an arithmetic floor for two
classes of 93 each. The rule is not a statistical power calculation. Passing
it does not establish raw GDSC2 dose coverage or response class counts.
Neither response magnitudes nor model scores were used for prioritization.
