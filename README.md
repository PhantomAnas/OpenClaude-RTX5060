# OpenClaude-RTX5060

Run **Claude Code** (the VS Code extension / CLI) on a **local Qwen4-35B-A3B** model with llama.cpp. The setup is tuned for a mid-range Windows PC with an **8 GB GPU and 32 GB RAM**, and gets 128k context, ~46 tok/s writing, and fully offline coding.

> Unofficial personal setup, not affiliated with or endorsed by Anthropic. "Claude" and "Claude Code" are Anthropic's trademarks. This repo only points Claude Code at a local server through its documented `ANTHROPIC_BASE_URL` setting.

Tested hardware: **Ryzen 5 5600 (6c/12t), 32 GB DDR4-3200, RTX 5060 8 GB, Windows 11, model on NVMe.**

## What you get

- **A separate "Local AI" VS Code window** (title starts with `[LOCAL AI]`) whose Claude Code panel talks to the local model. Your normal VS Code and normal Claude Code login and settings are **never touched**: the local window uses its own `--user-data-dir` and `CLAUDE_CONFIG_DIR`.
- **A launcher** that asks three things when it starts (Enter = default):
  1. **Profile:** `1` MAX (fastest prompt reading), `2` APPS (leaves RAM/VRAM for other apps), `3` **ULTRA** (fastest writing, MTP speculative decoding, the default)
  2. **Thinking:** `h` high (default), `l` low, `o` off
  3. **Lean mode** (default on): cuts Claude Code's fixed prompt from **20.4k to 9.5k tokens per request**, with the same test pass rate
- **Stop Local AI:** one click frees all VRAM/RAM (closes only the `[LOCAL AI]` window).
- **Benchmarks and tests** used to tune all of this, so you can re-tune for your own PC.

## Results on the test PC

| Profile | Prompt read | Writing | At 120k context | Peak VRAM | RAM left |
|---|---|---|---|---|---|
| 1 MAX | ~1000 tok/s | ~33 tok/s | 30 tok/s | 6.9 GB | ~7 GB |
| 2 APPS | ~580 tok/s | ~33-38 tok/s | - | 5.1 GB | reclaimable |
| 3 ULTRA | ~630 tok/s | **~46 tok/s** | 38 tok/s | 7.5 GB | ~5 GB |

**Quality:** 6 hard coding tasks graded by hidden tests, plus 4 trick questions:

| Thinking | Score | Time |
|---|---|---|
| off | 8/10 | 258 s |
| low | 9/10 | 725 s |
| high | 9/10 | 925 s |

Generation rate stays flat across thinking levels (~30 tok/s on MAX), so the extra time is thinking, not a bottleneck.

**Claude Code tasks:** all of these pass:
- write a module with tests
- edit a class
- multi-file research
- run and fix a bug
- read a 100k-token file in full

Lean mode A/B: 13/13 vs 10/10 passed, ~50% fewer input tokens, same or faster.

All numbers, experiments and failed attempts are in **[docs/TUNING-LOG.md](docs/TUNING-LOG.md)**.

## Install

**Needs:** Windows 10/11, NVIDIA GPU with 8 GB VRAM, 32 GB RAM, ~35 GB free disk (NVMe strongly recommended), [VS Code](https://code.visualstudio.com/), Python 3 (only for benchmarks).

1. **llama.cpp (CUDA build).** Download from [llama.cpp releases](https://github.com/ggml-org/llama.cpp/releases): `llama-bXXXXX-bin-win-cuda-13.x-x64.zip` + `cudart-llama-bin-win-cuda-13.x-x64.zip`. Unzip both into `C:\LocalAI\llama-cuda\`. Tested with build b13171 / CUDA 13.5.
2. **Model** (~33 GB, from [ggml-org/Qwen4-35B-A3B-GGUF](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF)). The download is resumable and checks SHA-256:
   ```powershell
   powershell -ExecutionPolicy Bypass -File download\download_qwen4.ps1 -Dir D:\AIModels\Qwen4
   ```
   For the ULTRA profile, also get the MTP draft head (1.1 GB):
   ```powershell
   curl.exe -L -C - -o D:\AIModels\Qwen4\mtp-Qwen4-35B-A3B-Q4_0.gguf https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF/resolve/main/mtp-Qwen4-35B-A3B-Q4_0.gguf
   ```
3. **Install the scripts.** Your normal Claude Code is untouched; change the folders if yours differ:
   ```powershell
   powershell -ExecutionPolicy Bypass -File install.ps1 -WorkDir C:\LocalAI\work -ModelDir D:\AIModels\Qwen4 -LlamaDir C:\LocalAI\llama-cuda -RightClickMenu -DesktopShortcut
   ```
   This copies the scripts to `<WorkDir>\bin`, adds that folder to your user PATH, creates the local Claude config and the separate VS Code instance, and installs the Claude Code extension into that instance.

## Use

| Want | Do |
|---|---|
| Local AI in VS Code | Right-click a folder → **Open with Local AI** (Win 11: "Show more options"), or `code-local <folder>` |
| Local AI in a terminal | `claude-local` (all normal Claude Code flags work, e.g. `claude-local -p "..."`) |
| Skip the questions | `start-qwen -Profile 3 -Thinking h -Lean y`, or env `LOCALAI_PROFILE` / `LOCALAI_THINKING` / `LOCALAI_LEAN` |
| Free GPU/RAM (e.g. before gaming) | Desktop shortcut **Stop Local AI**, or `stop-local-ai` |
| Lean mode by hand | `lean-mode.ps1 on\|off\|status` |

**Which profile:**
- huge files or prompts → **MAX**
- long answers, big code writing → **ULTRA**
- browser or other apps open → **APPS**

MAX and ULTRA need heavy apps closed. With a browser open, Windows runs out of real memory and speed can halve.

## Web search (free, local, optional)

Claude Code's built-in WebSearch doesn't work through llama-server. Instead, this repo adds a **`web_search` tool** backed by **[SearXNG](https://github.com/searxng/searxng)**, an open-source metasearch engine that runs on your PC. It needs no API key and has no limits.
- The connector, `mcp/web_search_mcp.py`, is a small MCP server written with the Python standard library only.
- It starts SearXNG on `127.0.0.1:8888` by itself the first time the model searches. SearXNG uses ~90 MB of RAM, and **Stop Local AI** stops it.
- The model then reads pages with the built-in **WebFetch**, which does work locally.

```powershell
powershell -ExecutionPolicy Bypass -File C:\LocalAI\work\bin\install-searxng.ps1
```
This downloads a pinned SearXNG version, creates a venv and installs its requirements, adds a small `pwd` stand-in because SearXNG imports this Linux-only module, and writes a settings file with a random secret key. No Docker or WSL is needed.

Then register the tool **for the local Claude only**, so your normal Claude Code is not affected:
```powershell
$env:CLAUDE_CONFIG_DIR = 'C:\LocalAI\work\claude-local'
& (Get-ChildItem "$env:USERPROFILE\.vscode\extensions\anthropic.claude-code-*\resources\native-binary\claude.exe", 'C:\LocalAI\work\vscode-localai\extensions\anthropic.claude-code-*\resources\native-binary\claude.exe' -ErrorAction SilentlyContinue | Select-Object -Last 1).FullName mcp add --scope user local-web-search -- python C:\LocalAI\work\mcp\web_search_mcp.py
```
Tested: asked for the newest llama.cpp build, the model ran a search, opened the GitHub releases page and answered correctly with the source (3 turns).

## Adapting to other hardware

All settings live in **`scripts/models.json`**. The levers that mattered most:

- **`--n-cpu-moe 40`** keeps all experts on the CPU. On 8 GB, VRAM is worth more as batch size than as expert layers. One expert layer costs 0.42 GB for only ~2.5% speed.
- **`-ub`** (batch size) drives prompt speed: 512 → 224 tok/s, 2048 → 612, 4096 → 928. Use the biggest that fits. **Watch for Windows "shared GPU memory"**: overflow there is very slow, and a CUDA OOM can crash instead.
- **Context costs ~0.85 GB VRAM per 64k** (q8_0 KV; only 10 of 40 layers have full attention). If you change `-c`, also change `CLAUDE_CODE_MAX_CONTEXT_TOKENS` / `CLAUDE_CODE_AUTO_COMPACT_WINDOW` in `claude-local\settings.json`.
- **`--load-mode none`** gives +12% prompt speed and saves 2.3 GB RAM, but startup is slower.
- **`--spec-type ngram-mod`** is free and lossless: +70% speed when editing code.
- **MTP draft head:** +36-41% writing speed. It needs ~1.5 GB VRAM, so use `-ub 2048` and `--spec-draft-n-ubatch 1024`.
- 12 GB+ GPU: try `-ub 4096` with MTP, or some expert layers on GPU (`--n-cpu-moe 36`). 64 GB RAM: a Q5/Q6 quant should fit.

Re-measure with the scripts in `bench/` (see [docs/TUNING-LOG.md](docs/TUNING-LOG.md) §7). Run them with other apps closed and watch VRAM/RAM live.

## Gotchas this setup already handles

- llama-server ignores Claude Code's own thinking toggle, so thinking is set when the server starts (`--reasoning-effort low`, `--reasoning off`). Don't send `reasoning_effort: "off"` to Qwen4: the chat template throws an error.
- `CLAUDE_CODE_ATTRIBUTION_HEADER=0` is required, otherwise the prompt cache is invalidated every turn.
- Claude Code's built-in **WebSearch** returns nothing through llama-server, so lean mode hides it; use the SearXNG `web_search` tool above. **WebFetch** works, because pages are fetched locally.
- The launcher menu prints to stderr, so `claude-local -p --output-format json` stays clean.

## Repo layout

| Path | What |
|---|---|
| `scripts/` | Launchers: `start-qwen.ps1` (menu), `models.json` (all settings), `lean-mode.ps1`, `claude-local.cmd`, `code-local.cmd`, `local-project.ps1`, `stop-local-ai.ps1`, right-click menu |
| `config/` | Local Claude Code config (`settings.json`, `CLAUDE.md`) and the separate VS Code instance's settings |
| `download/` | Resumable, checksum-verified model downloader |
| `mcp/` | `web_search_mcp.py`: local web search tool (SearXNG) |
| `docs/SETUP.md` | How the pieces fit, issue history, debugging checklist |
| `docs/TUNING-LOG.md` | All measurements, experiments and pitfalls |
| `bench/` | Speed benchmark with VRAM/RAM watchdog, hard eval, Claude Code A/B tests + raw results |

`bench/cctest/t5_longctx/big_module.py` is derived from CPython's `inspect.py` (PSF License) and is used only as a long test file.

## License

MIT: see [LICENSE](LICENSE). Model weights, llama.cpp and Claude Code are under their own licenses and are not included.
