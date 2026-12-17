"""PubChem compound identity and descriptor snapshots used by Onco."""
from functools import lru_cache
import json
from pathlib import Path
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
FIELDS = "Title,MolecularWeight,MolecularFormula,XLogP,TPSA"
BASE = "https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/cid/"


@lru_cache(maxsize=1)
def catalog():
    with (ROOT / "compounds/catalog.json").open() as source:
        return {row["key"]: row for row in json.load(source)}


def snapshot(keys, live=False):
    stored = catalog()
    if not isinstance(keys, list) or not 1 <= len(keys) <= 3 or (
        any(not isinstance(key, str) or key not in stored for key in keys)
    ) or len(set(keys)) != len(keys):
        raise ValueError("Katalogdan bir ila üç farklı bileşik seçin.")
    fresh = {}
    if live:
        ids = ",".join(str(stored[key]["CID"]) for key in keys)
        try:
            with urlopen(f"{BASE}{ids}/property/{FIELDS}/JSON", timeout=5) as response:
                fresh = {row["CID"]: row for row in json.load(response)["PropertyTable"]["Properties"]}
        except (OSError, ValueError, KeyError):
            pass
    return [dict(stored[key], **fresh.get(stored[key]["CID"], {}),
                 origin="PubChem canlı" if stored[key]["CID"] in fresh else "PubChem kayıtlı")
            for key in keys]


def citation(row):
    return f"https://pubchem.ncbi.nlm.nih.gov/compound/{row['CID']}"
