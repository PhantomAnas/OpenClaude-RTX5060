@echo off
taskkill /IM llama-server.exe /F >nul 2>&1 && echo llama-server stopped. || echo llama-server was not running.
