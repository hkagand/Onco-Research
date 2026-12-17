"""Catalog of public experimental coordinates shipped with the 3D viewer."""
import json
from pathlib import Path

CATALOG = Path(__file__).resolve().parent / "docking/structures/references.json"

def lookup(gene):
    rows = [row for row in json.loads(CATALOG.read_text()) if row["gene"] == gene]
    if not rows:
        raise ValueError("Katalogda yer alan bir protein seçin.")
    for row in rows:
        row["source"] = "https://www.rcsb.org/structure/" + row["id"]
    return rows
