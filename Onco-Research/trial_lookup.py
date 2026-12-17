"""Read-only public registry search. Only disease and biomarker vocabulary leaves the device."""
import json
import re
from urllib.parse import urlencode
from urllib.request import Request,urlopen

DISEASES={"lung":"non-small cell lung cancer","melanoma":"melanoma","crc":"colorectal cancer","breast":"breast cancer","brain":"glioma","prostate":"prostate cancer","ovary":"ovarian cancer","pancreas":"pancreatic cancer","renal":"renal cell carcinoma"}
VARIANTS={"ex19":"EGFR exon 19 deletion","l858r":"EGFR L858R","v600e":"BRAF V600E","v600k":"BRAF V600K","unknown":"","other":""}

def lookup(disease,variant):
    if disease not in DISEASES or variant not in VARIANTS:
        raise ValueError("Desteklenen arama terimlerini seçin.")
    query={"query.cond":DISEASES[disease],"pageSize":5,"format":"json","filter.advanced":"AREA[StudyType]INTERVENTIONAL"}
    if VARIANTS[variant]:query["query.term"]=VARIANTS[variant]
    req=Request("https://clinicaltrials.gov/api/v2/studies?"+urlencode(query),headers={"Accept":"application/json"})
    with urlopen(req,timeout=8) as response:data=json.load(response)
    results=[]
    for row in data["studies"]:
        p=row["protocolSection"]["identificationModule"]
        if re.fullmatch(r"NCT\d{8}",p["nctId"]):
            results.append({"id":p["nctId"],"title":p["briefTitle"]})
    return results
