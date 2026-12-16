<!-- lean:start (added by start-qwen.ps1 lean mode; removed when lean is off) -->
# Token saving (lean mode)
- When you only need part of a big file, Grep for it first, then Read that part (offset/limit). When you need a whole file, read it in as few calls as possible (large chunks). Don't Read a file again if it hasn't changed since you last read it.
- Keep command output short: add `-q`, `| tail -n 40` or `| head -n 40` when output may be long.
- Don't paste file contents or long code into replies; the user sees your edits. A few lines at the end are enough.
<!-- lean:end -->
