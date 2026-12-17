#!/bin/sh
set -eu
cd "$(dirname "$0")"
root="$(pwd)"
onco_python=python3
if [ -x "$root/.onco-imaging/bin/python" ]; then
  onco_python="$root/.onco-imaging/bin/python"
fi
model="$root/../Onco_Model/model.gguf"
if [ ! -f "$model" ]; then
  model="$HOME/Library/Caches/OncoResearch/qwen2.5-0.5b-q4_k_m.gguf"
fi
digest="74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
if [ ! -f "$model" ]; then
  mkdir -p "$(dirname "$model")"
  temp="$(mktemp "${model}.XXXXXX")"
  echo "Yerel model indiriliyor (491 MB)…"
  curl -fL --retry 2 'https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf?download=true' -o "$temp"
  echo "$digest  $temp" | shasum -a 256 -c -
  mv "$temp" "$model"
fi
echo "$digest  $model" | shasum -a 256 -c -
ONCO_LLAMA_PORT="$("$onco_python" -c 'import socket;s=socket.socket();s.bind(("127.0.0.1",0));print(s.getsockname()[1])')"
export ONCO_LLAMA_PORT
"$root/../Onco_Runtime/llama-server" -m "$model" --host 127.0.0.1 --port "$ONCO_LLAMA_PORT" -ngl 0 -c 8192 -t 4 >"${TMPDIR:-/tmp}/onco-model-$$.log" 2>&1 &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
i=0
until curl -fs "http://127.0.0.1:$ONCO_LLAMA_PORT/health" >/dev/null; do
  kill -0 "$pid" && [ "$i" -lt 90 ] || { echo "Model başlatılamadı."; exit 1; }
  i=$((i+1))
  sleep 1
done
"$onco_python" research_server.py "$@"
