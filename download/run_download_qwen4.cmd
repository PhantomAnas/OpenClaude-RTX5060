@echo off
rem Double-click this file to run download_qwen4.ps1 (double-clicking a .ps1 only opens it in Notepad).
rem Extra arguments are passed through, e.g.:  run_download_qwen4.cmd -Quant Q2_K
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0download_qwen4.ps1" %*
echo.
pause
