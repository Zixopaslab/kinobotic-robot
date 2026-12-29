#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../02_Dashboard"
export OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$PWD:$PWD/voice"
for t in test_smooth test_travel test_tracking test_auto test_nods test_startup test_astra; do
    env/bin/python "$t.py"
done
if [ -x voice/venv/bin/python ]; then
    voice/venv/bin/python voice/test_voice.py
fi
