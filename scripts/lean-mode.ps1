# Turns "lean" (token-saving) mode on or off for the LOCAL Claude Code only (C:\LocalAI\work\claude-local).
# The normal Claude Code config (%USERPROFILE%\.claude) is never touched.
# On:  hides tools the local model doesn't need (permissions.deny, from models.json "lean.deny"),
#      adds lean env vars ("lean.env") and appends lean-rules.md to claude-local\CLAUDE.md.
# Off: removes exactly those entries again; anything else in the files is kept.
# Usage: lean-mode.ps1 on|off|status
param([Parameter(Mandatory)][ValidateSet('on','off','status')][string]$Mode)
$ErrorActionPreference = 'Stop'
$Dir      = 'C:\LocalAI\work\claude-local'
$Settings = Join-Path $Dir 'settings.json'
$Memory   = Join-Path $Dir 'CLAUDE.md'
$Rules    = Join-Path $PSScriptRoot 'lean-rules.md'
$lean     = (Get-Content (Join-Path $PSScriptRoot 'models.json') -Raw | ConvertFrom-Json).lean
$utf8     = New-Object System.Text.UTF8Encoding($false)   # no BOM

$s   = Get-Content $Settings -Raw | ConvertFrom-Json
$md  = if (Test-Path $Memory) { [IO.File]::ReadAllText($Memory) } else { '' }
$rx  = '(?s)\r?\n?<!-- lean:start.*?<!-- lean:end -->\r?\n?'
$isOn = $md -match $rx

if ($Mode -eq 'status') { if ($isOn) { 'on' } else { 'off' }; exit 0 }

function Set-Prop($obj, $name, $value) {
    if ($obj.PSObject.Properties[$name]) { $obj.$name = $value } else { $obj | Add-Member NoteProperty $name $value }
}

# permissions.deny
if (-not $s.PSObject.Properties['permissions']) { Set-Prop $s 'permissions' ([pscustomobject]@{}) }
$deny = @(if ($s.permissions.PSObject.Properties['deny']) { $s.permissions.deny }) | Where-Object { $lean.deny -notcontains $_ }
if ($Mode -eq 'on') { $deny = @($deny) + @($lean.deny) }
if (@($deny).Count) { Set-Prop $s.permissions 'deny' @($deny) } else { $s.permissions.PSObject.Properties.Remove('deny') }
if (-not @($s.permissions.PSObject.Properties).Count) { $s.PSObject.Properties.Remove('permissions') }

# env
foreach ($p in $lean.env.PSObject.Properties) {
    if ($Mode -eq 'on') { Set-Prop $s.env $p.Name $p.Value } else { $s.env.PSObject.Properties.Remove($p.Name) }
}
[IO.File]::WriteAllText($Settings, ($s | ConvertTo-Json -Depth 20), $utf8)

# CLAUDE.md rules block
$md = [regex]::Replace($md, $rx, '').TrimEnd() + "`r`n"
if ($Mode -eq 'on') { $md += "`r`n" + [IO.File]::ReadAllText($Rules).Trim() + "`r`n" }
[IO.File]::WriteAllText($Memory, $md, $utf8)
"lean $Mode"
