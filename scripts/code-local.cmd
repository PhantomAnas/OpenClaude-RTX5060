@echo off
rem Starts the local model server, then opens VS Code in the "Local AI" profile (Claude Code + Qwen Code on the local model).
rem Usage: code-local [folder]   (default: current folder)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-qwen.ps1" || exit /b 1
if "%~1"=="" (code --user-data-dir "C:\LocalAI\work\vscode-localai\data" --extensions-dir "C:\LocalAI\work\vscode-localai\extensions" --new-window .) else (code --user-data-dir "C:\LocalAI\work\vscode-localai\data" --extensions-dir "C:\LocalAI\work\vscode-localai\extensions" --new-window %*)
