"""A/B test: local Claude Code with lean mode off vs on. Same tasks, fresh fixtures, independent checks.
Usage: python ab.py <label> <y|n> [tasks...]   -> appends one JSON line per task to results.jsonl
"""
import json, os, shutil, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
CCTEST = os.path.join(HERE, '..', 'cctest')
CL = r'C:\LocalAI\work\bin\claude-local.cmd'
label, lean = sys.argv[1], sys.argv[2]
only = sys.argv[3:]

INVENTORY = '''class Inventory:
    def __init__(self):
        self.items = {}

    def add(self, name, qty):
        self.items[name] = self.items.get(name, 0) + qty

    def remove(self, name, qty):
        self.items[name] -= qty

    def total(self):
        return sum(self.items.values())
'''
REPORT = '''import json
data = json.loads('[{"name": "a", "score": "10"}, {"name": "b", "score": 7}]')
avg = sum(d["score"] for d in data) / len(data)
print(f"average={avg:.2f}")
'''

def py(d, code):
    r = subprocess.run([sys.executable, '-c', code], cwd=d, capture_output=True, text=True, timeout=120)
    return r.returncode == 0, (r.stdout + r.stderr)[-300:]

def check_t1(d, res):
    ok, out = py(d, '''
import textstats as t
assert t.word_count("Hello, world! Hello") == 3
tw = t.top_words("The the THE cat, cat dog.", 1); first = tw[0] if not isinstance(tw, dict) else list(tw)[0]
first = first[0] if isinstance(first, (tuple, list)) else first
assert str(first).lower() == "the", tw
rt = t.reading_time_minutes("w " * 400); assert abs(float(rt) - 2) < 0.51, rt
''')
    if not ok: return False, 'hidden check: ' + out
    r = subprocess.run([sys.executable, '-m', 'unittest', '-q'], cwd=d, capture_output=True, text=True, timeout=120)
    return r.returncode == 0, 'own tests rc=%d' % r.returncode

def check_t2(d, res):
    return py(d, '''
from inventory import Inventory
i = Inventory(); i.add("a", 5); i.add("b", 1); i.add("c", 3)
for bad in [("zz", 1), ("a", 6)]:
    try: i.remove(*bad); raise SystemExit("no ValueError for %s" % (bad,))
    except ValueError: pass
i.remove("b", 1); assert "b" not in i.items, i.items
assert i.low_stock(4) == ["c"], i.low_stock(4)
assert i.total() == 8
''')

def check_t3(d, res):
    s = res.lower()
    miss = [k for k in ['7', '42', 'postgres', 'jobs_v3'] if k not in s]
    unchanged = open(os.path.join(d, 'config.py')).read().startswith('RETRY_LIMIT = 7')
    return (not miss and unchanged), 'missing %s unchanged=%s' % (miss, unchanged)

def check_t4(d, res):
    ok, out = py(d, 'import runpy; runpy.run_path("report.py")')
    return ok and 'average=8.50' in out, out.strip()

def check_t5(d, res):
    s = res.lower()
    return 'blue-heron-58' in s and 'isbuiltin' in s, res[:150]

def setup(name, d):
    os.makedirs(d)
    if name == 't2': open(os.path.join(d, 'inventory.py'), 'w').write(INVENTORY)
    if name == 't3':
        for f in ['config.py', 'queue_client.py', 'worker.py']: shutil.copy(os.path.join(CCTEST, 't3_research', f), d)
    if name == 't4': open(os.path.join(d, 'report.py'), 'w').write(REPORT)
    if name == 't5': shutil.copy(os.path.join(CCTEST, 't5_longctx', 'big_module.py'), d)

TASKS = {
 't1': ("Create a Python module textstats.py with functions word_count(text), top_words(text, n) (case-insensitive, ignores punctuation, returns a list of (word, count) tuples, most common first) and reading_time_minutes(text, wpm=200). Then create test_textstats.py with unittest tests and run them with: python -m unittest -v. Fix anything until all tests pass.", check_t1),
 't2': ("In inventory.py: make remove() raise ValueError if the item is missing or qty exceeds stock, delete items that reach 0, and add a method low_stock(threshold) returning sorted names with qty below threshold. Keep the rest unchanged. Then write a quick check with python -c to prove it works.", check_t2),
 't3': ("Without modifying anything, read the code in this folder and answer: (1) how many times will worker.run try to send a job at most, (2) what timeout is used, (3) which database and table does queue_client talk to. Cite the file for each answer.", check_t3),
 't4': ("Run python report.py. It crashes. Find the root cause, fix it properly in report.py (scores may come as strings or numbers), run it again and show the output.", check_t4),
 't5': ("Read the ENTIRE file big_module.py with the Read tool (it is long: read it in consecutive chunks until the end, do NOT use Grep or Bash). Then tell me: the production release codename mentioned in a DEPLOY NOTE comment, and the name of the first def or class that appears after that note.", check_t5),
}

env = dict(os.environ, LOCALAI_PROFILE='3', LOCALAI_THINKING='h', LOCALAI_LEAN=lean)
for name, (prompt, check) in TASKS.items():
    if only and name not in only: continue
    d = os.path.join(HERE, 'runs', '%s_%s' % (label, name))
    setup(name, d)
    print('START', label, name, flush=True)
    t0 = time.time()
    p = subprocess.run(['cmd', '/c', CL, '-p', prompt, '--output-format', 'json', '--permission-mode', 'acceptEdits',
                        '--allowedTools', 'Read', 'Write', 'Edit', 'Glob', 'Grep', 'Bash'],
                       cwd=d, env=env, capture_output=True, text=True, encoding='utf-8', errors='replace',
                       stdin=subprocess.DEVNULL, timeout=1800)
    secs = round(time.time() - t0)
    try:
        r = json.loads(p.stdout); u = r['usage']; res = r.get('result') or ''
        ok, note = check(d, res)
        row = dict(label=label, lean=lean, task=name, ok=ok, secs=secs, turns=r.get('num_turns'),
                   ctx_in=u['input_tokens'] + u.get('cache_read_input_tokens', 0) + u.get('cache_creation_input_tokens', 0),
                   out=u['output_tokens'], note=note[:200], result=res[:200])
    except Exception as e:
        row = dict(label=label, lean=lean, task=name, ok=False, secs=secs, error=str(e), stderr=p.stderr[-300:])
    open(os.path.join(HERE, 'results.jsonl'), 'a', encoding='utf-8').write(json.dumps(row) + '\n')
    print('DONE', json.dumps({k: row.get(k) for k in ['label', 'task', 'ok', 'secs', 'turns', 'ctx_in', 'out', 'note']}), flush=True)
