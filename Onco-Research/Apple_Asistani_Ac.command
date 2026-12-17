#!/bin/sh
set -eu
cd "$(dirname "$0")"
cache="${TMPDIR:-/tmp}/onco-local-model-$(id -u)"
mkdir -p "$cache"
swiftc -parse-as-library LocalModel.swift -o "$cache/LocalModel"
export ONCO_APPLE_MODEL="$cache/LocalModel"
exec python3 research_server.py
