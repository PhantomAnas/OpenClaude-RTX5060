# Local AI (Qwen) vs Claude Opus in VS Code: how it's set up

Set up 2026-12-15, Qwen4 + tuning 2026-12-16 (all data and experiments: [TUNING-LOG.md](TUNING-LOG.md)). Normal VS Code = real Claude Opus. Local AI = a separate VS Code window running Claude Code on the local Qwen model. The two are fully isolated, so they can't mix.

---

## How to use it

| Want | Do |
|---|---|
| Claude Opus (normal) | Open VS Code any normal way ("Open with Code", Start menu, `code .`) |
| Local Qwen (when out of tokens) | Right-click a folder (or inside one) → **Open with Local AI** (Win 11: "Show more options") |
| Stop local AI + free RAM/VRAM | Double-click **Stop Local AI** on the desktop |
| Force a folder back to normal Opus | Right-click → **Open with Claude (Opus)** |

How to tell which one you're in: the Local AI window title starts with **`[LOCAL AI]`**.

---

## How it works

### The key idea: a separate VS Code instance
Local AI runs as a **second, completely separate copy of VS Code** with its own data and extensions folders:

```
code --user-data-dir "C:\LocalAI\work\vscode-localai\data" --extensions-dir "C:\LocalAI\work\vscode-localai\extensions" --new-window <folder>
```

- It has its own settings, its own Claude extension (auto-update off) and its own process.
- Normal VS Code (`%APPDATA%\Code`, `%USERPROFILE%\.vscode\extensions`) never sees it.

**Why not VS Code profiles?** That was the first attempt and it broke twice. Profiles share one running VS Code, and VS Code remembers a profile per folder (`profileAssociations` in `%APPDATA%\Code\User\globalStorage\storage.json`). As a result, a normal "Open with Code" kept opening the qwen profile. **Don't go back to profiles.**

### How the Local AI window uses Qwen
`C:\LocalAI\work\vscode-localai\data\User\settings.json` sets:
```json
"claudeCode.environmentVariables": [ { "name": "CLAUDE_CONFIG_DIR", "value": "C:\\LocalAI\\work\\claude-local" } ]
```
`C:\LocalAI\work\claude-local\settings.json` holds the `env` block that redirects Claude to the local server:
`ANTHROPIC_BASE_URL=http://127.0.0.1:8080`, `ANTHROPIC_AUTH_TOKEN=local`, all `ANTHROPIC_*MODEL=qwen-local`, and so on.

Because of `CLAUDE_CONFIG_DIR`, the Opus login and settings (`%USERPROFILE%\.claude`) are **never touched** by local AI.

### Model server and model choice (updated 2026-12-16)
- `C:\LocalAI\llama-cuda\llama-server.exe` on port **8080** with alias `qwen-local` (every model uses the same alias, so Claude needs no change when you switch).
- Started by `C:\LocalAI\work\bin\start-qwen.ps1`, which asks **three questions** every time a launcher runs: which profile, how much thinking, and lean mode (y/n).

  | Key | Profile | When |
  |---|---|---|
  | 1 | **Qwen4 MAX** | Default for work. Fastest at reading big prompts/files. ~7 GB RAM / ~1.2 GB VRAM left |
  | 2 | Qwen4 APPS | Other apps open: ~3 GB VRAM left, Windows can reclaim RAM. Slower prompts |
  | 3 | **Qwen4 ULTRA** | Fastest writing/thinking (MTP draft head). ~0.65 GB VRAM / ~5 GB RAM left: close everything else |

  | Key | Thinking | Notes |
  |---|---|---|
  | h | high (default) | Model's own default. Short thinking per step in Claude Code |
  | l | low | Same score as high in tests, ~20% less thinking time |
  | o | off | Fastest, but makes more mistakes (8/10 vs 9/10 on the hard test) |

  - All three profiles use the **same model file** (`D:\AIModels\Qwen4\Qwen4-35B-A3B-Q4_K_M-*.gguf`); ULTRA adds `mtp-Qwen4-35B-A3B-Q4_0.gguf` (1.1 GB, same folder).
  - Nothing running: **Enter / timeout = last used**. Something running: the running choice is pre-selected; Enter keeps it, a different pick restarts the server (~25 s).
  - **Why thinking is chosen here and not in VS Code:** llama-server ignores Claude Code's thinking toggle (tested: "disabled" still thinks), so the level is fixed when the server starts.
  - **Lean mode (default ON):** hides tools the local model doesn't need and adds 3 short token-saving rules. Claude's fixed prompt drops from **20.4k to 9.5k tokens** per request. A/B test: same pass rate (13/13 vs 10/10), about half the input tokens, same or faster. It changes only `C:\LocalAI\work\claude-local` (settings.json `permissions.deny` + a marked block in CLAUDE.md), and **n** restores the classic setup exactly. WebFetch stays because it works locally; WebSearch is hidden because it returns nothing through llama-server. Manual: `lean-mode.ps1 on|off|status`.
  - **Web search:** the local Claude has a `web_search` tool (local SearXNG, free, no key) via the MCP server `C:\LocalAI\work\mcp\web_search_mcp.py`, registered only in the local config. It starts SearXNG by itself; Stop Local AI stops it. Reinstall/repair: `C:\LocalAI\work\bin\install-searxng.ps1`.
  - Skip the questions: `start-qwen.ps1 -Profile 3 -Thinking h -Lean y` or env `LOCALAI_PROFILE` / `LOCALAI_THINKING` / `LOCALAI_LEAN`.
  - Do **not** send `reasoning_effort: off` to this model: the template throws "Conflicting thinking settings". Off must be `--reasoning off` / `enable_thinking: false`.
- Settings live in **`C:\LocalAI\work\bin\models.json`** (the only place to tune). Last/running choice: `C:\LocalAI\work\logs\last-profile.txt` / `running-profile.txt` (`<profile>|<thinking>`). Log: `C:\LocalAI\work\logs\llama-server.log`.
- Qwen3.6 was **removed** 2026-12-16: same speed as Qwen4 but clearly worse (hard test 6/10 off, 5/10 on: it overthinks and runs out of tokens).
- Claude local context is **131072** (`CLAUDE_CODE_MAX_CONTEXT_TOKENS` / `AUTO_COMPACT_WINDOW` in `C:\LocalAI\work\claude-local\settings.json`). All profiles use 128k so this one value fits all of them.
- Model files are on the **NVMe (D:)**: when RAM gets tight Windows re-reads model pages from disk, and NVMe random reads are much faster than SATA/HDD. The old copies in `C:\Qwen4` and `C:\LocalAI\work` were deleted (2026-12-16) after the NVMe copies were checksum-verified.

### Measured on this PC (Ryzen 5 5600, 32 GB, RTX 5060 8 GB)
| Profile | Prompt read | Writing new code | At 120k context | Editing code | Peak VRAM | RAM free |
|---|---|---|---|---|---|---|
| Qwen4 MAX | ~1000 tok/s | ~33 tok/s | 30 tok/s | ~56 tok/s | 6.9 GB | ~7 GB |
| Qwen4 APPS | ~580 tok/s | ~33-38 tok/s | not tested | faster (ngram) | 5.1 GB | reclaimable |
| Qwen4 ULTRA | ~630 tok/s | **~46 tok/s** | **38 tok/s** | faster (MTP+ngram) | 7.5 GB | ~5 GB |

Pick by task: lots of file reading / huge prompts → MAX. Long answers, heavy thinking, big code writing → ULTRA. Browser/apps open → APPS.

**Hard quality test** (6 tricky coding tasks with hidden tests + 4 trick questions, one run each, temp 0.6):

| Qwen4 thinking | Score | Tokens | Time | Rate |
|---|---|---|---|---|
| off | 8/10 | 7.8k | 258 s | 30.1 tok/s |
| low | 9/10 | 22.2k | 725 s | 30.6 tok/s |
| high | 9/10 | 28.2k | 925 s | 30.5 tok/s |
| xhigh | 8/10 | 39.9k | 1302 s | 30.6 tok/s |

The rate is flat, so extra time is all thinking tokens, not a bottleneck. ±1 is noise with one run: thinking clearly helps vs off; above low it mostly costs time.

Real Claude Code tests (write+tests, edit, multi-file research, run/fix bug, 100k-token read) passed on MAX; write+tests and bug fix re-checked on ULTRA.

### Why these settings (tuning notes)
- **All experts on CPU (`--n-cpu-moe 40`) + big batch (`-ub 4096`)**: VRAM is worth far more as batch size than as expert layers. ub 512→4096 = prompt 224→928 tok/s; one expert layer on GPU costs 0.42 GB for ~2.5% gen speed. ncmoe 32 overflowed VRAM into shared memory (very slow).
- **`--load-mode none`** (MAX): experts loaded once into RAM instead of RAM + file cache: +12% prompt speed, +2.3 GB RAM free. Startup ~25 s instead of 5 s.
- **`--spec-type ngram-mod`**: lossless speculative decoding from text already in context. Edits/rewrites +70% (32.7→55.6 tok/s), new code unchanged.
- **`-t 5`**: same speed as 6 or 12 threads, leaves a core free. Q8 KV cache: 128k context costs only ~1.7 GB (Qwen4 has full attention in just 10 of 40 layers).
- The 11 GB "engram" n-gram embedding table is only read a few rows per token, so it stays memory-mapped and never needs to fit in RAM.
- Qwen4 Q4_K_M is 33 GB and needs ~19 GB of RAM while running: with 6 GB+ of other apps open (e.g. a browser), Windows runs out of real memory and speed can halve. Use APPS then.
- **ULTRA = MTP speculative decoding** (`-md mtp-...Q4_0.gguf --spec-type draft-mtp,ngram-mod`): a small draft head guesses tokens, the model checks them: same output, +36-41% writing speed. It only fits with `-ub 2048` (ub 4096 + MTP = out of VRAM crash) and `--spec-draft-n-ubatch 1024` (frees ~300 MB, no speed loss). The Q8 head (2 GB) left only ~360 MB VRAM at 120k, so the Q4_0 head (1.1 GB) is used.
- A higher-quality Q5 model was considered for ULTRA but needs a 41 GB download and would leave only ~2-3 GB RAM; more thinking gave more quality per GB than a bigger quant would.

---

## Related: Qwen Chat (separate app, 2026-12-16)
A standalone chatbot on the same model lives in **`E:\QwenChat`** (repo: github.com/PhantomAnas/QwenChat-RTX5060). It's fully separate: own engine copy `qwenchat-server.exe`, port 8090, own SearXNG (8889) and web-tools server (8899), desktop shortcuts **Qwen Chat** / **Stop Qwen Chat**. Only the model files in `D:\AIModels\Qwen4` are shared.
Both can't run at once (RAM), so each launcher offers to stop the other's model first. `start-qwen.ps1` asks (Enter = stop Qwen Chat); the Qwen Chat launcher asks with a dialog.

---

## Files

| File | Purpose |
|---|---|
| `C:\LocalAI\work\bin\local-project.ps1` | Right-click "Open with Local AI": starts the server, prepares the folder, opens the separate instance |
| `C:\LocalAI\work\bin\code-local.cmd` | Same, from a terminal: `code-local [folder]` |
| `C:\LocalAI\work\bin\claude-local.cmd` | Terminal-only Claude on qwen (no VS Code) |
| `C:\LocalAI\work\bin\start-qwen.ps1` / `stop-qwen.cmd` | Start/stop only the model server (start asks which profile + thinking) |
| `C:\LocalAI\work\bin\models.json` | Model profiles and their tuned llama-server settings; `lean` section = tools hidden in lean mode |
| `C:\LocalAI\work\bin\lean-mode.ps1` + `lean-rules.md` | Turns lean mode on/off in the local Claude config only |
| `C:\LocalAI\work\bench\` | Benchmark, hard-eval and Claude Code A/B test scripts + results (see the tuning log) |
| `C:\LocalAI\work\backup\before-lean-mode-1216\` | Backups from before lean mode (settings.json, CLAUDE.md, launcher, docs) |
| `C:\LocalAI\work\backup\before-qwen4-launcher-1217\` | Backups from before the model-choice launcher (old start-qwen.ps1, claude-local settings/cmd) |
| `C:\LocalAI\work\bin\stop-local-ai.ps1` (+ `.cmd`, desktop shortcut) | Closes `[LOCAL AI]` windows, kills llama-server and the local tools, shows freed VRAM |
| `C:\LocalAI\work\vscode-localai\` | The separate VS Code instance (data + extensions) |
| `C:\LocalAI\work\claude-local\settings.json` | The qwen env vars (the ONLY place they live) |
| `C:\LocalAI\work\backup\before-separate-instance-1215\` | Backups from before the switch to a separate instance |

**Right-click menu (registry, HKCU only):**
- `HKCU\Software\Classes\Directory\shell\LocalAI` and `...\Directory\Background\shell\LocalAI` → runs `local-project.ps1`
  - Add: `C:\LocalAI\work\bin\add-right-click-menu.cmd`. Remove: `remove-right-click-menu.cmd`
- `HKCU\Software\Classes\Directory\shell\ClaudeOpus` and `...\Background\shell\ClaudeOpus` → `Code.exe --profile Default "%V"`
  - Remove: `C:\LocalAI\work\bin\remove-opus-right-click.cmd`

**Extras (optional, safe to remove):**
- Normal VS Code settings (`%APPDATA%\Code\User\settings.json`, backup `settings.json.before-profile-fix-1215`):
  - `"window.newWindowProfile": "Default"`
  - A terminal profile "Claude Local (Qwen)" (terminal dropdown next to +)
- "Local AI Button" extension (green icon, terminal-style local Claude). Source in `C:\LocalAI\work\local-ai-button`. Uninstall from Extensions if you don't use it.
- The old "Local AI" VS Code profile still exists but its settings are `{}`, so it's harmless.

---

## Issue history: what went wrong and how each problem was fixed (2026-12-15)

Five problems in the order they came up. Each one lists the symptom, the cause and the fix. Read this first if something similar happens again.

### Issue 1: Stuck on qwen, `/model opus` did nothing
**Symptom:** the Claude panel in normal VS Code kept answering as `qwen-local`. `/model opus`, `/model @opus` and `/model @claude-opus` all had no effect. The status showed `qwen-local · API Usage Billing`.

**What we checked first (and why it was misleading):**
- `echo $ANTHROPIC_MODEL` inside Claude printed `qwen-local`, and `env | grep -i anthropic` showed:
  ```
  ANTHROPIC_BASE_URL=http://127.0.0.1:8080
  ANTHROPIC_AUTH_TOKEN=local
  ANTHROPIC_MODEL / _DEFAULT_OPUS / _SONNET / _HAIKU / ANTHROPIC_SMALL_FAST_MODEL = qwen-local
  ```
- `netstat -ano | findstr :8080` → PID 19888 = `llama-server.exe`, the local model server.
- **Wrong turn 1:** we assumed these were Windows environment variables and tried `[Environment]::SetEnvironmentVariable(..., "", "User")`. That didn't help, because they were **never** set in Windows.
- **Wrong turn 2:** `cat "%USERPROFILE%/.claude/settings.json"` in Git Bash returned nothing, which looked like "no global .claude folder". That was a **false negative**, because Git Bash does not expand `%USERPROFILE%`. Use PowerShell `$env:USERPROFILE` instead.

**Real cause:**
1. The right-click entry "Open with Local AI" (`C:\LocalAI\work\bin\local-project.ps1`) opened VS Code with `--profile "Local AI"`.
2. That profile's settings had `claudeCode.environmentVariables` → `CLAUDE_CONFIG_DIR=C:\LocalAI\work\claude-local`.
3. `C:\LocalAI\work\claude-local\settings.json` holds the `env` block with all the `ANTHROPIC_*` → qwen values. That's where the vars came from.
4. VS Code then **kept using the Local AI profile** even for a normal "Open with Code". New windows reuse the last-used profile, and VS Code remembers a profile per folder.

**Found by:** `reg query HKCU\Software\Classes\Directory\Background\shell /s` revealed the right-click command, then reading `local-project.ps1` showed `code --profile "Local AI"`.

**Temporary fix that worked:**
```powershell
taskkill /F /IM Code.exe
code --profile "Default" "D:\GTA VI\Launchers"
```

### Issue 2: "Make normal open always give Opus" (first attempt, not enough)
**Fix tried:** added `"window.newWindowProfile": "Default"` to normal VS Code settings (backup `settings.json.before-profile-fix-1215`).

**Result:** helped for brand-new windows but **didn't stop** per-folder memory (`profileAssociations` in `%APPDATA%\Code\User\globalStorage\storage.json`). A folder opened once with Local AI would reopen in Local AI. We also added a right-click **"Open with Claude (Opus)"** (`Code.exe --profile Default "%V"`) to force folders back, but that still depended on you picking the right menu item.

### Issue 3: Wanted a qwen button inside the same VS Code window
**Request:** a second icon next to the Claude ✱ that opens the local model, like a cloned extension.

**What we did:** built a small extension of our own, "Local AI Button" (green icon, source in `C:\LocalAI\work\local-ai-button`). It opens `claude-local.cmd` in an editor tab. It was packaged into a `.vsix` with Python (the `vsce` packaging tool wasn't needed) and installed with `code --install-extension`.

**Problems along the way:**
- Windows PowerShell 5.1 `Set-Content -Encoding utf8` adds a **BOM** (hidden bytes at the start of the file), which can break `package.json`. Fixed by writing the files from Python without a BOM.
- PowerShell treats `[` `]` in file names such as `[Content_Types].xml` as wildcards, so `Set-Content` failed on that file. Fixed by writing it from Python.

**Result:** it worked, but it's the **terminal-style** Claude, not the graphical panel. You didn't like the look. A graphical panel in the same window would need cloning Anthropic's extension, which was rejected as fragile (it breaks on updates and risks mixing logins). The button is still installed but optional.

### Issue 4: Stopping local AI only closed VS Code; the server kept running
**Symptom:** closing the window left `llama-server.exe` running and still using about 7.5 GB VRAM and about 6 GB RAM.

**Fix:** extended the existing `C:\LocalAI\work\bin\stop-local-ai.ps1` (backup `.before-1215`). It now first closes only windows titled `[LOCAL AI]` (a normal close via `WM_CLOSE`, so unsaved files still prompt). It then kills llama-server, other llama tools, qwen-code/little-coder and the terminal local Claude. Added the desktop shortcut **"Stop Local AI"**. Tested by detecting the windows only, without closing or killing anything, before shipping.

### Issue 5: Same problem again: normal "Open with Code" opened Local AI
**Symptom:** after testing "Open with Local AI", a plain "Open with Code" opened Local AI again, even with the Issue 2 fixes.

**Root cause:** profiles live inside **one shared VS Code process**. Explorer's "Open with Code" hands the folder to the already-running VS Code, which can reuse the Local AI profile. No setting makes profiles fully reliable.

**Final fix: a separate VS Code instance (current setup):**
1. Created `C:\LocalAI\work\vscode-localai\data\User\settings.json` with the qwen `CLAUDE_CONFIG_DIR`, the `[LOCAL AI]` title, auto-update off and telemetry off.
2. Installed the Claude extension into that instance only:
   ```powershell
   code --user-data-dir "C:\LocalAI\work\vscode-localai\data" --extensions-dir "C:\LocalAI\work\vscode-localai\extensions" --install-extension anthropic.claude-code
   ```
3. Changed `local-project.ps1` and `code-local.cmd` to launch with `--user-data-dir ... --extensions-dir ... --new-window` instead of `--profile "Local AI"`. Also removed the `vscode://anthropic.claude-code/open` link, because that link would have opened in **normal** VS Code.
4. Emptied the old "Local AI" profile's settings to `{}`, so even if VS Code lands in it, it can never give qwen.
5. Backups are in `C:\LocalAI\work\backup\before-separate-instance-1215\`.
6. **Tested live:** the separate instance ran as its own process with the title `[LOCAL AI] - test-project`. The stop script closed it, and the normal VS Code (Opus) stayed untouched. You then confirmed it works.

### Lessons in one line each
- Qwen leaking into normal VS Code = a **VS Code profile/instance** problem, not Windows env vars.
- `echo $ANTHROPIC_MODEL` inside Claude shows what Claude *got*, not where it came from. Check `claudeCode.environmentVariables` and `CLAUDE_CONFIG_DIR\settings.json`.
- A running VS Code keeps its old environment. Always `taskkill /F /IM Code.exe` after changing env or settings.
- Explorer's "Open with Code" reuses the running VS Code. Only a separate `--user-data-dir` instance is truly isolated.
- In Git Bash, use `$USERPROFILE` or PowerShell, never `%USERPROFILE%`.
- Windows PowerShell 5.1 writes UTF-8 **with BOM**. Use Python or `[IO.File]::WriteAllText` for JSON and extension files.

---

## Debugging checklist

**Normal VS Code shows qwen / `/model opus` doesn't work:**
1. Check the window title. If it says `[LOCAL AI]`, you're in the local window; open normally instead.
2. In the normal Claude panel, run `! echo $ANTHROPIC_MODEL $CLAUDE_CONFIG_DIR`. Both should be **empty**.
3. If they're not empty, find the source (PowerShell):
   ```powershell
   Select-String -Path "$env:APPDATA\Code\User\settings.json","$env:APPDATA\Code\User\profiles\*\settings.json","$env:USERPROFILE\.claude\settings*.json" -Pattern "ANTHROPIC|qwen|8080|CLAUDE_CONFIG_DIR"
   [Environment]::GetEnvironmentVariables('User').Keys | Where-Object { $_ -like 'ANTHROPIC*' }
   ```
   Remove any hit. Qwen settings must only be in `C:\LocalAI\work\claude-local`.
4. Fully restart VS Code, because a running VS Code keeps old env:
   ```powershell
   taskkill /F /IM Code.exe
   code --profile Default "D:\GTA VI\Launchers"
   ```
5. Optionally run `/login` and `/model opus` in the panel.

**Local AI window doesn't answer / errors:**
1. Is the server up? Open `http://127.0.0.1:8080/health` in a browser, or run `netstat -ano | findstr :8080`.
2. If it's not up, run `C:\LocalAI\work\bin\start-qwen.ps1` and read `C:\LocalAI\work\logs\llama-server.log`. Usual causes are not enough VRAM/RAM (close the game) or a missing model file.
3. Check the separate instance still has the Claude extension:
   ```powershell
   code --user-data-dir "C:\LocalAI\work\vscode-localai\data" --extensions-dir "C:\LocalAI\work\vscode-localai\extensions" --list-extensions
   ```
   If it's missing, reinstall it by adding `--install-extension anthropic.claude-code` to the same command.

**Which VS Code processes are running?**
```powershell
Get-CimInstance Win32_Process -Filter "Name='Code.exe'" | Where-Object { $_.CommandLine -notmatch '--type=' } | Select-Object ProcessId, CommandLine
```
Processes with `vscode-localai` in the command line belong to the Local AI instance; all others are normal VS Code.

**Harmless warning in local Claude:** `CLAUDE_CODE_AUTO_COMPACT_WINDOW="65536" ... treats it as the 100k minimum`. It comes from `C:\LocalAI\work\claude-local\settings.json`; you can ignore it.

---

## Rules learned
- Never set `ANTHROPIC_*` vars system-wide or in normal VS Code settings. They go only in `C:\LocalAI\work\claude-local\settings.json`.
- Keep local AI in the separate instance, not a profile.
- Don't clone the official Claude extension. It's fragile, it breaks on updates and it can mix up logins.
- Git Bash doesn't expand `%USERPROFILE%`. Use PowerShell (`$env:USERPROFILE`) when checking paths, or you'll get false "not found" results.
