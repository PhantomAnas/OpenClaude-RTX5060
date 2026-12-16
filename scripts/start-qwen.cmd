@echo off
rem Starts the local model server (llama-server on :8080) if it isn't running.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-qwen.ps1" %*
