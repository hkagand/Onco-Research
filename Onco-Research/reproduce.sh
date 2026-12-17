#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 1 ]; then
  echo "Usage: bash reproduce.sh /path/to/Downloads" >&2
  exit 2
fi
data_dir="$(cd "$1" && pwd)"
project_dir="$(cd "$(dirname "$0")" && pwd)"
cd "$project_dir"
out="$(mktemp -d "$project_dir/reproduction.XXXXXXXX")"
gdsc="$data_dir/GDSC2_fitted_dose_response_27Oct23.xlsx"
gdsc_raw="$data_dir/GDSC2_public_raw_data_27Oct23/GDSC2_public_raw_data_27Oct23.csv"
ctrp="$data_dir/CTRPv2"
metadata="$data_dir/Model.csv"
expression="$data_dir/OmicsExpressionProteinCodingGenesTPMLogp1.csv"
python3 prepare_paclitaxel.py "$gdsc" "$metadata" "$expression" "$out/prepared"
for endpoint in AUC LN_IC50; do
  ONCO_RESPONSE="$endpoint" Rscript train.R "$out/prepared/response.csv" "$out/prepared/expression.csv" \
    "$out/prepared/model_mapping.csv" 1080 "$out/initial_$endpoint"
  Rscript evaluate.R "$out/initial_$endpoint"
done
Rscript validate_auc.R "$out/prepared/response.csv" "$out/prepared/expression.csv" \
  "$out/prepared/model_mapping.csv" "$out/validation"
Rscript freeze_ridge.R "$out/prepared/response.csv" "$out/prepared/expression.csv" \
  "$out/prepared/model_mapping.csv" "$out/validation/tuning.csv" "$out/frozen_ridge.rds"
python3 prepare_ctrp.py "$ctrp" "$metadata" "$expression" "$out/ctrp_prepared"
Rscript evaluate_ctrp.R "$out/frozen_ridge.rds" "$out/ctrp_prepared/ctrp_auc.csv" \
  "$out/ctrp_prepared/ctrp_expression.csv" "$out/external_test"
cp "$out/ctrp_prepared/ctrp_match_audit.csv" "$out/external_test/"
python3 common_auc.py "$gdsc_raw" "$ctrp/v20.data.per_cpd_avg.txt" "$metadata" \
  "$out/initial_AUC/split.csv" "$out/external_test/ctrp_match_audit.csv" \
  "$out/external_test/ctrp_predictions.csv" "$out/common_auc_curves"
Rscript -e 'a <- commandArgs(TRUE); writeLines(readRDS(a[1])$genes, a[2])' \
  "$out/frozen_ridge.rds" "$out/selected_genes.txt"
python3 select_frozen_expression.py "$expression" "$out/selected_genes.txt" "$out/expression.csv"
Rscript evaluate_common_auc.R "$out/common_auc_curves/gdsc_labels.csv" \
  "$out/common_auc_curves/ctrp_labels.csv" "$out/frozen_ridge.rds" "$out/expression.csv" \
  "$metadata" "$out/common_auc_test"
ln -s "$out/initial_AUC" "$out/paclitaxel_auc"
(
  cd "$out"
  python3 "$project_dir/prepare_calibration.py" "$ctrp/v20.data.per_cpd_avg.txt" calibration
  Rscript "$project_dir/calibrate_auc.R" calibration/bridge_labels.csv expression.csv calibration/results
  Rscript "$project_dir/lock_calibrated_model.R" expression.csv frozen_calibrated_auc.rds
  python3 "$project_dir/audit_ccle.py" "$data_dir/CCLE_NP24.2009_Drug_data_2015.02.24.csv" \
    "$metadata" "$expression" third_screen
  if [ -f "$data_dir/gCSI2.rds" ]; then
    Rscript -e 'a <- commandArgs(TRUE); stopifnot(unname(tools::md5sum(a[1])) == "edca97d598105c2e8c45dbafa16f4287")' "$data_dir/gCSI2.rds"
    Rscript "$project_dir/extract_gcsi.R" "$data_dir/gCSI2.rds" gcsi_paclitaxel.csv
    python3 "$project_dir/audit_gcsi.py" gcsi_paclitaxel.csv "$metadata" "$expression" gcsi \
      --dose-to-um 1 --viability-to-fraction .01
    Rscript "$project_dir/predict_auc.R" frozen_calibrated_auc.rds expression.csv gcsi_predictions.csv
    Rscript "$project_dir/evaluate_gcsi.R" gcsi/eligible_labels.csv "$metadata" gcsi_predictions.csv gcsi/evaluation
  fi
)
printf 'Results saved to %s\n' "$out"
