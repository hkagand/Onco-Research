#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 4 ]; then
  echo "Usage: bash docking/run_controlled.sh redocking_output /path/to/vina /path/to/python new_output" >&2
  exit 2
fi
previous="$1"
vina="$2"
python="$3"
output="$4"
scripts="$(cd "$(dirname "$0")" && pwd)"
mkdir "$output"
mkdir "$output/alternative" "$output/vinardo"
cp "$previous/alternative/"{ligand.pdbqt,preparation.json,reference.sdf} "$output/alternative/"
for seed in 144 391 703; do
  for method in vina vinardo; do
    prepared="$previous/alternative"
    destination="$output/alternative/matched_$seed"
    if [ "$method" = vinardo ]; then
      prepared="$previous/initial"
      destination="$output/vinardo/vinardo_$seed"
    fi
    "$vina" --receptor "$previous/initial/receptor.pdbqt" --ligand "$prepared/ligand.pdbqt" \
      --config "$prepared/box.txt" --seed "$seed" --exhaustiveness 16 --max_evals 40000 \
      --num_modes 9 --energy_range 5 --cpu 2 --scoring "$method" --out "$destination.pdbqt" \
      > "$destination.log" 2>&1
  done
done
"$python" "$scripts/evaluate_poses.py" "$output/alternative" "$output/matched_eval" \
  "$output/alternative/matched_144.pdbqt" "$output/alternative/matched_391.pdbqt" \
  "$output/alternative/matched_703.pdbqt"
"$python" "$scripts/rescore_fixed.py" "$vina" "$previous/initial" "$output/alternative" \
  "$previous/expanded_eval/poses.csv" "$output/matched_eval/poses.csv" "$output/fixed"
"$python" "$scripts/evaluate_poses.py" "$previous/initial" "$output/vinardo_eval" \
  "$output/vinardo/vinardo_144.pdbqt" "$output/vinardo/vinardo_391.pdbqt" \
  "$output/vinardo/vinardo_703.pdbqt" --scoring vinardo
