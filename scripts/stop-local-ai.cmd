@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0stop-local-ai.ps1"
if "%~1"=="" pause
