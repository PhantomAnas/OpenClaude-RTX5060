# One command to work on a folder with the LOCAL model:
#   local-project            -> uses the current folder
#   local-project D:\my\app  -> uses/creates that folder
# Starts the model server, prepares the folder (only adds files that are missing), opens VS Code
# in the "Local AI" profile and opens the Claude Code panel.
param([string]$Folder = (Get-Location).Path, [switch]$Terminal)
$ErrorActionPreference = 'Stop'

$Folder = [IO.Path]::GetFullPath($Folder)
if (-not (Test-Path $Folder)) { New-Item -ItemType Directory -Path $Folder | Out-Null; Write-Host "Created $Folder" }
Set-Location $Folder
$name = Split-Path $Folder -Leaf

# 1. Model server
& "$PSScriptRoot\start-qwen.ps1"
if ($LASTEXITCODE -ne 0) { Write-Host 'Server failed to start. See C:\LocalAI\work\logs\llama-server.log'; exit 1 }

# 2. Project memory for Claude (never overwritten)
if (-not (Test-Path 'CLAUDE.md')) {
@"
# $name

## What this project is
(One or two lines: what it does, main language/framework. Claude reads this file every session.)

## How to run / test
- Run: (e.g. ``python main.py``)
- Test: (e.g. ``python -m unittest``)

## Notes
- Keep changes small; edit existing code instead of rewriting files.
"@ | Set-Content -Encoding utf8 CLAUDE.md
    Write-Host 'Added CLAUDE.md (project memory; fill in the first lines when you know them)'
}

# 3. Project permissions: fewer approval prompts for safe commands (never overwritten)
if (-not (Test-Path '.claude\settings.json')) {
    New-Item -ItemType Directory -Force .claude | Out-Null
@'
{
  "permissions": {
    "allow": [
      "Bash(python:*)", "Bash(py:*)", "Bash(python -m pytest:*)", "Bash(python -m unittest:*)",
      "Bash(node:*)", "Bash(npm test:*)", "Bash(npm run:*)",
      "Bash(ls:*)", "Bash(git status:*)", "Bash(git diff:*)", "Bash(git log:*)"
    ]
  }
}
'@ | Set-Content -Encoding utf8 .claude\settings.json
    Write-Host 'Added .claude\settings.json (auto-allows running python/tests and git read commands)'
}

# 4. Git, so every change Claude makes can be reviewed/undone (only if not already a repo)
if (-not (Test-Path '.git') -and (Get-Command git -ErrorAction SilentlyContinue)) {
    git init -q
    if (-not (Test-Path '.gitignore')) { "__pycache__/`n.venv/`nnode_modules/`n.claude/settings.local.json`n" | Set-Content -Encoding utf8 .gitignore }
    Write-Host 'Initialized git (undo any change with: git checkout -- <file>)'
}

# 5. Open
if ($Terminal) {
    & "$PSScriptRoot\claude-local.cmd"
} else {
    # Separate VS Code instance (own data + extensions folder): normal VS Code never sees Local AI.
    code --user-data-dir "C:\LocalAI\work\vscode-localai\data" --extensions-dir "C:\LocalAI\work\vscode-localai\extensions" --new-window $Folder
    Write-Host "Opened '$name' in the separate Local AI VS Code. Claude panel = local model."
}
