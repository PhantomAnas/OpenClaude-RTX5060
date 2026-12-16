"""Minimal MCP server (stdio, standard library only) that gives Claude Code a `web_search` tool backed by a
local SearXNG instance (free, no API key, runs on this PC). Starts SearXNG by itself if it isn't running.

Layout it expects (relative to this file's parent folder, e.g. C:\\LocalAI\\work):
  searxng\\              SearXNG source        (install-searxng.ps1 sets this up)
  searxng-venv\\         its Python venv
  searxng-settings.yml  its settings (127.0.0.1:8888, json output on)
Register (local Claude config only):  see README "Web search".
"""
import json, os, subprocess, sys, time, urllib.parse, urllib.request

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
URL = os.environ.get('SEARXNG_URL', 'http://127.0.0.1:8888')
SX_DIR = os.path.join(BASE, 'searxng')
SX_PY = os.path.join(BASE, 'searxng-venv', 'Scripts', 'python.exe')
SX_SETTINGS = os.path.join(BASE, 'searxng-settings.yml')
SX_LOG = os.path.join(BASE, 'logs', 'searxng.log')

TOOL = {
    'name': 'web_search',
    'description': ('Search the web (local SearXNG metasearch: Google/Bing/DuckDuckGo/Brave/Wikipedia...). '
                    'Returns titles, URLs and short snippets. To read a result in full, call WebFetch on its URL. '
                    'Use for current facts, docs, error messages, versions/releases.'),
    'inputSchema': {
        'type': 'object',
        'properties': {
            'query': {'type': 'string', 'description': 'Search query'},
            'max_results': {'type': 'integer', 'minimum': 1, 'maximum': 10, 'default': 6},
            'time_range': {'type': 'string', 'enum': ['day', 'week', 'month', 'year'],
                           'description': 'Only recent results (optional)'},
        },
        'required': ['query'],
    },
}


def _get(path, timeout=15):
    with urllib.request.urlopen(URL + path, timeout=timeout) as r:
        return r.read()


def _up():
    try:
        _get('/healthz', timeout=2); return True
    except Exception:
        return False


def _start_searxng():
    if not os.path.exists(SX_PY):
        raise RuntimeError(f'SearXNG is not installed ({SX_PY} missing). Run install-searxng.ps1.')
    os.makedirs(os.path.dirname(SX_LOG), exist_ok=True)
    env = dict(os.environ, SEARXNG_SETTINGS_PATH=SX_SETTINGS, PYTHONIOENCODING='utf-8')
    flags = 0x00000008 | 0x00000200 | 0x08000000  # DETACHED_PROCESS | NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    log = open(SX_LOG, 'ab')
    subprocess.Popen([SX_PY, '-m', 'searx.webapp'], cwd=SX_DIR, env=env, stdin=subprocess.DEVNULL,
                     stdout=log, stderr=log, creationflags=flags, close_fds=True)
    for _ in range(60):  # first start compiles/loads engines: give it up to ~30 s
        time.sleep(0.5)
        if _up(): return
    raise RuntimeError(f'SearXNG did not start in 30 s; see {SX_LOG}')


def search(query, max_results=6, time_range=None):
    if not _up(): _start_searxng()
    q = {'q': query, 'format': 'json', 'safesearch': 0}
    if time_range: q['time_range'] = time_range
    data = json.loads(_get('/search?' + urllib.parse.urlencode(q), timeout=25))
    results = data.get('results', [])[:max(1, min(int(max_results), 10))]
    lines = []
    for i, r in enumerate(results, 1):
        snippet = ' '.join((r.get('content') or '').split())[:300]
        lines.append(f"{i}. {r.get('title', '').strip()}\n   {r.get('url', '')}\n   {snippet}")
    for a in data.get('answers', [])[:1]:
        lines.insert(0, 'Answer: ' + (a if isinstance(a, str) else str(a.get('answer', a)))[:300])
    if not lines:
        dead = ', '.join(sorted({e[0] for e in data.get('unresponsive_engines', [])}))
        return 'No results.' + (f' Unresponsive engines: {dead}' if dead else '')
    return '\n'.join(lines)


def reply(id_, result=None, error=None):
    msg = {'jsonrpc': '2.0', 'id': id_}
    if error: msg['error'] = error
    else: msg['result'] = result
    sys.stdout.write(json.dumps(msg) + '\n'); sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line: continue
        try: req = json.loads(line)
        except ValueError: continue
        method, id_ = req.get('method'), req.get('id')
        if id_ is None: continue  # notifications (initialized, cancelled, ...)
        p = req.get('params') or {}
        if method == 'initialize':
            reply(id_, {'protocolVersion': p.get('protocolVersion', '2025-06-18'),
                        'capabilities': {'tools': {}},
                        'serverInfo': {'name': 'local-web-search', 'version': '1.0'}})
        elif method == 'tools/list':
            reply(id_, {'tools': [TOOL]})
        elif method == 'tools/call':
            args = p.get('arguments') or {}
            if p.get('name') != 'web_search':
                reply(id_, error={'code': -32602, 'message': 'unknown tool'}); continue
            try:
                text, err = search(args.get('query', ''), args.get('max_results', 6), args.get('time_range')), False
            except Exception as e:
                text, err = f'Search failed: {e}', True
            reply(id_, {'content': [{'type': 'text', 'text': text}], 'isError': err})
        elif method == 'ping':
            reply(id_, {})
        else:
            reply(id_, error={'code': -32601, 'message': f'method not found: {method}'})


if __name__ == '__main__':
    main()
