"""Checks the hard-task tests against my own reference solutions (so a failure means the model, not the test)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from hard_tasks import CODE

REF = {}
REF["glob"] = r'''
def glob_match(p, t):
    toks = []; i = 0
    while i < len(p):
        c = p[i]
        if c == '\\' and i + 1 < len(p): toks.append(('lit', p[i+1])); i += 2
        elif c == '*': toks.append(('star',)); i += 1
        elif c == '?': toks.append(('any',)); i += 1
        elif c == '[':
            j = p.find(']', i + 2 if i + 1 < len(p) and p[i+1] == '!' else i + 1)
            if j == -1: toks.append(('lit', '[')); i += 1; continue
            body = p[i+1:j]; neg = body.startswith('!')
            if neg: body = body[1:]
            items = []; k = 0
            while k < len(body):
                if k + 2 < len(body) and body[k+1] == '-': items.append((body[k], body[k+2])); k += 3
                else: items.append((body[k], body[k])); k += 1
            toks.append(('set', neg, items)); i = j + 1
        else: toks.append(('lit', c)); i += 1
    def one(tok, ch):
        if tok[0] == 'any': return True
        if tok[0] == 'lit': return tok[1] == ch
        hit = any(a <= ch <= b for a, b in tok[2]); return hit != tok[1]
    n = len(t); cur = {0}
    for tok in toks:
        if tok[0] == 'star':
            m = min(cur) if cur else None
            cur = set(range(m, n + 1)) if m is not None else set()
        else:
            cur = {k + 1 for k in cur if k < n and one(tok, t[k])}
    return n in cur
'''
REF["json"] = r'''
def parse_json(s):
    i = 0
    def ws():
        nonlocal i
        while i < len(s) and s[i] in ' \t\n\r': i += 1
    def val():
        nonlocal i
        ws()
        if i >= len(s): raise ValueError
        c = s[i]
        if c == '{':
            i += 1; d = {}; ws()
            if i < len(s) and s[i] == '}': i += 1; return d
            while True:
                ws()
                if i >= len(s) or s[i] != '"': raise ValueError
                k = string(); ws()
                if i >= len(s) or s[i] != ':': raise ValueError
                i += 1; d[k] = val(); ws()
                if i < len(s) and s[i] == ',': i += 1; continue
                if i < len(s) and s[i] == '}': i += 1; return d
                raise ValueError
        if c == '[':
            i += 1; a = []; ws()
            if i < len(s) and s[i] == ']': i += 1; return a
            while True:
                a.append(val()); ws()
                if i < len(s) and s[i] == ',': i += 1; continue
                if i < len(s) and s[i] == ']': i += 1; return a
                raise ValueError
        if c == '"': return string()
        for w, v in (('true', True), ('false', False), ('null', None)):
            if s.startswith(w, i): i += len(w); return v
        return number()
    def string():
        nonlocal i
        i += 1; out = []
        while True:
            if i >= len(s): raise ValueError
            c = s[i]
            if c == '"': i += 1; return ''.join(out)
            if ord(c) < 0x20: raise ValueError
            if c == '\\':
                i += 1
                if i >= len(s): raise ValueError
                e = s[i]
                m = {'"': '"', '\\': '\\', '/': '/', 'b': '\b', 'f': '\f', 'n': '\n', 'r': '\r', 't': '\t'}
                if e in m: out.append(m[e]); i += 1
                elif e == 'u':
                    h = s[i+1:i+5]
                    if len(h) != 4 or any(x not in '0123456789abcdefABCDEF' for x in h): raise ValueError
                    cp = int(h, 16); i += 5
                    if 0xD800 <= cp < 0xDC00 and s[i:i+2] == '\\u':
                        lo = int(s[i+2:i+6], 16)
                        if 0xDC00 <= lo < 0xE000: cp = 0x10000 + ((cp - 0xD800) << 10) + (lo - 0xDC00); i += 6
                    out.append(chr(cp))
                else: raise ValueError
            else: out.append(c); i += 1
    def number():
        nonlocal i
        st = i
        if i < len(s) and s[i] == '-': i += 1
        if i >= len(s) or not s[i].isdigit(): raise ValueError
        if s[i] == '0': i += 1
        else:
            while i < len(s) and s[i].isdigit(): i += 1
        isf = False
        if i < len(s) and s[i] == '.':
            i += 1; isf = True
            if i >= len(s) or not s[i].isdigit(): raise ValueError
            while i < len(s) and s[i].isdigit(): i += 1
        if i < len(s) and s[i] in 'eE':
            i += 1; isf = True
            if i < len(s) and s[i] in '+-': i += 1
            if i >= len(s) or not s[i].isdigit(): raise ValueError
            while i < len(s) and s[i].isdigit(): i += 1
        t = s[st:i]
        return float(t) if isf else int(t)
    v = val(); ws()
    if i != len(s): raise ValueError
    return v
'''
REF["justify"] = r'''
def full_justify(words, width):
    lines = []; cur = []; ln = 0
    for w in words:
        if cur and ln + len(cur) + len(w) > width: lines.append(cur); cur = []; ln = 0
        cur.append(w); ln += len(w)
    lines.append(cur); out = []
    for idx, l in enumerate(lines):
        if idx == len(lines) - 1 or len(l) == 1: out.append(' '.join(l).ljust(width)); continue
        sp = width - sum(map(len, l)); g = len(l) - 1; s = ''
        for j, w in enumerate(l[:-1]): s += w + ' ' * (sp // g + (1 if j < sp % g else 0))
        out.append(s + l[-1])
    return out
'''
REF["power"] = r'''
def calc(expr):
    toks = []; i = 0
    while i < len(expr):
        c = expr[i]
        if c == ' ': i += 1
        elif c.isdigit() or c == '.':
            j = i
            while j < len(expr) and (expr[j].isdigit() or expr[j] == '.'): j += 1
            try: toks.append(float(expr[i:j]))
            except ValueError: raise ValueError
            i = j
        elif expr.startswith('**', i): toks.append('**'); i += 2
        elif c in '+-*/()': toks.append(c); i += 1
        else: raise ValueError
    pos = 0
    def peek(): return toks[pos] if pos < len(toks) else None
    def take():
        nonlocal pos
        if pos >= len(toks): raise ValueError
        pos += 1; return toks[pos-1]
    def expr_():
        v = term()
        while peek() in ('+', '-'):
            v = v + term() if take() == '+' else v - term()
        return v
    def term():
        v = unary()
        while peek() in ('*', '/'):
            op = take(); r = unary()
            if op == '*': v *= r
            else:
                if r == 0: raise ZeroDivisionError
                v /= r
        return v
    def unary():
        if peek() == '-': take(); return -unary()
        if peek() == '+': take(); return unary()
        return power()
    def power():
        b = atom()
        if peek() == '**': take(); return b ** unary()
        return b
    def atom():
        t = take()
        if isinstance(t, float): return t
        if t == '(':
            v = expr_()
            if take() != ')': raise ValueError
            return v
        raise ValueError
    v = expr_()
    if pos != len(toks): raise ValueError
    return v
'''
REF["dijkstra"] = r'''
import heapq
def shortest_path(edges, start, goal):
    g = {}
    for u, v, w in edges:
        g.setdefault(u, {}); g.setdefault(v, {})
        g[u][v] = min(w, g[u].get(v, w)); g[v][u] = min(w, g[v].get(u, w))
    if start == goal: return (0, [start])
    pq = [(0, [start])]; best = {}
    while pq:
        c, p = heapq.heappop(pq); n = p[-1]
        if n == goal: return (c, p)
        if n in best: continue
        best[n] = c
        for m, w in g.get(n, {}).items():
            if m not in best: heapq.heappush(pq, (c + w, p + [m]))
    return (None, [])
'''
REF["ratelimit"] = r'''
from collections import deque
class SlidingWindowLimiter:
    def __init__(self, limit, window): self.limit, self.window, self.d = limit, window, {}
    def allow(self, key, now):
        q = self.d.setdefault(key, deque())
        while q and q[0] <= now - self.window: q.popleft()
        if len(q) < self.limit: q.append(now); return True
        return False
'''

ok = True
for name, _, tests in CODE:
    try:
        exec(REF[name] + "\n" + tests, {}); print("ref OK  ", name)
    except BaseException as e:
        ok = False; print("ref FAIL", name, repr(e))
# QA answers, computed
import math
n, e2, e3 = 100, 0, 0
k = 2
while k <= n: e2 += n // k; k *= 2
k = 3
while k <= n: e3 += n // k; k *= 3
print("zeros:", min(e2 // 2, e3), "(expect 48)")
a = [[0] * 2] * 2; a[0][0] = 1; b = a[:]; b[1] = [5, 5]; b[0][1] = 7; print("aliasing:", a, b)
from itertools import product
print("coins:", sum(any(s[i] == s[i+1] == 'H' for i in range(5)) for s in product('HT', repeat=6)), "/ 64 (expect 43)")
print("clock: overlaps every 12/11 h ->", math.ceil(24 / (12 / 11) - 1e-9), "(expect 22)")
sys.exit(0 if ok else 1)
