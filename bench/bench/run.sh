#!/bin/bash
# usage: run.sh configs.txt   (each line: name|ptoks|npred|server args|hogGiB(optional))
cd "$(dirname "$0")"
BASE="--jinja -ngl 99 --flash-attn on -np 1"
( while true; do sleep 15; [ -f live.txt ] && echo "LIVE $(cat live.txt)"; done ) & LP=$!
while IFS='|' read -r name pt np args hog; do
  [ -z "$name" ] && continue; [[ "$name" == \#* ]] && continue
  HP=""
  if [ -n "$hog" ]; then ../venv/Scripts/python.exe -I hog.py "$hog" & HP=$!; sleep 12; fi
  echo "START $name (hog=${hog:-0}GiB): $args"
  ../venv/Scripts/python.exe -I bench.py "$name" "$pt" "$np" -- $BASE $args 2>&1 | sed 's/"sample".*//'
  [ -n "$HP" ] && kill $HP 2>/dev/null
done < "$1"
kill $LP; rm -f live.txt; echo "BATCH DONE"
