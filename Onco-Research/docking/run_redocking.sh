#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 5 ]; then
  echo "Usage: bash docking/run_redocking.sh 6WVR.cif TA1.cif /path/to/vina /path/to/venv/bin/python output_dir" >&2
  exit 2
fi
structure="$1"
ccd="$2"
vina="$3"
python="$4"
output="$5"
scripts="$(cd "$(dirname "$0")" && pwd)"
mkdir "$output"
"$python" "$scripts/prepare_6wvr.py" "$structure" "$ccd" "$output/initial"
"$python" "$scripts/prepare_6wvr.py" "$structure" "$ccd" "$output/alternative" --conformer-seed 1772
"$(dirname "$python")/mk_prepare_receptor.py" --read_pdb "$output/initial/receptor.pdb" \
  -o "$output/initial/receptor" -p -x > "$output/receptor.log" 2>&1
run_search() {
  local phase="$1" prepared="$2" exhaustiveness="$3" max_evals="$4"
  for seed in 144 391 703; do
    "$vina" --receptor "$output/initial/receptor.pdbqt" --ligand "$prepared/ligand.pdbqt" \
      --config "$prepared/box.txt" --seed "$seed" --exhaustiveness "$exhaustiveness" \
      --max_evals "$max_evals" --num_modes 9 --energy_range 5 --cpu 2 \
      --out "$prepared/${phase}_$seed.pdbqt" > "$prepared/${phase}_$seed.log" 2>&1
  done
  "$python" "$scripts/evaluate_poses.py" "$prepared" "$output/${phase}_eval" \
    "$prepared/${phase}_144.pdbqt" "$prepared/${phase}_391.pdbqt" "$prepared/${phase}_703.pdbqt"
}
run_search bounded "$output/initial" 12 8000
run_search expanded "$output/initial" 16 40000
run_search alternative "$output/alternative" 16 120000
