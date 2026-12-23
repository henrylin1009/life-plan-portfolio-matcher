"""The door of the online version: one password for everybody, and limits on how often things are asked. Nothing is written to disk."""
import hashlib, hmac, html, os, sys, threading, time, urllib.parse
from collections import defaultdict, deque
WORD = os.environ.get('SITE_PASSWORD', '').strip(); LONG = 12*3600       # a browser stays known this long
SEEN = defaultdict(deque); LOCK = threading.Lock()
# what: (how many, in how many seconds), for one person and for the whole site
LIMIT = {'enter': [(8, 60), (60, 86400)], 'any': [(300, 60)], '/api/ready': [(30, 60), (600, 86400)], '/api/chat': [(10, 60), (80, 86400)], '/api/start': [(10, 60), (80, 86400)]}
SITE = {'enter': [(40, 60)], '/api/chat': [(20, 60), (400, 86400)], '/api/start': [(20, 60), (500, 86400)]}
def ready():
    if len(WORD) < 8: sys.exit('沒有設網頁密碼，不開。')
def sign(t): return hmac.new(hashlib.sha256(b'igm'+WORD.encode()).digest(), str(t).encode(), 'sha256').hexdigest()
def who(h): return (h.headers.get('X-Forwarded-For') or h.client_address[0]).split(',')[-1].strip()      # the last one is written by Google, the others can be made up
def known(h):
    """Has this browser given the password?"""
    for c in (h.headers.get('Cookie') or '').split(';'):
        k, _, v = c.strip().partition('='); t, _, s = v.partition('.')
        if k == 'igm' and t.isdigit() and len(t) < 12 and int(t) > time.time() and hmac.compare_digest(s.encode(), sign(t).encode()): return True
    return False
def many(key, rules):
    """Is this once too often? Counts it when it is not."""
    now = time.time(); q = SEEN[key]
    while q and q[0] < now-max(s for _, s in rules): q.popleft()
    if any(sum(t > now-s for t in q) >= n for n, s in rules): return True
    q.append(now); return False
def busy(h, path):
    with LOCK:
        if len(SEEN) > 5000:
            for k in [k for k, q in SEEN.items() if not q or q[-1] < time.time()-86400]: del SEEN[k]
        me = who(h)
        if many(('any', me), LIMIT['any']): return '太快了，請等一分鐘再試。'
        if path in LIMIT and many((path, me), LIMIT[path]): return '今天或這一分鐘用得太多了，請晚一點再試。'
        if path in SITE and many((path, ''), SITE[path]): return '現在太多人在用，請晚一點再試。'
def page(h, text='', code=200):
    body = f'''<!doctype html><html lang="zh-Hant-TW"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>請輸入密碼</title><link rel="icon" href="data:,">
<style>body{{margin:0;min-height:100dvh;display:grid;place-items:center;background:#ffd35c;color:#121816;font:18px/1.6 system-ui,"PingFang TC",sans-serif}}form{{width:min(88vw,360px)}}h1{{font-size:34px;line-height:1.2;margin:0 0 8px}}input,button{{box-sizing:border-box;width:100%;height:54px;border-radius:22px;border:2px solid #121816;font:inherit;padding:0 18px;margin-top:12px}}button{{background:#121816;color:#fff;font-weight:700;cursor:pointer}}p{{margin:8px 0}}</style>
<form method="post" action="/enter"><h1>請輸入密碼</h1><p>測試版。不要填真實資料，也不會保存。</p><input name="word" type="password" autocomplete="current-password" aria-label="密碼" autofocus required><button>進去</button><p role="alert">{html.escape(text)}</p></form></html>'''.encode()
    h.send_response(code)
    for k, v in {'Content-Type': 'text/html; charset=utf-8', 'Content-Length': str(len(body)), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY', 'Content-Security-Policy': "default-src 'none'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'self'"}.items(): h.send_header(k, v)
    h.end_headers(); h.wfile.write(body)
def enter(h):
    with LOCK: no = many(('enter', who(h)), LIMIT['enter']) or many(('enter', ''), SITE['enter'])
    if no: return page(h, '試太多次了，請等一下再試。', 429)
    try: n = int(h.headers.get('Content-Length') or 0); d = urllib.parse.parse_qs(h.rfile.read(n).decode()) if 0 < n < 2000 else {}
    except (ValueError, UnicodeDecodeError): d = {}
    if not hmac.compare_digest(d.get('word', [''])[0].strip().encode(), WORD.encode()): return page(h, '密碼不對，再試一次。', 401)
    t = int(time.time())+LONG; h.send_response(303); h.send_header('Location', '/'); h.send_header('Content-Length', '0'); h.send_header('Set-Cookie', f'igm={t}.{sign(t)}; Path=/; Max-Age={LONG}; HttpOnly; SameSite=Strict'+('' if os.environ.get('IGM_ORIGIN') else '; Secure')); h.end_headers()
