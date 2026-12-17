# GDSC1 external validation feasibility

Source: official [GDSC1 8.5 fitted workbook](https://cog.sanger.ac.uk/cancerrxgene/GDSC_release8.5/GDSC1_fitted_dose_response_27Oct23.xlsx).
Use the existing DepMap 24Q2 expression and Model.csv files. Run from repo root:

```sh
python3 audit_gdsc1_candidate.py GDSC1_fitted_dose_response_27Oct23.xlsx Model.csv expression.csv fresh_audit two_drug_external/training.csv two_drug_external/cohort.csv prism_two_drug_test/cohort.csv
```

Counts are upper bounds. Fitted workbook endpoints cannot establish the
number of measured concentrations inside the target interval, compatible
experimental series, or the number of donors in each response class.
