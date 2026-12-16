@echo off
rem OPTIONAL: adds "Open with Local AI" to the right-click menu of folders (current user only).
rem Undo with remove-right-click-menu.cmd
set "CMD=powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Minimized -File \"C:\LocalAI\work\bin\local-project.ps1\" \"%%V\""
for %%K in ("HKCU\Software\Classes\Directory\shell\LocalAI" "HKCU\Software\Classes\Directory\Background\shell\LocalAI") do (
  reg add %%K /ve /d "Open with Local AI" /f >nul
  reg add %%K /v Icon /d "C:\LocalAI\llama-cuda\llama-server.exe" /f >nul
  reg add "%%~K\command" /ve /d "%CMD%" /f >nul
)
echo Added. Right-click a folder (or inside one) - "Open with Local AI". On Windows 11 it's under "Show more options".
pause
