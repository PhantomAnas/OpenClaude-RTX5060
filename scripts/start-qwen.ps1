# Starts llama-server (port 8080, alias qwen-local) with a model profile + thinking level from models.json.
# Asks: 1) which profile, 2) how much thinking. Enter or timeout = last used (or the running one).
# Usage: start-qwen.ps1 [-Profile 1|2|3] [-Thinking h|l|o] [-Lean y|n] [-Foreground]
#   or set LOCALAI_PROFILE / LOCALAI_THINKING / LOCALAI_LEAN to skip the questions.
# Why thinking is chosen here: Claude Code's own thinking toggle is NOT passed through by llama-server,
# so the level has to be fixed when the server starts.
param(
    [string]$Profile  = $env:LOCALAI_PROFILE,
    [string]$Thinking = $env:LOCALAI_THINKING,
    [string]$Lean     = $env:LOCALAI_LEAN,   # y|n: token-saving mode for the local Claude (default y)
    [switch]$Foreground
)
$ErrorActionPreference = 'Stop'
$Exe     = 'C:\LocalAI\llama-cuda\llama-server.exe'
$Config  = Join-Path $PSScriptRoot 'models.json'
$LogDir  = 'C:\LocalAI\work\logs'
$Log     = Join-Path $LogDir 'llama-server.log'
$Last    = Join-Path $LogDir 'last-profile.txt'      # "<profile>|<thinking>"
$Running = Join-Path $LogDir 'running-profile.txt'   # "<profile>|<thinking>"
$Url     = 'http://127.0.0.1:8080/health'

function Test-Health { try { (Invoke-WebRequest $Url -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200 } catch { $false } }

# The right-click launcher starts minimized: bring the window up when we need to ask.
function Show-ThisWindow {
    try {
        Add-Type -Namespace LocalAi -Name Win -MemberDefinition @'
[DllImport("kernel32.dll")] public static extern System.IntPtr GetConsoleWindow();
[DllImport("user32.dll")] public static extern bool ShowWindow(System.IntPtr h, int n);
[DllImport("user32.dll")] public static extern bool SetForegroundWindow(System.IntPtr h);
'@ -ErrorAction SilentlyContinue
        $h = [LocalAi.Win]::GetConsoleWindow()
        if ($h -ne [IntPtr]::Zero) { [void][LocalAi.Win]::ShowWindow($h, 9); [void][LocalAi.Win]::SetForegroundWindow($h) }
    } catch {}
}

# Reads one key from $Valid; Enter or $Seconds without a key = $Default. Non-interactive = $Default.
function Read-Choice([string[]]$Valid, [string]$Default, [int]$Seconds) {
    try { [void][Console]::KeyAvailable } catch { return $Default }
    $deadline = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $deadline) {
        if ([Console]::KeyAvailable) {
            $k = [Console]::ReadKey($true)
            if ($k.Key -eq 'Enter') { return $Default }
            $c = ([string]$k.KeyChar).ToLower()
            if ($Valid -contains $c) { return $c }
        }
        Start-Sleep -Milliseconds 100
    }
    return $Default
}

function Read-State([string]$Path) {
    if (-not (Test-Path $Path)) { return @('', '') }
    $p = (Get-Content $Path -Raw).Trim().Split('|'); if ($p.Count -lt 2) { $p = @($p[0], '') }; return $p
}

$cfg       = Get-Content $Config -Raw | ConvertFrom-Json
$profiles  = @($cfg.profiles)
$thinks    = @($cfg.thinking)
$pKeys     = @($profiles | ForEach-Object { $_.key })
$tKeys     = @($thinks | ForEach-Object { $_.key })
$lastP, $lastT = Read-State $Last
if ($pKeys -notcontains $lastP) { $lastP = $pKeys[0] }
if ($tKeys -notcontains $lastT) { $lastT = $cfg.default_thinking }
$runP, $runT = Read-State $Running
$isUp = Test-Health

function Get-Name($list, $key) { $x = $list | Where-Object key -eq $key; if ($x) { $x.name } else { '?' } }

$asked = $false
if (-not $Profile) {
    $defP = if ($isUp -and $pKeys -contains $runP) { $runP } else { $lastP }
    Show-ThisWindow; $asked = $true
    Write-Host ''
    if ($isUp) { Write-Host ("  Running now: {0} / thinking {1}" -f (Get-Name $profiles $runP), (Get-Name $thinks $runT)) -ForegroundColor Green }
    Write-Host '  Which local model?' -ForegroundColor Cyan
    foreach ($p in $profiles) {
        $mark = if ($p.key -eq $defP) { '*' } else { ' ' }
        Write-Host ("  {0} {1}) {2,-11} {3}" -f $mark, $p.key, $p.name, $p.desc)
    }
    Write-Host "  Press $($pKeys -join '/'). Enter or 8 s = *" -ForegroundColor DarkGray
    $Profile = Read-Choice $pKeys $defP 8
}
if (-not $Thinking) {
    $defT = if ($isUp -and $Profile -eq $runP -and $tKeys -contains $runT) { $runT } else { $lastT }
    if (-not $asked) { Show-ThisWindow }
    Write-Host '  Thinking?' -ForegroundColor Cyan
    foreach ($t in $thinks) {
        $mark = if ($t.key -eq $defT) { '*' } else { ' ' }
        Write-Host ("  {0} {1}) {2,-6} {3}" -f $mark, $t.key, $t.name, $t.desc)
    }
    Write-Host "  Press $($tKeys -join '/'). Enter or 5 s = *" -ForegroundColor DarkGray
    $Thinking = Read-Choice $tKeys $defT 5
}

$sel = $profiles | Where-Object key -eq $Profile
$th  = $thinks   | Where-Object key -eq $Thinking
if (-not $sel) { Write-Host "Unknown profile '$Profile'"; exit 1 }
if (-not $th)  { Write-Host "Unknown thinking level '$Thinking'"; exit 1 }

# Lean mode only edits the local Claude config (see lean-mode.ps1); no model restart needed.
# Default: ON (A/B tested 2026-12-16: same pass rate, ~half the tokens, same or faster). n = classic Claude Code.
if (-not $Lean) {
    Write-Host '  Lean mode (saves ~11k tokens/request: hides unused tools + short rules)?' -ForegroundColor Cyan
    Write-Host '  * y) on    n) off      Enter or 5 s = on' -ForegroundColor DarkGray
    $Lean = Read-Choice @('y','n') 'y' 5
}
$leanMode = if ($Lean -match '^(y|on|1)$') { 'on' } else { 'off' }
try { & "$PSScriptRoot\lean-mode.ps1" $leanMode | Out-Null; Write-Host "  Lean mode: $leanMode" }
catch { Write-Host "  Lean mode could not be set: $_" -ForegroundColor Yellow }

if ($isUp) {
    if ($Profile -eq $runP -and $Thinking -eq $runT) { Write-Host "Using running model: $($sel.name) / thinking $($th.name)"; exit 0 }
    Write-Host ("Switching to {0} / thinking {1} (restarts the model server)..." -f $sel.name, $th.name)
    Get-Process llama-server -ErrorAction SilentlyContinue | Stop-Process -Force
    Start-Sleep -Seconds 2
}

# Qwen Chat (E:\QwenChat, separate app) loads the same model: both at once would run out of RAM.
$chat = Get-Process qwenchat-server -ErrorAction SilentlyContinue
if ($chat) {
    Show-ThisWindow
    Write-Host '  Qwen Chat''s model is running (same RAM/VRAM). Stop it so this one can start?' -ForegroundColor Yellow
    Write-Host '  * y) stop Qwen Chat    n) cancel      Enter or 10 s = y' -ForegroundColor DarkGray
    if ((Read-Choice @('y','n') 'y' 10) -ne 'y') { Write-Host 'Cancelled.'; exit 1 }
    $chat | Stop-Process -Force
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match 'QwenChat\\(search_server\.py|searxng)' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
}

foreach ($f in @($sel.model) + @($sel.files_required)) { if ($f -and -not (Test-Path $f)) { Write-Host "Model file missing: $f"; exit 1 } }
New-Item -ItemType Directory -Force $LogDir | Out-Null
$state = "$($sel.key)|$($th.key)"
Set-Content -Path $Last -Value $state -Encoding ascii

$argsList = @('-m', $sel.model) + @($cfg.common) + @($sel.args) + @($th.args) + @('--log-file', $Log)
Write-Host "Starting $($sel.name) / thinking $($th.name)..."

if ($Foreground) { Set-Content $Running $state -Encoding ascii; & $Exe @argsList; exit $LASTEXITCODE }

$argLine = ($argsList | ForEach-Object { if ("$_" -match '\s') { '"' + $_ + '"' } else { "$_" } }) -join ' '
Start-Process -FilePath $Exe -ArgumentList $argLine -WindowStyle Hidden | Out-Null
Write-Host -NoNewline 'Loading'
for ($i = 0; $i -lt 300; $i++) {
    if (Test-Health) { Set-Content $Running $state -Encoding ascii; Write-Host " ready: $($sel.name) / thinking $($th.name)"; exit 0 }
    if (-not (Get-Process llama-server -ErrorAction SilentlyContinue)) { Write-Host " FAILED (see $Log)"; exit 1 }
    Start-Sleep -Seconds 1; Write-Host -NoNewline '.'
}
Write-Host ' timed out.'; exit 1
