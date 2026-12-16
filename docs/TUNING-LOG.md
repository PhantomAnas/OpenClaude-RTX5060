# Qwen4 local setup: tuning log and data (2026-12-16)

What was done, what was measured, and what to know before changing anything.
How to *use* the setup is in [SETUP.md](SETUP.md). This file is the engineering record.

PC: Ryzen 5 5600 (6c/12t), 32 GB DDR4-3200, RTX 5060 8 GB (~1 GB used by Windows), Win 11.
Drives: C: SATA SSD, D: NVMe (models + games), E:/F:/G: one 2 TB HDD. **I: = USB HDD: never use it.**

---

## 1. Summary of the final state

| Item | Value |
|---|---|
| Model | Qwen4-35B-A3B Q4_K_M, 3 parts, `D:\AIModels\Qwen4\` (SHA-256 verified) |
| ULTRA extra | `D:\AIModels\Qwen4\mtp-Qwen4-35B-A3B-Q4_0.gguf` (MTP draft head, 1.1 GB, SHA a0ffbc98…) |
| Server | `C:\LocalAI\llama-cuda\llama-server.exe` (llama.cpp b13171, CUDA), port 8080, alias `qwen-local`, `--jinja` |
| Launcher | `C:\LocalAI\work\bin\start-qwen.ps1`: asks profile (1 MAX / 2 APPS / 3 ULTRA), thinking (h/l/o), lean (y/n) |
| Settings | `C:\LocalAI\work\bin\models.json` (the only place to tune) |
| Default | ULTRA + thinking high (`C:\LocalAI\work\logs\last-profile.txt` = `3\|h`); lean ON |
| Claude context | 131072 (`CLAUDE_CODE_MAX_CONTEXT_TOKENS`, `CLAUDE_CODE_AUTO_COMPACT_WINDOW`) |
| Removed | Qwen3.6 IQ3 (worse at the same speed), old model copies on C: and E:, MTP Q8 head |
| Normal Claude (Opus) | untouched: no ANTHROPIC/qwen keys in `%USERPROFILE%\.claude` or `%APPDATA%\Code` |

## 2. The model (why it behaves as it does)

- Arch `qwen4exp`: 40 layers, MoE with 256 experts and 8 active (~3B active), a hybrid of SSM and attention. Full attention runs only every 4th layer (10 layers), with compressed attention plus an indexer. Trained context is 1M.
- Size 30.6 GiB:
  - experts 16.88 GiB
  - `token_embd` + **engram** table (`per_layer_token_embd`, n-gram embeddings) 11.23 GiB
  - attention/SSM 1.47 GiB
  - output head 0.51 GiB
- The engram table is read only a few rows per token. It stays memory-mapped and never needs to fit in RAM, so in practice the model needs ~19 GB RAM, not 31.
- KV cache (q8_0) is cheap because only 10 layers hold full attention. 128k costs ~1.36 GB KV + 0.34 GB indexer ≈ **1.7 GB VRAM**, so every extra 64k costs ~0.85 GB.
- Chat template thinking control: `enable_thinking`, `reasoning_effort` = off/low/high/xhigh (default high).
  - **`reasoning_effort: "off"` gives HTTP 500** ("Conflicting thinking settings: enable_thinking=true with reasoning_effort=off"). Use `--reasoning off` (server) or `enable_thinking:false`.
- **llama-server's `/v1/messages` (Anthropic API) ignores Claude Code's `thinking` parameter.** Disabled, enabled and absent all behaved identically, so thinking can only be set at server start, which is why it's in the launcher.

## 3. Profiles (from models.json)

Common: `-ngl 99 --flash-attn on -np 1 -ctk q8_0 -ctv q8_0 --temp 0.6 --top-p 0.95 --top-k 20 --min-p 0`, `-c 131072`, `--n-cpu-moe 40` (all experts on CPU).

| Profile | Extra args | Prompt read | Writing | At 120k | Peak VRAM | RAM free |
|---|---|---|---|---|---|---|
| 1 MAX | `-b/-ub 4096 -t 5 --cache-ram 2048 --load-mode none --spec-type ngram-mod` | ~994 tok/s (927 @120k) | ~33 tok/s | 30 | 6.86 GB | ~7 GB |
| 2 APPS | `-b/-ub 2048 -t 4 --cache-ram 1024 --spec-type ngram-mod` (mmap on) | ~583 | ~33-38 | - | 5.1 GB | reclaimable |
| 3 ULTRA | `-b/-ub 2048 -t 5 --cache-ram 2048 --load-mode none -md mtp-…Q4_0.gguf --spec-draft-n-ubatch 1024 --spec-type draft-mtp,ngram-mod` | ~633 | **46.3** | 38.3 | 7.31-7.50 GB | ~5 GB (3.3 min @120k) |

Editing existing code with ngram-mod: 55.6 tok/s vs 32.7 without (MAX).

## 4. Experiments and what they showed

**VRAM budget**
- `--n-cpu-moe 32` (8 expert layers on GPU) overflowed into Windows *shared GPU memory*, which is very slow. One expert layer costs 0.42 GB VRAM for only ~2.5% gen speed.
- VRAM is worth far more as batch size: prompt speed was **224 → 612 → 928 tok/s** for ub 512 → 2048 → 4096.

**Threads:** `-t 5` = `-t 6` = `-t 12` in speed, so 5 is used and one core stays free.

**mmap:** `--load-mode none` loads experts once into RAM (no file-cache copy): +12% prompt speed, +2.3 GB RAM free; startup ~25 s instead of 5 s.

**RAM pressure:**
- A 6 GB "hog" (simulating apps) dropped free RAM to ~0.25 GB on MAX. MAX needs heavy apps closed; APPS lets Windows reclaim.
- Edge open = gen speed fell to 12-14 tok/s at one point.
- Model on NVMe because page re-reads under pressure are far faster than on SATA/HDD.

**MTP (ULTRA):**
- Q8 head + ub4096: crash at load (cudaMalloc 1.2 GB MTP compute buffer)
- Q4_0 + ub4096: cublas OOM at runtime
- MTP on CPU (`-ngld 0`): only 22 tok/s
- **Working:** Q4_0 head + ub2048 + `--spec-draft-n-ubatch 1024` (saves ~300 MB, no speed loss); writing +36-41%
- The Q8 head left only ~360 MB VRAM at 120k.

**Why not Q5:** a 41 GB download, and it would leave only ~2-3 GB RAM. More thinking gives more quality per GB.

**192k context** only fits APPS; 128k is the recommended maximum.

**Hard eval** (6 coding tasks with hidden tests + 4 trick questions, 1 run each, 16k token cap):

| Model / thinking | Score | Tokens | Time | Rate |
|---|---|---|---|---|
| Qwen4 off | 8/10 | 7.8k | 258 s | 30.1 |
| Qwen4 low | 9/10 | 22.2k | 725 s | 30.6 |
| Qwen4 high | 9/10 | 28.2k | 925 s | 30.5 |
| Qwen4 xhigh | 8/10 | 39.9k | 1302 s | 30.6 |
| Qwen3.6 IQ3 off | 6/10 | 14.6k | 419 s | 34.9 |
| Qwen3.6 IQ3 on | 5/10 | 116.7k | 3345 s | 34.9 (overthinks; hit cap on 5 tasks) |

The rate is flat across levels, so **time differences are reasoning tokens, not a bottleneck.**

Server-side thinking check (answer 190):
- high: 87 chars of thinking, ✓
- low: 49 chars, ✓
- off: 0 chars, answered 175 ✗

**Claude Code tests (MAX, thinking high), all passed:**
- write module + tests: 61 s
- edit: 31 s
- multi-file research: 26 s
- run + fix bug: 24 s
- 100k-token full read: 178 s, needle found

On ULTRA, write passed in 66 s and bug fix in 29 s.

**Stop Local AI desktop shortcut** (`C:\LocalAI\work\bin\stop-local-ai.cmd`): VRAM went 6207 → 326 MB, and normal VS Code stayed open.

## 5. Claude Code token overhead and lean mode

Claude Code sends a big fixed prompt (system prompt + tool definitions + CLAUDE.md) with **every** request. On the local model that costs prompt-reading time and context space.

**Measured fixed prompt** (`claude-local -p "Reply with exactly: OK" --output-format json`, `usage` input + cache tokens):

| Config | Tokens |
|---|---|
| Default (23 tools) | 20,432 |
| `--disallowedTools WebSearch WebFetch NotebookEdit` | 19,455 |
| + Task/Agent | 17,616 |
| **Lean** (`permissions.deny` of 13 tools + lean rules) | **9,451** |

`permissions.deny` in settings.json removes a tool from the prompt in the same way `--disallowedTools` does, and it also works in VS Code.

**Lean mode (`C:\LocalAI\work\bin\lean-mode.ps1 on|off|status`, asked by the launcher, default ON)** only changes the local config in `C:\LocalAI\work\claude-local`:

- `settings.json`
  - `permissions.deny` hides tools listed in `models.json` → `lean.deny`: WebSearch, NotebookEdit, Cron*, Enter/ExitWorktree, ScheduleWakeup, Workflow, ReportFindings, ListAgents, SendMessage, Monitor.
  - Adds `env.BASH_MAX_OUTPUT_LENGTH=15000`.
- `CLAUDE.md` gets a block between `<!-- lean:start -->` and `<!-- lean:end -->`, taken from `bin\lean-rules.md`:
  - when only part of a big file is needed, grep first
  - read whole files in large chunks
  - no re-reads
  - short command output
  - don't paste code back
- Off removes exactly those entries. It was tested as a round trip: the files are identical to the backup, with no BOM.

Tools that stay: Agent, Bash, Edit, Glob, Grep, Read, Skill, TaskStop, Write and **WebFetch**.
- WebFetch **works** locally: Claude Code fetches the page on this PC.
- WebSearch is an Anthropic server-side tool. Through llama-server it "succeeds" with **zero results**, so hiding it loses nothing.

**A/B test** (`C:\LocalAI\work\bench\ab\ab.py`: fresh fixtures every run, graded by independent hidden checks, ULTRA + thinking high):

| Task | Lean off: pass / time / input tokens | Lean on: pass / time / input tokens |
|---|---|---|
| write module + tests | 2/2, 40 s, 64k | 3/3, 75 s (59-102), 46k |
| edit class | 2/2, 39 s, 104k | 2/2, 40 s, 53k |
| multi-file research | 2/2, 26 s, 62k | 2/2, 26 s, 28k |
| run + fix bug | 2/2, 30 s, 104k | 2/2, 24 s, 47k |
| full read of 6171-line file | 2/2, 374 s (266-483), 361k | 2/2, 232 s, 236k (final rules) |

Input tokens are summed over all turns.

- **Quality was the same:** 10/10 with lean off and 13/13 with lean on. Each lean-on result was checked by the same hidden tests.
- **Normal tasks used about half the input tokens.** Time was the same or faster; the write-task times vary with how much the model writes.
- The first version of the read rule ("read only that part") made one full-file read take 15 small chunks. It was reworded to "whole file = large chunks", and both re-tests then took 4-5 turns.
- What lean gives up: the model can no longer use Cron, Worktree, Monitor, Workflow or NotebookEdit tools. None of them were used in any local test.

Results: `C:\LocalAI\work\bench\ab\results-2026-12-16.jsonl`.

## 6. Pitfalls hit (don't repeat)

- **PowerShell variables are case-insensitive:**
  - `$running` (health) and `$Running` (path) were the same variable, so the launcher restarted the model needlessly and created stray files `C:\Qwen4\True`/`False`. The variable is now `$isUp`.
  - PS 5.1 `Set-Content`/`Out-File` write a BOM or ANSI. Use `[IO.File]::WriteAllText(path, text, (New-Object Text.UTF8Encoding $false))` for JSON that Claude reads.
- **Benchmark pitfalls:**
  - A raw completion (no chat template) made the model loop on `</instruction>`; benchmark with chat-formatted prompts.
  - In bench.py, `ptoks=0` means load-only.
- **Killing processes:** a PowerShell kill-by-command-line pattern matched its own process and killed itself. Build the pattern at runtime.
- **Monitor tool:** it expires after 30 min and kills piped jobs. Run long jobs as background Bash and `tail -F` the log.
- **Windows memory numbers:** "Private bytes" for llama-server are inflated by CUDA reservations (8 GB shown, 0.4 GB real host buffer). mmap pages count as working set.
- **Launcher output:** the menu has to go to stderr (`1>&2` in `claude-local.cmd`), otherwise `claude-local -p --output-format json` output is polluted.
- **`C:\LocalAI\work\claude-local\.claude.json`:** it has duplicate keys (path case differences), so PowerShell `ConvertFrom-Json` fails on it. Don't parse it with PS.

## 7. Where things are / how to rerun tests

| What | Where |
|---|---|
| Bench harness (speed, VRAM/RAM watchdog) | `C:\LocalAI\work\bench\bench\bench.py` + `run.sh` (config lines `name\|ptoks\|npred\|args\|hogGiB`), `hog.py` (RAM pressure) |
| Hard eval | `C:\LocalAI\work\bench\evals\evals.py` (env `HARD=1`, `MAX_TOKENS`), `hard_tasks.py`, `validate_hard.py` (reference solutions) |
| Claude Code tests | `C:\LocalAI\work\bench\cctest\run_tests.sh`; lean A/B: `C:\LocalAI\work\bench\ab\ab.py <label> <y\|n>` (fresh fixtures + independent checks) |
| Backups | `C:\LocalAI\work\backup\before-qwen4-launcher-1217\`, `...\before-lean-mode-1216\` |

The bench harness needs a Python with the `gguf` package only for the model-inspection scripts (`meta.py`, `sizes.py`). The benchmarks themselves use only the standard library and talk to llama-server over HTTP.
**Rule:** run benchmarks only with other apps closed, watch VRAM shared memory and free RAM live, and stop early if VRAM > 7.8 GB or RAM free < 1.5 GB.

## 8. Ideas not done yet

- llama.cpp chatbot (queued).
- ~~Web search~~ **done 2026-12-16:** SearXNG (`C:\LocalAI\work\searxng` + `searxng-venv` + `searxng-settings.yml`, installer `bin\install-searxng.ps1`) + MCP server `C:\LocalAI\work\mcp\web_search_mcp.py` (stdlib only, auto-starts SearXNG on 127.0.0.1:8888, ~90 MB), registered only in `C:\LocalAI\work\claude-local\.claude.json` as `local-web-search`. Windows fixes: Linux templates with `:` in file names are excluded (git can't check them out, so the tarball is used); `pwd` stand-in in the venv. End-to-end test on APPS: search → WebFetch → correct answer, 3 turns, 147 s incl. model start.
- Brave/browser-control web access (queued idea): only needed for JS-heavy sites now.
- Public GitHub repo of this setup (queued). Scrub personal paths and email; no model files, only download links + SHA-256.
