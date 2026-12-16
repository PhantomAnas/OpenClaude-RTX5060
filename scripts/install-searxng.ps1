# Installs SearXNG (free, open-source metasearch) for the local model's web_search tool. No Docker/WSL needed.
# Everything goes next to this script's parent folder: searxng\, searxng-venv\, searxng-settings.yml.
# Safe to re-run: existing parts are kept. Needs Python 3.10+ (`python`) on PATH.
# The web_search MCP server (mcp\web_search_mcp.py) starts SearXNG on 127.0.0.1:8888 by itself when needed.
param([string]$Commit = '8394d4f')   # tested SearXNG commit (2026-12-16)
$ErrorActionPreference = 'Stop'
$Base     = Split-Path $PSScriptRoot -Parent
$Src      = Join-Path $Base 'searxng'
$Venv     = Join-Path $Base 'searxng-venv'
$Settings = Join-Path $Base 'searxng-settings.yml'

if (-not (Test-Path "$Src\searx\webapp.py")) {
    Write-Host "Downloading SearXNG $Commit..."
    $tgz = Join-Path $env:TEMP "searxng-$Commit.tar.gz"
    curl.exe -sSL -o $tgz "https://github.com/searxng/searxng/archive/$Commit.tar.gz"
    if ($LASTEXITCODE) { throw 'download failed' }
    New-Item -ItemType Directory -Force $Src | Out-Null
    # Windows' own tar (Git's GNU tar would read C:\ as a remote host). utils/templates holds Linux server files whose names contain ':' (invalid on Windows) - not needed.
    & "$env:SystemRoot\System32\tar.exe" -xzf $tgz -C $Src --strip-components=1 --exclude '*/utils/templates'
    if ($LASTEXITCODE) { throw 'extract failed' }
    Remove-Item $tgz
}
if (-not (Test-Path "$Venv\Scripts\python.exe")) {
    Write-Host 'Creating venv + installing requirements (a few minutes)...'
    python -m venv $Venv
    & "$Venv\Scripts\python.exe" -m pip install -q --upgrade pip
    & "$Venv\Scripts\python.exe" -m pip install -q -r "$Src\requirements.txt"
    if ($LASTEXITCODE) { throw 'pip install failed' }
}
# SearXNG imports the Unix-only `pwd` module (only for an error message): add a small Windows stand-in.
$shim = "$Venv\Lib\site-packages\pwd.py"
if (-not (Test-Path $shim)) {
    $py = @'
"""Windows stand-in for the Unix-only `pwd` module, added for SearXNG (only used in an error message
in searx/valkeydb.py). Installed by install-searxng.ps1."""
import getpass, os
from collections import namedtuple
struct_passwd = namedtuple('struct_passwd', 'pw_name pw_passwd pw_uid pw_gid pw_gecos pw_dir pw_shell')
def getpwuid(uid):
    return struct_passwd(getpass.getuser(), 'x', uid, 0, '', os.path.expanduser('~'), '')
def getpwnam(name):
    return getpwuid(0)
'@
    [IO.File]::WriteAllText($shim, $py, (New-Object Text.UTF8Encoding($false)))
}
if (-not (Test-Path $Settings)) {
    $key = -join ((1..48) | ForEach-Object { '{0:x}' -f (Get-Random -Maximum 16) })
    $yml = @"
# SearXNG settings for the local model's web_search tool (only reachable from this PC).
use_default_settings: true
general:
  instance_name: "local-search"
search:
  safe_search: 0
  formats: [html, json]
server:
  bind_address: "127.0.0.1"
  port: 8888
  secret_key: "$key"
  limiter: false
  public_instance: false
  image_proxy: false
"@
    [IO.File]::WriteAllText($Settings, $yml, (New-Object Text.UTF8Encoding($false)))
    Write-Host "Wrote $Settings"
}
Write-Host 'SearXNG ready. It starts automatically on first web_search (or test: open http://127.0.0.1:8888 after a search).'
