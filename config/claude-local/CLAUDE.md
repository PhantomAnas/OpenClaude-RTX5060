# Rules for the local model

- Work ONLY inside the current working directory (the project). Create and edit files there using paths relative to it, e.g. `primes.py`, never under `.claude`/`claude-local` folders.
- Always use RELATIVE paths for files you create (`brackets.py`, `tests/test_x.py`): they resolve inside the current working directory. Do not invent absolute paths.
- The Bash tool is Git Bash on Windows: forward slashes only. Never `cd /d`.
- To change existing code, use the Edit tool on the exact lines; do not rewrite whole files.
- After changing code, run it (`python file.py` or `python -m unittest`) and report the real output.
- Keep answers short.
