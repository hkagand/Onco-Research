"""Local stdio MCP endpoint for Onco research tools."""
import json
import sys

from compound_catalog import snapshot
from protein_references import lookup as protein_lookup
from evidence_loop import TOOLS, TOPICS, evidence, literature

VERSION = "2025-11-25"
DESCRIPTIONS = {
    "outcomes": "Availability of patient-level shrinkage, time and toxicity outcomes.",
    "geometry": "Physical measurements derived from the open MR mask.",
    "rna": "Coverage and target expression in the open RNA sample.",
    "depmap": "Compare target expression to recorded DepMap cell-line quartiles.",
    "pharmacogenomics": "Recorded GDSC2/DepMap training and CTRPv2 validation.",
    "binding": "Recorded paclitaxel docking experiment and structural reference.",
    "transport": "Hypothetical advection–diffusion scenarios on the reviewed mask.",
    "cohorts": "Recorded cohort and external model validation.",
    "clinical_outcomes": "Verified arm-level objective response and stable disease from a selected trial.",
    "compound_structure": "Retrieve PubChem identities and physico-chemical descriptors for selected compounds.",
    "compound_transport": "Review the chemistry-linked sensitivity scenarios computed on the current MR mask.",
    "chemistry": "PubChem properties for an allowlisted compound.",
    "literature": "Europe PMC and local articles for an allowlisted topic.",
    "protein_references": "Public experimental protein and drug complexes indexed by target.",
    "molecular_trials": "Registry evidence matched to disease, variant and line.",
}
SCHEMA = {
    "type": "object",
    "properties": {
        "context": {"type": "object"},
        "topic": {"type": "string", "enum": list(TOPICS)},
    },
    "additionalProperties": False,
}


def call(name, arguments):
    context = arguments.get("context", {})
    topic = arguments.get("topic", "RNA")
    if not isinstance(context, dict) or not isinstance(topic, str) or topic not in TOPICS:
        raise ValueError("Invalid tool arguments")
    if name == "protein_references":
        return {"references": protein_lookup(context.get("gene"))}
    if name == "compound_structure":
        compounds = snapshot(context.get("compound_keys"), live=context.get("refresh") is True)
        return {"entries": [], "status": "", "compounds": compounds}
    if name == "literature":
        entries, status = literature(topic)
    else:
        entries = [{"title": title, "text": text, "source": source, "origin": "Proje ölçümü veya kayıt"}
                   for title, text, source in evidence(name, dict(context, chemical_topic=topic))]
        status = ""
    return {"entries": entries, "status": status}


def respond(message):
    if message.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": message.get("id"), "error": {"code": -32600, "message": "Invalid request"}}
    method = message.get("method")
    if "id" not in message:
        return None
    response = {"jsonrpc": "2.0", "id": message["id"]}
    params = message.get("params", {})
    try:
        if method == "initialize":
            result = {"protocolVersion": VERSION, "capabilities": {"tools": {}},
                      "serverInfo": {"name": "Onco Research", "version": "1.0"}}
        elif method == "ping":
            result = {}
        elif method == "tools/list":
            result = {"tools": [{"name": name, "description": DESCRIPTIONS[name], "inputSchema": SCHEMA}
                                for name in [*TOOLS, "protein_references"]]}
        elif method == "tools/call":
            name = params.get("name")
            if name not in TOOLS and name != "protein_references":
                raise ValueError("Unknown tool")
            output = call(name, params.get("arguments", {}))
            result = {"content": [{"type": "text", "text": json.dumps(output, ensure_ascii=False)}],
                      "structuredContent": output}
        else:
            return dict(response, error={"code": -32601, "message": "Method not found"})
    except (AttributeError, KeyError, TypeError, ValueError):
        return dict(response, error={"code": -32602, "message": "Invalid parameters"})
    except OSError:
        result = {"isError": True, "content": [{"type": "text", "text": "Tool source unavailable."}]}
    return dict(response, result=result)


if __name__ == "__main__":
    for line in sys.stdin:
        try:
            reply = respond(json.loads(line))
        except (AttributeError, ValueError):
            reply = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Invalid JSON-RPC message"}}
        if reply is not None:
            print(json.dumps(reply, ensure_ascii=False), flush=True)
