# Qwen4-35B-A3B (ggml-org GGUF) - resumable download, no extra tools needed (uses Windows' built-in curl).
# Run:     double-click run_download_qwen4.cmd   (or: powershell -ExecutionPolicy Bypass -File download_qwen4.ps1)
#          other size: add  -Quant Q2_K   (or Q8_0)
#          save somewhere else: add  -Dir "G:\models"   (default: this script's folder)
# Pause:   Ctrl+C or close the window (bytes on disk are kept).
# Resume:  run it again - each file continues from where it stopped.
# Auto:    if the connection drops, it resumes by itself (up to 200 times per file).
# Done:    each file is checked against its Hugging Face SHA-256; a good file gets <name>.sha256ok.
#
# Sizes - the model comes in 3 split files, keep all 3 in the same folder:
#   Q2_K   = 27.9 GB   (fits 32 GB RAM + 8 GB VRAM, lower quality)
#   Q4_K_M = 32.9 GB   (very tight on 32 GB RAM + 8 GB VRAM)
#   Q8_0   = 49.0 GB   (does NOT fit that PC)
# To load in llama.cpp point -m at the ...-00001-of-00003.gguf file; it finds the other two by itself.
param([ValidateSet("Q2_K", "Q4_K_M", "Q8_0")][string]$Quant = "Q4_K_M", [string]$Dir = $PSScriptRoot)

$ErrorActionPreference = "Stop"
$repo  = "ggml-org/Qwen4-35B-A3B-GGUF"
$names = 1..3 | ForEach-Object { "Qwen4-35B-A3B-$Quant-0000$_-of-00003.gguf" }
New-Item -ItemType Directory -Force $Dir | Out-Null

# Expected size and SHA-256 of every file, from the Hugging Face API.
try { $tree = Invoke-RestMethod "https://huggingface.co/api/models/$repo/tree/main" }
catch { Write-Host "Could not reach Hugging Face: $($_.Exception.Message)" -ForegroundColor Red; exit 1 }

# Free-space check for what is still left to download.
$need = 0
foreach ($name in $names) {
  $info = $tree | Where-Object path -eq $name
  if (-not $info) { Write-Host "$name is not in $repo." -ForegroundColor Red; exit 1 }
  $have = if (Test-Path (Join-Path $Dir $name)) { (Get-Item (Join-Path $Dir $name)).Length } else { 0 }
  $need += $info.size - $have
}
$free = (Get-PSDrive ((Resolve-Path $Dir).Drive.Name)).Free
if ($need -gt $free) {
  Write-Host ("Not enough space on {0}: need {1:N1} GB more, only {2:N1} GB free." -f $Dir, ($need/1GB), ($free/1GB)) -ForegroundColor Red
  exit 1
}

foreach ($name in $names) {
  $file = Join-Path $Dir $name
  $ok   = "$file.sha256ok"
  if (Test-Path $ok) { Write-Host "$name already done." -ForegroundColor Green; continue }
  $info = $tree | Where-Object path -eq $name
  $url  = "https://huggingface.co/$repo/resolve/main/$name"

  for ($try = 1; $try -le 200; $try++) {
    $have = if (Test-Path $file) { (Get-Item $file).Length } else { 0 }
    if ($have -ge $info.size) { break }
    Write-Host ("`n=== {0} | attempt {1} | {2:N1} / {3:N1} GB ===" -f $name, $try, ($have/1GB), ($info.size/1GB)) -ForegroundColor Cyan
    curl.exe -L --fail -C - --retry 5 --retry-delay 5 --speed-limit 1024 --speed-time 60 -o $file $url
    if ($LASTEXITCODE -eq 0) { break }
    if ($try -eq 200) { Write-Host "$name gave up after 200 attempts - run the script again later." -ForegroundColor Red; exit 1 }
    Write-Host "dropped (curl code $LASTEXITCODE), resuming in 15 s..." -ForegroundColor Yellow
    Start-Sleep 15
  }

  $size = (Get-Item $file).Length
  if ($size -ne $info.size) {
    Write-Host "$name is $size bytes but should be $($info.size) - delete it and run again." -ForegroundColor Red; exit 3
  }
  Write-Host "Checking SHA-256 of $name (takes a minute)..."
  $hash = (Get-FileHash $file -Algorithm SHA256).Hash.ToLower()
  if ($hash -ne $info.lfs.oid) {
    Write-Host "$name FAILED the SHA-256 check - delete it and run again." -ForegroundColor Red; exit 2
  }
  Set-Content $ok $hash
  Write-Host "$name complete and checked." -ForegroundColor Green
}

Write-Host "`nQwen4 $Quant files:" -ForegroundColor Green
Get-ChildItem $Dir -Filter "Qwen4-35B-A3B-$Quant-*.gguf" | Select-Object Name, @{n="GB";e={[math]::Round($_.Length/1GB,2)}}
