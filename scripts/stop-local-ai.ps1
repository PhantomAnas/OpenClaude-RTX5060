# Frees the GPU/RAM used by the local AI setup (e.g. before gaming). Safe: doesn't touch normal Claude Code.
$ErrorActionPreference = 'SilentlyContinue'
function Get-VramUsed { (nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits) -as [int] }
$before = Get-VramUsed
$killed = @()

# 0. Close only the [LOCAL AI] VS Code window(s), politely (same as clicking X; unsaved files still ask).
#    Normal VS Code windows (Opus) are left alone.
Add-Type @"
using System; using System.Text; using System.Runtime.InteropServices;
public class LocalAiWin {
  public delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] public static extern bool EnumWindows(EnumProc cb, IntPtr l);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] public static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] public static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
}
"@
$codeWins = @()
[LocalAiWin]::EnumWindows({ param($h, $l)
    if ([LocalAiWin]::IsWindowVisible($h)) {
        $sb = New-Object System.Text.StringBuilder 512
        [void][LocalAiWin]::GetWindowText($h, $sb, 512)
        $t = $sb.ToString()
        if ($t -like '`[LOCAL AI`]*') { $script:codeWins += [pscustomobject]@{ H = $h; T = $t } }
    }
    $true }, [IntPtr]::Zero) | Out-Null
foreach ($w in $codeWins) { [void][LocalAiWin]::PostMessage($w.H, 0x0010, [IntPtr]::Zero, [IntPtr]::Zero); $killed += "VS Code window: $($w.T)" }
if ($codeWins.Count) { Start-Sleep -Seconds 3 }

# 1. Model server (the big one: ~7.5 GB VRAM + ~6 GB RAM)
Get-Process llama-server | ForEach-Object { $killed += "llama-server ($($_.Id))"; Stop-Process -Id $_.Id -Force }

# 2. Other llama.cpp tools that might be left running (bench etc.)
Get-Process llama-* | Where-Object Name -ne 'llama-server' | ForEach-Object { $killed += "$($_.Name) ($($_.Id))"; Stop-Process -Id $_.Id -Force }

# 2b. SearXNG (local web search for the model, started on demand by mcp\web_search_mcp.py; ~90 MB)
Get-CimInstance Win32_Process -Filter "Name='python.exe'" | Where-Object { $_.CommandLine -match 'searx\.webapp' } |
    ForEach-Object { $killed += "SearXNG ($($_.ProcessId))"; Stop-Process -Id $_.ProcessId -Force }

# 3. Qwen Code / little-coder CLIs left running in terminals
Get-CimInstance Win32_Process -Filter "Name='node.exe'" |
    Where-Object { $_.CommandLine -match 'qwen-code|little-coder' } |
    ForEach-Object { $killed += "node: $(if ($_.CommandLine -match 'little-coder') {'little-coder'} else {'qwen-code'}) ($($_.ProcessId))"; Stop-Process -Id $_.ProcessId -Force }

# 4. Terminal Claude started by claude-local.cmd (its parent cmd.exe runs claude-local).
#    Claude inside the Local AI VS Code window ends by itself when that window closes;
#    normal Claude Code is never touched.
Get-CimInstance Win32_Process -Filter "Name='claude.exe'" | ForEach-Object {
    $p = $_
    $parent = Get-CimInstance Win32_Process -Filter "ProcessId=$($p.ParentProcessId)"
    if ($parent.CommandLine -match 'claude-local') { $killed += "claude local ($($p.ProcessId))"; Stop-Process -Id $p.ProcessId -Force }
}

Start-Sleep -Seconds 2
$after = Get-VramUsed
if ($killed.Count) { Write-Host 'Stopped:'; $killed | ForEach-Object { Write-Host "  - $_" } } else { Write-Host 'Nothing local-AI related was running.' }
Write-Host "GPU memory used: $before MB -> $after MB (of 8151 MB)"
Write-Host 'Normal VS Code / Claude Opus windows were not touched.'

