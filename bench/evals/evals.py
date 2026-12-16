"""Small quality benchmark: 6 coding tasks (checked by hidden tests) + 2 reasoning questions.
Usage: python -I evals.py <label> '<chat_template_kwargs json>'   (server must be running on :8080)
Appends results to results.jsonl next to this file and prints one line per task."""
import json, os, re, subprocess, sys, tempfile, time, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
URL = "http://127.0.0.1:8080/v1/chat/completions"

CODE_TASKS = [
    ("duration", "Write a Python function parse_duration(s: str) -> int that converts strings like '1h30m', '45s', "
     "'2d3h', '1h 5m 10s' (spaces optional, units d/h/m/s, each unit at most once, any order) into total seconds. "
     "Raise ValueError for empty strings, unknown units, repeated units, a number without a unit, or a unit without a number.",
     """
assert parse_duration('1h30m') == 5400
assert parse_duration('45s') == 45
assert parse_duration('2d3h') == 183600
assert parse_duration('1h 5m 10s') == 3910
assert parse_duration('10s1m') == 70
for bad in ['', 'h', '5x', '1h1h', '3']:
    try: parse_duration(bad); raise SystemExit('no error for %r' % bad)
    except ValueError: pass
"""),
    ("intervals", "Write a Python function merge_intervals(intervals) that merges overlapping or touching closed "
     "intervals given as a list of [start, end] pairs (possibly unsorted, possibly with start > end which must be "
     "normalized) and returns a sorted list of merged [start, end] lists.",
     """
assert merge_intervals([]) == []
assert merge_intervals([[1,3],[2,6],[8,10],[15,18]]) == [[1,6],[8,10],[15,18]]
assert merge_intervals([[1,4],[4,5]]) == [[1,5]]
assert merge_intervals([[5,1],[0,0]]) == [[0,0],[1,5]]
assert merge_intervals([[6,8],[1,9],[2,4]]) == [[1,9]]
"""),
    ("calc", "Write a Python function evaluate(expr: str) -> float that evaluates arithmetic expressions with + - * /, "
     "parentheses, unary minus, decimals and spaces, with correct precedence and left associativity. "
     "Do NOT use eval/exec/ast. Raise ZeroDivisionError on division by zero and ValueError on malformed input.",
     """
assert evaluate('1 + 2 * 3') == 7
assert evaluate('(1 + 2) * 3') == 9
assert evaluate('10 - 4 - 3') == 3
assert evaluate('8 / 4 / 2') == 1
assert evaluate('-3 + 5') == 2
assert evaluate('-(2 + 3) * 2') == -10
assert evaluate('2 * -3') == -6
assert abs(evaluate('1.5 * 4') - 6) < 1e-9
try: evaluate('1 / 0'); raise SystemExit('no zerodiv')
except ZeroDivisionError: pass
for bad in ['1 +', '(1 + 2', '1 2', '']:
    try: evaluate(bad); raise SystemExit('no error for %r' % bad)
    except ValueError: pass
"""),
    ("kdistinct", "Write a Python function longest_k_distinct(s: str, k: int) -> str returning the longest substring of s "
     "with at most k distinct characters (the leftmost one if there are ties). Return '' if k <= 0 or s is empty.",
     """
assert longest_k_distinct('eceba', 2) == 'ece'
assert longest_k_distinct('aa', 1) == 'aa'
assert longest_k_distinct('abcadcacacaca', 3) == 'cadcacacaca'
assert longest_k_distinct('abc', 0) == ''
assert longest_k_distinct('', 3) == ''
assert longest_k_distinct('abaccc', 2) == 'accc'
assert longest_k_distinct('ab', 5) == 'ab'
"""),
    ("toposort", "Write a Python function topo_sort(deps: dict) -> list where deps maps each node to a list of nodes it "
     "depends on (dependencies must come first). Nodes that only appear as dependencies are included too. "
     "Among nodes that are ready at the same time, output them in alphabetical order. Raise ValueError on a cycle.",
     """
assert topo_sort({'b': ['a'], 'c': ['b'], 'a': []}) == ['a', 'b', 'c']
assert topo_sort({'d': ['b', 'c'], 'b': ['a'], 'c': ['a']}) == ['a', 'b', 'c', 'd']
assert topo_sort({'x': [], 'y': []}) == ['x', 'y']
assert topo_sort({'z': ['m']}) == ['m', 'z']
try: topo_sort({'a': ['b'], 'b': ['a']}); raise SystemExit('no cycle error')
except ValueError: pass
"""),
    ("lru", "Write a Python class LRUCache(capacity) with get(key) returning the value or -1, and put(key, value), "
     "evicting the least recently used item when over capacity. get and put both count as use. O(1) per operation.",
     """
c = LRUCache(2)
c.put(1, 1); c.put(2, 2)
assert c.get(1) == 1
c.put(3, 3)
assert c.get(2) == -1
c.put(4, 4)
assert c.get(1) == -1 and c.get(3) == 3 and c.get(4) == 4
c.put(3, 33); c.put(5, 5)
assert c.get(4) == -1 and c.get(3) == 33
"""),
]
QA_TASKS = [
    ("count", "How many integers from 1 to 1000 inclusive are divisible by 3 or by 5, but not by 15? "
     "End your answer with a line 'ANSWER: <number>'.", "401"),
    ("closure", "What does this Python code print?\n```python\nfs = [lambda: i for i in range(3)]\n"
     "gs = [lambda i=i: i for i in range(3)]\nprint([f() for f in fs] + [g() for g in gs])\n```\n"
     "End your answer with a line 'ANSWER: <exact printed output>'.", "[2, 2, 2, 0, 1, 2]"),
]


if os.environ.get("HARD"):
    sys.path.insert(0, HERE)
    from hard_tasks import CODE as CODE_TASKS, QA as QA_TASKS
MAX_TOKENS = int(os.environ.get("MAX_TOKENS", "8000"))


def chat(prompt, kwargs, max_tokens=None):
    max_tokens = max_tokens or MAX_TOKENS
    body = {"model": "qwen-local", "messages": [{"role": "user", "content": prompt}], "max_tokens": max_tokens,
            "temperature": 0.6, "top_p": 0.95, "top_k": 20, "chat_template_kwargs": kwargs}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=1800) as r:
        out = json.loads(r.read())
    m = out["choices"][0]["message"]
    return (m.get("content") or ""), (m.get("reasoning_content") or ""), out["usage"]["completion_tokens"], time.time() - t0


def run_code(answer, tests):
    blocks = re.findall(r"```(?:python)?\n(.*?)```", answer, re.S)
    if not blocks: return False, "no code block"
    code = max(blocks, key=len) + "\n\n" + tests + "\nprint('PASS')\n"
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
        f.write(code); path = f.name
    try:
        p = subprocess.run([sys.executable, "-I", path], capture_output=True, text=True, timeout=20)
        ok = "PASS" in p.stdout
        return ok, "" if ok else (p.stderr.strip().splitlines() or [p.stdout.strip()])[-1][:120]
    except subprocess.TimeoutExpired:
        return False, "timeout"
    finally:
        os.unlink(path)


def main():
    label, kwargs = sys.argv[1], json.loads(sys.argv[2])
    total_ok = total_tok = total_t = 0
    rows = []
    for name, prompt, tests in CODE_TASKS:
        ans, think, toks, dt = chat(prompt + " Reply with the code in one ```python block (no tests needed).", kwargs)
        ok, why = run_code(ans, tests)
        rows.append((name, ok, toks, dt, len(think), why))
    for name, prompt, expected in QA_TASKS:
        ans, think, toks, dt = chat(prompt, kwargs)
        m = re.findall(r"ANSWER:\s*(.+)", ans)
        got = m[-1].strip().strip("`") if m else ""
        ok = got.replace(" ", "") == expected.replace(" ", "")
        rows.append((name, ok, toks, dt, len(think), "" if ok else f"got {got[:40]!r}"))
    for name, ok, toks, dt, th, why in rows:
        total_ok += ok; total_tok += toks; total_t += dt
        print(f"  {label:14} {name:10} {'PASS' if ok else 'FAIL'} {toks:5} tok {dt:6.1f}s think={th:5}ch {why}", flush=True)
    summary = {"label": label, "kwargs": kwargs, "passed": total_ok, "of": len(rows),
               "tokens": total_tok, "secs": round(total_t, 1), "rows": rows}
    print(f"SUMMARY {label}: {total_ok}/{len(rows)} passed, {total_tok} tokens, {total_t:.0f}s total", flush=True)
    with open(os.path.join(HERE, "results.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(summary) + "\n")


if __name__ == "__main__":
    main()
