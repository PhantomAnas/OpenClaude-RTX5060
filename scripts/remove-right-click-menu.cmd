@echo off
reg delete "HKCU\Software\Classes\Directory\shell\LocalAI" /f >nul 2>&1
reg delete "HKCU\Software\Classes\Directory\Background\shell\LocalAI" /f >nul 2>&1
echo Removed "Open with Local AI" from the right-click menu.
pause
