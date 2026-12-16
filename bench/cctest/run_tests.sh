#!/bin/bash
# Runs Claude Code (LOCAL config via claude-local.cmd) on each test; prints one result line per test.
cd "$(dirname "$0")"
CL="C:/LocalAI/work/bin/claude-local.cmd"
run() {  # name, prompt
  local name="$1" prompt="$2" t0=$(date +%s)
  echo "START $name"
  ( cd "$name" && cmd //c "$CL" -p "$prompt" --output-format json --permission-mode acceptEdits \
      --allowedTools "Read" "Write" "Edit" "Glob" "Grep" "Bash" < /dev/null > ../$name.json 2> ../$name.err )
  local rc=$?
  python -c "
import json,sys
try:
    r=json.load(open('$name.json',encoding='utf-8'))
    print('DONE $name rc=$rc secs=$(( $(date +%s) - t0 )) turns=%s err=%s :: %s' % (r.get('num_turns'), r.get('is_error'), (r.get('result') or '')[:300].replace(chr(10),' ')))
except Exception as e:
    print('DONE $name rc=$rc FAILED to parse output:', e, open('$name.err',errors='replace').read()[-300:].replace(chr(10),' '))
"
}
run t1_write "Create a Python module textstats.py with functions word_count(text), top_words(text, n) (case-insensitive, ignores punctuation) and reading_time_minutes(text, wpm=200). Then create test_textstats.py with unittest tests and run them with: python -m unittest -v. Fix anything until all tests pass."
run t2_edit "In inventory.py: make remove() raise ValueError if the item is missing or qty exceeds stock, delete items that reach 0, and add a method low_stock(threshold) returning sorted names with qty below threshold. Keep the rest unchanged. Then write a quick check with python -c to prove it works."
run t3_research "Without modifying anything, read the code in this folder and answer: (1) how many times will worker.run try to send a job at most, (2) what timeout is used, (3) which database and table does queue_client talk to. Cite the file for each answer."
run t4_bugfix "Run python report.py. It crashes. Find the root cause, fix it properly in report.py (scores may come as strings or numbers), run it again and show the output."
run t5_longctx "Read the ENTIRE file big_module.py with the Read tool (it is long: read it in consecutive chunks until the end, do NOT use Grep or Bash). Then tell me: the production release codename mentioned in a DEPLOY NOTE comment, and the name of the first def or class that appears after that note."
echo "ALL TESTS DONE"
