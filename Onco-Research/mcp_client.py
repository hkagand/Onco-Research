"""Run Onco's MCP service in a local child process."""
import json
from pathlib import Path
import subprocess
import sys


def exchange(calls, context, topic):
    requests = [
        {"id": 0, "method": "initialize", "params": {
            "protocolVersion": "2025-11-25", "capabilities": {},
            "clientInfo": {"name": "Onco Research", "version": "1.0"}}},
        {"method": "notifications/initialized"},
    ]
    requests.extend({"id": index, "method": "tools/call", "params": {
        "name": name, "arguments": {"context": context, "topic": topic}}}
        for index, name in enumerate(calls, 1))
    payload = "".join(json.dumps(dict(request, jsonrpc="2.0")) + "\n" for request in requests)
    process = subprocess.run([sys.executable, str(Path(__file__).with_name("onco_mcp.py"))],
                             input=payload, text=True, capture_output=True, check=True, timeout=35)
    return {item["id"]: item for item in map(json.loads, process.stdout.splitlines())}


def run_tools(calls, context, topic):
    responses = exchange(calls, context, topic)
    entries, statuses = [], []
    for index, name in enumerate(calls, 1):
        output = responses.get(index, {}).get("result", {}).get("structuredContent")
        if not output:
            statuses.append(f"{name} aracı tamamlanamadı.")
            continue
        entries.extend(dict(entry, tool=name) for entry in output["entries"])
        if output["status"]:
            statuses.append(output["status"])
    return entries, " ".join(statuses)


def compounds(keys):
    responses = exchange(["compound_structure"], {"compound_keys": keys, "refresh": True}, "RNA")
    output = responses.get(1, {}).get("result", {}).get("structuredContent", {})
    if "compounds" not in output:
        raise ValueError("Katalogdan bir ila üç farklı bileşik seçin.")
    return output["compounds"]


def proteins(gene):
    responses = exchange(["protein_references"], {"gene": gene}, "RNA")
    output = responses.get(1, {}).get("result", {}).get("structuredContent", {})
    if "references" not in output:
        raise ValueError("Katalogdaki bir hedefi seçin.")
    return output["references"]
