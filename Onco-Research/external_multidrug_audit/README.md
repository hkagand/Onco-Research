# External four-compound panel feasibility

Run from the repository root, with a fresh output directory.

```sh
Rscript inventory_gcsi_compounds.R /path/to/gCSI2.rds /tmp/gcsi_compounds.csv
python3 audit_external_multidrug.py /path/to/CTRPv2 /path/to/CCLE_NP24.2009_Drug_data_2015.02.24.csv /tmp/gcsi_compounds.csv /path/to/gCSI2.rds fresh_audit
```

CTRP counts are local screen IDs with finite measured responses. CCLE rows
and gCSI experiment counts retain their source units. Blank CSV cells mean
not assessed or not applicable. The two-drug overlap is before RNA-seq
matching and donor exclusion. The pilot window is 0.002–0.010 µM. It would
require new GDSC2 labels and model fitting. No external predictions or
performance metrics were generated from this coverage audit.
