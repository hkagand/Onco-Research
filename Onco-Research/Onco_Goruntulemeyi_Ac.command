#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ -x /opt/homebrew/bin/python3 ]; then
  onco_python=/opt/homebrew/bin/python3
else
  onco_python=python3
fi
if [ ! -x .onco-imaging/bin/python ]; then
  "$onco_python" -m venv .onco-imaging
fi
if ! .onco-imaging/bin/python -c 'import numpy, scipy, nibabel, torch'; then
  .onco-imaging/bin/python -m pip install -r segmentation/requirements-imaging.txt
fi
exec .onco-imaging/bin/python research_server.py "$@"
