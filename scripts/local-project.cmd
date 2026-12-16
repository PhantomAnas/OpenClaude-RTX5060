@echo off
rem Usage: local-project [folder] [-Terminal]
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0local-project.ps1" %*
