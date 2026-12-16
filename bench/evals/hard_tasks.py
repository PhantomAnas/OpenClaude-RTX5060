"""Hard eval tasks: specs + hidden tests. Each task: (name, prompt, tests)."""

CODE = [
    ("glob", "Write a Python function glob_match(pattern: str, text: str) -> bool WITHOUT using re or fnmatch. "
     "Pattern syntax: '*' matches any sequence (including empty), '?' matches exactly one char, "
     "'[abc]' / '[a-z]' match one char from a set or range (ranges and single chars can be mixed, e.g. '[a-cx]'), "
     "'[!...]' negates the set, and backslash escapes the next character so it is matched literally (e.g. '\\\\*'). "
     "An unclosed '[' is matched as a literal '['. The whole text must match. Must be efficient: no exponential "
     "backtracking (a pattern like 'a*a*a*a*a*b' against 'a'*40 must return quickly).",
     r"""
import time
assert glob_match('*.py', 'main.py') and not glob_match('*.py', 'main.pyc')
assert glob_match('?at', 'cat') and not glob_match('?at', 'at')
assert glob_match('[a-c]x', 'bx') and not glob_match('[a-c]x', 'dx')
assert glob_match('[a-cx]1', 'x1') and glob_match('[!0-9]z', 'az') and not glob_match('[!0-9]z', '5z')
assert glob_match('\\*lit', '*lit') and not glob_match('\\*lit', 'xlit')
assert glob_match('a[b', 'a[b') and glob_match('', '') and glob_match('*', '') and not glob_match('?', '')
assert glob_match('*a*b*c*', 'xxaxxbxxcxx') and not glob_match('*a*b*c*', 'xxcxxbxxa')
t = time.time(); assert not glob_match('a*a*a*a*a*a*a*b', 'a' * 40); assert time.time() - t < 1.0
"""),
    ("json", "Write a Python function parse_json(s: str) WITHOUT using the json module (or eval/ast). Support objects, "
     "arrays, strings with escapes (\\\" \\\\ \\/ \\b \\f \\n \\r \\t and \\uXXXX including surrogate pairs), numbers "
     "(ints, negative, fractions, exponents; return int when there is no fraction/exponent, else float), true, false, "
     "null, and whitespace. Raise ValueError for any invalid input, including trailing garbage, trailing commas, "
     "leading zeros like 012, single quotes, and unescaped control characters inside strings.",
     r"""
assert parse_json('{"a": [1, 2.5, -3e2, true, false, null], "b": {"c": "x\\ny"}}') == {'a': [1, 2.5, -300.0, True, False, None], 'b': {'c': 'x\ny'}}
assert parse_json(' "\\u00e9\\ud83d\\ude00" ') == 'é\U0001F600'
assert parse_json('0') == 0 and isinstance(parse_json('10'), int) and isinstance(parse_json('1e2'), float)
assert parse_json('[]') == [] and parse_json('{}') == {} and parse_json('-0.5') == -0.5
for bad in ['', '[1,]', '{"a":1,}', '012', "'x'", '[1] x', '{"a" 1}', '"a\tb"', 'tru', '1.', '-', '"\\x"', '[1 2]']:
    try: parse_json(bad); raise SystemExit('no error for %r' % bad)
    except ValueError: pass
"""),
    ("justify", "Write a Python function full_justify(words: list[str], width: int) -> list[str] that formats words into "
     "lines of exactly `width` characters. Pack as many words per line as fit (single spaces minimum). Distribute "
     "extra spaces as evenly as possible; if they don't divide evenly, the leftmost gaps get more. A line with a "
     "single word is left-justified and padded with spaces on the right. The LAST line is left-justified (single "
     "spaces between words) and padded on the right. Assume every word fits in width.",
     r"""
assert full_justify(["This", "is", "an", "example", "of", "text", "justification."], 16) == ["This    is    an", "example  of text", "justification.  "]
assert full_justify(["What","must","be","acknowledgment","shall","be"], 16) == ["What   must   be", "acknowledgment  ", "shall be        "]
assert full_justify(["a","b","c","d","e"], 3) == ["a b", "c d", "e  "]
assert full_justify(["hello"], 8) == ["hello   "]
assert full_justify(["ab","c","de","fgh"], 7) == ["ab c de", "fgh    "]
"""),
    ("power", "Write a Python function calc(expr: str) -> float that evaluates expressions with + - * / ** "
     "and parentheses, decimals and spaces, WITHOUT eval/exec/ast. Rules: ** binds tighter than unary minus and is "
     "right-associative (so -2**2 == -4 and 2**3**2 == 512), but a unary minus is allowed in an exponent "
     "(2**-1 == 0.5). * and / are left-associative. Raise ValueError on malformed input and ZeroDivisionError on "
     "division by zero.",
     r"""
assert calc('-2**2') == -4 and calc('2**3**2') == 512 and calc('2**-1') == 0.5
assert calc('(-2)**2') == 4 and calc('2*3**2') == 18 and calc('100/10/5') == 2
assert calc('--3') == 3 and calc('1 - -1') == 2 and abs(calc('0.1*3') - 0.3) < 1e-9
assert calc('-(1+2)**2') == -9
try: calc('1/0'); raise SystemExit('no zerodiv')
except ZeroDivisionError: pass
for bad in ['2**', '*2', '(1', '1)', '2 3', '']:
    try: calc(bad); raise SystemExit('no error for %r' % bad)
    except ValueError: pass
"""),
    ("dijkstra", "Write a Python function shortest_path(edges, start, goal) where edges is a list of (u, v, weight) "
     "UNDIRECTED edges with non-negative integer weights and nodes are strings. Return (cost, path) with the minimum "
     "total cost; among equal-cost paths return the lexicographically smallest path (compare the lists of node "
     "names). If goal is unreachable return (None, []). If start == goal return (0, [start]). Parallel edges may "
     "exist (use the cheapest).",
     r"""
E = [('a','b',1),('b','d',1),('a','c',1),('c','d',1),('d','e',5),('a','e',7)]
assert shortest_path(E, 'a', 'd') == (2, ['a','b','d'])
assert shortest_path(E, 'a', 'e') == (7, ['a','b','d','e'])
assert shortest_path(E, 'e', 'a') == (7, ['e','a'])
assert shortest_path([('x','y',3),('x','y',1)], 'x', 'y') == (1, ['x','y'])
assert shortest_path(E, 'a', 'zz') == (None, [])
assert shortest_path(E, 'c', 'c') == (0, ['c'])
E2 = [('s','b',1),('b','t',1),('s','a',1),('a','t',1),('s','t',2)]
assert shortest_path(E2, 's', 't') == (2, ['s','a','t'])
"""),
    ("ratelimit", "Write a Python class SlidingWindowLimiter(limit: int, window: float) with a method allow(key: str, "
     "now: float) -> bool. A request is allowed if fewer than `limit` requests for that key were ALLOWED in the "
     "half-open interval (now - window, now]. Rejected requests do not count. Timestamps per key are "
     "non-decreasing. Different keys are independent. Memory per key must stay bounded by `limit`.",
     r"""
r = SlidingWindowLimiter(2, 10)
assert r.allow('u', 0) and r.allow('u', 1) and not r.allow('u', 5)
assert not r.allow('u', 9.99) and r.allow('u', 10) and not r.allow('u', 10.5)
assert r.allow('u', 11) and r.allow('v', 11) and r.allow('v', 11) and not r.allow('v', 11)
r2 = SlidingWindowLimiter(1, 5)
assert r2.allow('k', 0) and not r2.allow('k', 4) and not r2.allow('k', 4.999) and r2.allow('k', 5)
"""),
]

QA = [
    ("zeros", "How many trailing zeros does 100! have when written in base 12? "
     "End your answer with a line 'ANSWER: <number>'.", "48"),
    ("aliasing", "What does this Python code print?\n```python\na = [[0] * 2] * 2\na[0][0] = 1\nb = a[:]\nb[1] = [5, 5]\n"
     "b[0][1] = 7\nprint(a, b)\n```\nEnd your answer with a line 'ANSWER: <exact printed output>'.",
     "[[1, 7], [1, 7]] [[1, 7], [5, 5]]"),
    ("coins", "A fair coin is flipped 6 times. What is the probability of getting at least two heads in a row "
     "somewhere in the sequence? Give it as a reduced fraction. End your answer with a line 'ANSWER: <a/b>'.", "43/64"),
    ("clock", "A clock's hour and minute hands overlap at 12:00. How many times do they overlap in the 24 hours "
     "starting at 12:00:00 noon (count noon itself, but not the next noon)? End with 'ANSWER: <number>'.", "22"),
]
