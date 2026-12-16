# Installs the local Claude Code setup (scripts + configs) from this repo.
# It never touches your normal Claude Code config (%USERPROFILE%\.claude) or your normal VS Code settings.
#
# Usage (PowerShell, from the repo folder):
#   powershell -ExecutionPolicy Bypass -File install.ps1
#   powershell -ExecutionPolicy Bypass -File install.ps1 -WorkDir D:\LocalAI\work -ModelDir E:\models\Qwen4 -RightClickMenu -DesktopShortcut
#
# Before running: put llama.cpp (CUDA build) in -LlamaDir and the model in -ModelDir (see README.md).
param(
    [string]$WorkDir  = 'C:\LocalAI\work',        # scripts, configs, logs, separate VS Code instance
    [string]$ModelDir = 'D:\AIModels\Qwen4',      # Qwen4-35B-A3B-Q4_K_M-0000[1-3]-of-00003.gguf + mtp-Qwen4-35B-A3B-Q4_0.gguf
    [string]$LlamaDir = 'C:\LocalAI\llama-cuda',  # folder containing llama-server.exe
    [switch]$RightClickMenu,                      # add "Open with Local AI" to the folder right-click menu
    [switch]$DesktopShortcut,                     # add a "Stop Local AI" desktop shortcut
    [switch]$Force,                               # overwrite existing claude-local config (a backup is made)
    [switch]$NoPath,                              # don't add the scripts folder to your user PATH
    [switch]$SkipExtension                        # don't install the Claude Code extension into the Local AI VS Code
)
$ErrorActionPreference = 'Stop'
$Repo = $PSScriptRoot
$WorkDir  = [IO.Path]::GetFullPath($WorkDir).TrimEnd('\')
$ModelDir = [IO.Path]::GetFullPath($ModelDir).TrimEnd('\')
$LlamaDir = [IO.Path]::GetFullPath($LlamaDir).TrimEnd('\')

# Default paths used inside the repo files -> your paths (plain and JSON-escaped forms).
$map = [ordered]@{ 'C:\LocalAI\work' = $WorkDir; 'D:\AIModels\Qwen4' = $ModelDir; 'C:\LocalAI\llama-cuda' = $LlamaDir }
function Copy-WithPaths([string]$From, [string]$To) {
    $bytes = [IO.File]::ReadAllBytes($From)
    $bom = $bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF
    $text = [IO.File]::ReadAllText($From)
    foreach ($k in $map.Keys) {
        $text = $text.Replace($k.Replace('\', '\\'), $map[$k].Replace('\', '\\')).Replace($k, $map[$k])
        $text = $text.Replace($k.Replace('\', '/'), $map[$k].Replace('\', '/'))
    }
    New-Item -ItemType Directory -Force (Split-Path $To) | Out-Null
    [IO.File]::WriteAllText($To, $text, (New-Object Text.UTF8Encoding($bom)))
}

Write-Host "Installing to $WorkDir" -ForegroundColor Cyan
if (-not (Test-Path "$LlamaDir\llama-server.exe")) { Write-Host "  ! llama-server.exe not found in $LlamaDir (install llama.cpp first, see README)" -ForegroundColor Yellow }
if (-not (Test-Path "$ModelDir\Qwen4-35B-A3B-Q4_K_M-00001-of-00003.gguf")) { Write-Host "  ! model not found in $ModelDir (see download\)" -ForegroundColor Yellow }
if (-not (Test-Path "$ModelDir\mtp-Qwen4-35B-A3B-Q4_0.gguf")) { Write-Host "  ! MTP head not found: profile 3 (ULTRA) won't start until it is downloaded" -ForegroundColor Yellow }

# 1. Scripts
Get-ChildItem "$Repo\scripts" -File | ForEach-Object { Copy-WithPaths $_.FullName "$WorkDir\bin\$($_.Name)" }
Write-Host "  scripts -> $WorkDir\bin"

# 2. Local Claude config (separate CLAUDE_CONFIG_DIR, so normal Claude Code is untouched)
$cl = "$WorkDir\claude-local"
foreach ($f in 'settings.json', 'CLAUDE.md') {
    $dst = "$cl\$f"
    if ((Test-Path $dst) -and -not $Force) { Write-Host "  kept existing $dst (use -Force to replace)"; continue }
    if (Test-Path $dst) { Copy-Item $dst "$dst.bak-$(Get-Date -Format yyyyMMdd-HHmmss)" }
    Copy-WithPaths "$Repo\config\claude-local\$f" $dst
}
Write-Host "  Claude config -> $cl"

# 3. Separate VS Code instance (own settings + extensions; normal VS Code never sees it)
$vs = "$WorkDir\vscode-localai"
$vsSettings = "$vs\data\User\settings.json"
if (-not (Test-Path $vsSettings)) { Copy-WithPaths "$Repo\config\vscode-localai\settings.json" $vsSettings }
New-Item -ItemType Directory -Force "$vs\extensions", "$WorkDir\logs" | Out-Null
if ($SkipExtension) { Write-Host '  skipped extension install' }
elseif (Get-Command code -ErrorAction SilentlyContinue) {
    Write-Host '  installing the Claude Code extension into the Local AI VS Code instance...'
    & code --user-data-dir "$vs\data" --extensions-dir "$vs\extensions" --install-extension anthropic.claude-code | Out-Null
} else { Write-Host '  ! VS Code (code) not on PATH: install VS Code, then re-run this script' -ForegroundColor Yellow }

# 4. Web search MCP server (SearXNG itself: run install-searxng.ps1, see README "Web search")
if (Test-Path "$Repo\mcp") { Get-ChildItem "$Repo\mcp" -File | ForEach-Object { Copy-WithPaths $_.FullName "$WorkDir\mcp\$($_.Name)" } }

# 5. PATH (user only)
$userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
if ($NoPath) { Write-Host '  skipped PATH change' }
elseif (($userPath -split ';') -notcontains "$WorkDir\bin") {
    [Environment]::SetEnvironmentVariable('Path', ($userPath.TrimEnd(';') + ";$WorkDir\bin"), 'User')
    Write-Host "  added $WorkDir\bin to your user PATH (open a new terminal)"
}

# 6. Extras
if ($RightClickMenu) { cmd /c "`"$WorkDir\bin\add-right-click-menu.cmd`" < nul" | Out-Null; Write-Host '  right-click "Open with Local AI" added' }
if ($DesktopShortcut) {
    $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut("$([Environment]::GetFolderPath('Desktop'))\Stop Local AI.lnk")
    $lnk.TargetPath = "$WorkDir\bin\stop-local-ai.cmd"; $lnk.Save()
    Write-Host '  desktop shortcut "Stop Local AI" added'
}
Write-Host "`nDone. Try: claude-local   (terminal)   or   code-local <folder>   (VS Code)" -ForegroundColor Green
