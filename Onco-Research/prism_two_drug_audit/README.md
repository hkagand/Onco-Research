# PRISM 19Q4 v4 transfer protocol

The primary cohort uses HTS002 paired AUCs and donor IDs absent from the GDSC2
training cohort and prior paired CTRPv2 cohort. The 191 lines with previous
CTRPv2 donors are outside the primary analysis. Both compounds must have
verified STR, expression, endpoints bracketing 0.002–0.010 µM and at least two
measured doses inside the interval. The analysis uses the frozen GDSC2 models.
The CTRPv2 offsets are carried over unchanged as a separate transfer check.
Primary discrimination is AUROC for the predicted paclitaxel minus SN-38 AUC
contrast. Supporting metrics are zero-threshold balanced accuracy and the two
class recalls, with paired donor bootstrap intervals. No PRISM model fitting,
offset fitting, or threshold selection is part of the protocol. The analysis
is exploratory given the small new-donor cohort.

`sources.csv` records Figshare v4 download URLs and verified file checksums.
To reproduce the audit, save official release metadata as `release.json` and
each file to its numeric Figshare file ID in the download directory. Then run
`python audit_prism_two_drug.py downloads Model.csv expression.csv two_drug_external fresh_audit`.

The new-donor result has only one paclitaxel-lower line. AUROC and percentile
intervals are descriptive and cannot establish model superiority. To replay:

```sh
python run_prism_two_drug_transfer.py prism_two_drug_audit expression.csv two_drug_external/frozen_models.joblib two_drug_calibration/parameters.csv fresh_prism_test
```
