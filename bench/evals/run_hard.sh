#!/bin/bash
cd "$(dirname "$0")"; PY=../venv/Scripts/python.exe; export HARD=1 MAX_TOKENS=16000
powershell -NoProfile -ExecutionPolicy Bypass -File C:/LocalAI/work/bin/start-qwen.ps1 -Profile 1 2>&1 | tail -1
$PY -I evals.py "qwen4-off"   '{"enable_thinking": false}'
$PY -I evals.py "qwen4-low"   '{"reasoning_effort": "low"}'
$PY -I evals.py "qwen4-high"  '{"reasoning_effort": "high"}'
$PY -I evals.py "qwen4-xhigh" '{"reasoning_effort": "xhigh"}'
powershell -NoProfile -ExecutionPolicy Bypass -File C:/LocalAI/work/bin/start-qwen.ps1 -Profile 3 2>&1 | tail -1
$PY -I evals.py "qwen36-off" '{"enable_thinking": false}'
$PY -I evals.py "qwen36-on"  '{"enable_thinking": true}'
echo "EVALS DONE"
