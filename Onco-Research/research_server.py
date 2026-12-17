"""Local tool-selection API. Run with Python 3.9+ from any directory."""
import argparse
import json
import webbrowser
from zipfile import BadZipFile
import evidence_loop
import dicom_import
import mcp_client
import trial_lookup
from segmentation import local_api
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlencode, urlsplit
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
TOOLS = {
    "geometry": "Current MRI and mask volume or size",
    "multi_drug": "Compare multiple drugs using an RNA profile, four-compound cell-line coefficients and source-linked results",
    "cell_lines": "GDSC2 and DepMap paclitaxel expression benchmark and CTRPv2 replication",
    "clinical": "Breast cancer RNA, response probabilities and external calibration",
    "benefit": "Personal treatment choice, dose, treatment recommendation, carboplatin benefit or top drugs",
    "literature": "Find publications on MRI-based breast cancer digital twins",
}


def route(question):
    schemas = [{"type": "function", "function": {"name": name, "description": label,
                "parameters": {"type": "object", "properties": {}, "required": []}}}
               for name, label in TOOLS.items()]
    prompt = ("Route a Turkish or English research question to relevant tools. "
              "For questions about prescribing, dose or selecting drugs include benefit. "
              "Call functions only. If unrelated select no functions.")
    payload = {"stream": False, "tools": schemas,
               "messages": [{"role": "system", "content": prompt}, {"role": "user", "content": question}]}
    message = evidence_loop.ollama_chat(payload, timeout=90)
    return list(dict.fromkeys(c["function"]["name"] for c in message.get("tool_calls", [])
                              if c["function"]["name"] in TOOLS))


def papers(drug=None):
    topics = {"Paclitaxel", "SN-38", "Dactinomycin", "Romidepsin"}
    if drug is not None and (not isinstance(drug, str) or drug not in topics):
        raise ValueError("Unknown drug")
    topic = (f'TITLE_ABS:"{drug}" AND (response OR toxicity)' if drug
             else 'TITLE_ABS:"digital twin" AND TITLE_ABS:"breast cancer" AND (MRI OR magnetic resonance)')
    query = urlencode({"query": topic,
                       "format": "json", "pageSize": 4})
    with urlopen("https://www.ebi.ac.uk/europepmc/webservices/rest/search?" + query, timeout=12) as response:
        rows = json.load(response)["resultList"]["result"]
    return [{"title": r["title"], "pmid": r["pmid"]} for r in rows if str(r.get("pmid", "")).isdigit()]


class Handler(SimpleHTTPRequestHandler):
    def send_head(self):
        if self.headers.get("Host") != self.local_host():
            self.send_error(403)
            return None
        if any(part.startswith(".") for part in unquote(urlsplit(self.path).path).split("/")):
            self.send_error(404)
            return None
        return super().send_head()

    def list_directory(self, path):
        self.send_error(404)
        return None

    def local_host(self):
        return f"127.0.0.1:{self.server.server_port}"

    def reply(self, code, value):
        data = json.dumps(value, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        host = self.local_host()
        if self.headers.get("Host") != host or self.headers.get("Origin") != "http://" + host:
            return self.reply(403, {"error": "Yerel sayfadan açın."})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if self.path == "/api/dicom":
                if not 0 < length <= dicom_import.LIMIT:
                    return self.reply(413, {"error": "DICOM yüklemesi en fazla 512 MiB olabilir."})
                try:
                    volume = dicom_import.convert(self.rfile, length)
                except (ValueError, OSError, RuntimeError, BadZipFile, subprocess.TimeoutExpired) as error:
                    message = str(error) if isinstance(error, (ValueError, RuntimeError)) else "DICOM serisi dönüştürülemedi."
                    return self.reply(422, {"error": message})
                self.send_response(200)
                self.send_header("Content-Type", "application/gzip")
                self.send_header("Content-Length", str(len(volume)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(volume)
                return
            if self.path == "/api/segment/breast":
                try:
                    pre = int(self.headers.get("X-Onco-Pre-Bytes", "0"))
                    post = length - pre
                    if not all(352 <= size <= local_api.LIMIT_PER_FILE for size in (pre, post)):
                        return self.reply(413, {"error": "İki NIfTI dosyası gerekli. Her faz en fazla 160 MiB."})
                    if not local_api.dependencies_available():
                        return self.reply(503, {"error": "Meme modeli bağımlılıklarını kurmak için Onco_Goruntulemeyi_Ac.command ile başlatın."})
                    volume = local_api.run(self.rfile, pre, post)
                except local_api.NoCandidate:
                    self.send_response(204)
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    return
                except ValueError as error:
                    return self.reply(422, {"error": str(error)})
                except subprocess.TimeoutExpired:
                    return self.reply(504, {"error": "Bu MR serisinde model zaman sınırına ulaştı."})
                except RuntimeError as error:
                    return self.reply(503, {"error": str(error)})
                self.send_response(200)
                self.send_header("Content-Type", "application/gzip")
                self.send_header("Content-Length", str(len(volume)))
                self.send_header("X-Onco-Segmentation-Model", local_api.MODEL_ID)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(volume)
                return
            if not 0 < length <= 12000:
                return self.reply(400, {"error": "İstek boyutu geçersiz."})
            body = json.loads(self.rfile.read(length))
            if self.path == "/api/compounds":
                try:
                    rows = mcp_client.compounds(body.get("keys") if isinstance(body, dict) else None)
                except ValueError as error:
                    return self.reply(400, {"error": str(error)})
                return self.reply(200, {"compounds": rows})
            if self.path == "/api/literature":
                topic = body.get("topic") if isinstance(body,dict) else None
                if not isinstance(topic, str) or topic not in evidence_loop.TOPICS:
                    return self.reply(400, {"error": "Katalogdan bir araştırma konusu seçin."})
                response = mcp_client.exchange(["literature"], {}, topic)[1]
                output = response.get("result", {}).get("structuredContent")
                return self.reply(200, output) if output else self.reply(503, {"error": "Yayın aracı tamamlanamadı."})
            if self.path == "/api/protein-references":
                if not isinstance(body, dict):
                    return self.reply(400, {"error": "Protein seçin."})
                try:
                    refs = mcp_client.proteins(body.get("gene"))
                except ValueError as error:
                    return self.reply(400, {"error": str(error)})
                return self.reply(200, {"references": refs})
            if self.path == "/api/trials":
                if not isinstance(body,dict):return self.reply(400,{"error":"Geçersiz sorgu."})
                try: return self.reply(200,{"results":trial_lookup.lookup(body.get("disease"),body.get("variant"))})
                except (ValueError,TypeError):return self.reply(400,{"error":"Tanımlı hastalık ve varyant seçin."})
                except (OSError,KeyError):return self.reply(503,{"error":"Çalışma kaydı servisine ulaşılamadı."})
            if self.path == "/api/papers":
                return self.reply(200, {"papers": papers(body.get("drug"))})
            if self.path not in ("/api/route","/api/answer"):
                return self.reply(404, {})
            q = body.get("question") if isinstance(body, dict) else None
            if not isinstance(q, str) or not 0 < len(q.strip()) <= 1000:
                return self.reply(400, {"error": "1–1000 karakterlik soru girin."})
            if self.path == "/api/answer":
                ctx=body.get("context",{})
                if not isinstance(ctx,dict): return self.reply(400,{"error":"Ölçüm biçimi geçersiz."})
                return self.reply(200,evidence_loop.run(q, ctx, tools_runner=mcp_client.run_tools))
            names = route(q)
            return self.reply(200, {"tools": names})
        except RuntimeError as exc:
            return self.reply(503,{"error":str(exc)})
        except (ValueError, OSError, KeyError, TypeError, TimeoutError, subprocess.SubprocessError) as exc:
            error = "Literatür servisine ulaşılamadı." if self.path == "/api/papers" else "Yerel dil modeli yanıt vermedi. Hazır soruları kullanabilirsiniz."
            self.reply(503, {"error": error})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-browser", action="store_true")
    parser.add_argument("--host", choices=("127.0.0.1", "0.0.0.0"), default="127.0.0.1")
    parser.add_argument("--port", type=int, default=0)
    args = parser.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), partial(Handler, directory=str(ROOT)))
    url = f"http://127.0.0.1:{server.server_port}/Onco_Research_Pilot.html"
    print(url, flush=True)
    if not args.no_browser:
        webbrowser.open(url)
    server.serve_forever()
