@echo off
rem Claude Code on the local llama.cpp model. Uses the claude.exe bundled with the VS Code extension
rem and a separate config dir, so the normal Claude Code login/settings are untouched.
rem PIN: if an extension update ever breaks local use, set PIN_CLAUDE_EXE to a backed-up binary, e.g.
rem   set "PIN_CLAUDE_EXE=C:\LocalAI\work\backup\claude-code\claude-exe-2.1.346\claude.exe"
set "PIN_CLAUDE_EXE="

rem Model menu/status goes to stderr (still visible) so "claude-local -p ..." output stays clean.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-qwen.ps1" 1>&2 || exit /b 1
set "CLAUDE_CONFIG_DIR=C:\LocalAI\work\claude-local"
set "CLAUDE_EXE=%PIN_CLAUDE_EXE%"
if not defined CLAUDE_EXE for /f "delims=" %%D in ('dir /b /ad /o-d "%USERPROFILE%\.vscode\extensions\anthropic.claude-code-*" 2^>nul') do if not defined CLAUDE_EXE set "CLAUDE_EXE=%USERPROFILE%\.vscode\extensions\%%D\resources\native-binary\claude.exe"
if not defined CLAUDE_EXE for /f "delims=" %%D in ('dir /b /ad /o-d "%~dp0..\vscode-localai\extensions\anthropic.claude-code-*" 2^>nul') do if not defined CLAUDE_EXE set "CLAUDE_EXE=%~dp0..\vscode-localai\extensions\%%D\resources\native-binary\claude.exe"
if not defined CLAUDE_EXE (echo Claude Code VS Code extension not found. & exit /b 1)
"%CLAUDE_EXE%" %*
