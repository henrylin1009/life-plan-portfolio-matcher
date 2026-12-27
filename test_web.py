"""Drives the server of the web page the way the page does. No AI is asked, only made-up clients."""
import copy, http.client, json, os, re, subprocess, sys, threading, time
os.environ['IGM_AI'] = 'off'; os.environ.pop('IGM_ASK', None)
import ai, session as S, web as W
from test_yours import PEOPLE, plan
seen = []
def raw(path, body=None, code=200, data=None, **head):
    c = http.client.HTTPConnection('127.0.0.1', PORT, timeout=120); data = data if data is not None else None if body is None else json.dumps(body).encode()
    c.request('GET' if data is None else 'POST', path, data, {'Content-Type': 'application/json', **head}); r = c.getresponse(); text = r.read().decode(); assert code in (None, r.status), (path, r.status, text[:200])
    if path == '/': return text
    seen.append(text); return json.loads(text)
def post(to, code=200, /, **d): return raw('/api/'+to, d, code)
def begin(c, **k):
    d = post('start', client=c, **k)
    while d['state'] == 'working': time.sleep(.1); d = raw('/api/state?id='+d['id'])
    return d
def compare(d, side=lambda n: 0):
    n = 0
    while d['state'] == 'question':
        n += 1; assert d['n'] == n or d['n'] > n; c = post('compare', id=d['id'], kind='cmp'); assert len(c['cards']) == 2 and 3 <= len(c['stops']) <= 5 and all(len(z['total'][k]) == len(z['grown'][k]) == len(z['need'] or c['at']) == len(c['at']) for z in c['sides'] for k in range(3)) and sorted(c['order']) == [0, 1]
        d = post('answer', id=d['id'], n=d['n'], y=side(n))
    assert 1 <= n <= 8; return d, n
def walk(c, side=lambda n: 0, at=0):
    d = begin(c); assert d['state'] == 'question' and d['done'] == 0, d
    d, n = compare(d, side); assert d['state'] == 'similar' and 3 <= n <= 8; return post('step', id=d['id'], what='take', at=at), n
def functions():
    """What the chat on the blocks page uses: how often a plan is enough, a sum at an age, the smallest change that is enough, and what the AI may send back."""
    import chat, lang
    c = next(iter(PEOPLE.values())); less = lambda v: {**c, 'plan': {**c['plan'], 'living': [[a, max(x+v, 0)] for a, x in c['plan']['living']]}}; age = c['plan']['age']; n = lambda v, **k: post('try', client=less(v), **k)
    L = [less(v) for v in range(6000, -1, -250)]; r = post('seek', clients=L); one = [post('try', client=q) for q in L]; first = next((i for i, q in enumerate(one) if q['level'] == 'green'), None)
    assert r['at'] == first and (first is None or r['best'] == one[first]['best']) and [q['best'] for q in one] == sorted(q['best'] for q in one), r
    G = [n(v, goal=dict(age=age+20, amount=300000))['goal'] for v in (1000, 0, -500)]; assert G == sorted(G) and 'goal' not in n(0), G
    for bad in (dict(age=age, amount=1e5), dict(age=age+200, amount=1e5), dict(age='x', amount=1), dict(age=age+5, amount=-1)): post('try', 400, client=c, goal=bad)
    post('seek', 400, clients=[]); post('seek', 400, clients='x'); post('seek', 400, clients=[c]*61)
    P = chat.plans; money = [dict(what='add', name='超跑', dir='out', how='once', amount=1e6, age=40)]; lang.CUR.set('twd')
    assert P('do', {}, [dict(money[0])], '1m', [], '買超跑 1m', [], None) == (None, {}) and P('do', {}, [dict(money[0])], '買超跑', [], '買超跑', [], None)[0]      # a price nobody said is not used
    d = [dict(money[0])]; P('do', {}, d, '1m', [], '買超跑 1m', [], None); assert 'age' not in d[0]; d = [dict(money[0])]; P('do', {}, d, '1m', [], '40 歲買超跑 1m', [], None); assert d[0]['age'] == 40
    assert P('say', dict(say='我試過了，會多 3 次。'), [], '', [], '', [], None)[0] and P('find', dict(goal=dict(what='sum', age=60, amount=2e7)), [], '', [], '60 歲想有 2000 萬', [], None)[1]['ways'] and P('find', dict(goal=dict(what='sum', age=60, amount=3e7)), [], '', [], '60 歲想有 2000 萬', [], None)[0]
    E = {'房租': (32, 39), '買車': (36, 37), '買房': (39, 65), '小孩': (36, 56)}; assert chat.years(E)[0] == dict(ages='32 to 36', costs=['房租'])
    assert all(chat.apart(t, E) for t in ('房租還沒結束，又同時要付房貸', '買車和買房疊在一起', 'The car and the home come at the same time')) and not any(chat.apart(t, E) for t in ('孩子還小，房租還沒結束', '買車和小孩同時開始，買房在後面', 'Rent runs while the car and kids start, and the home follows after rent ends.', '早一點停下來，就少了幾年薪水'))
    assert P('say', dict(say='好。', show=[2, 9, 2]), [], '', [], '', [], [1, 2])[1] == dict(show=[2]) and chat.counted('1m') >= {1e6} and 1e6 not in chat.counted('1 month'); lang.CUR.set('cad'); print('聊天的三個 function：通過')
def talk():
    """The chat at the side: without the AI it says so and nothing breaks, wrong input is turned away, and trying a change gives the same count as the page."""
    c = next(iter(PEOPLE.values())); a = post('try', client=c); b = post('ready', client=c, who='t'); assert a['ok'] and a['best'] == b['fit']['best'] and a['level'] == b['fit']['level'], (a, b['fit'])
    c = {**c, 'money': c['money']+1000}; a = post('ready', client=c, who='t', quick=True); b = post('ready', client=c, who='t'); assert a['ok'] and 'fan' not in a and all(a['fit'][k] == b['fit'][k] for k in ('best', 'level', 'must')) and 'fan' in post('ready', client=c, who='t', quick=True), (a, b['fit'])      # the quick answer is the same as the whole one
    assert post('talk', page='chart', text='晚兩年退休', client=c, who='t')['kind'] == 'off'
    for d in (dict(page='x', text='a'), dict(page='chart', text=''), dict(page='chart', text='a'*301), dict(page='q6', text='a'), dict(page='cmp', text='a', id='none'), dict(page='done', text='a')): post('talk', 400, **d)
    d = begin(c)
    if d['state'] == 'question': assert post('talk', page='cmp', text='差在哪', id=d['id'])['kind'] == 'off'; post('talk', 400, page='done', text='a', id=d['id'])
    import chat
    assert [chat.spoken(w) for w in ('五千', '一千五', '兩萬五', '十五')] == [5000, 1500, 25000, 15] and chat.wrong('我保證會賺', set(), 'zh', 'cmp', 200) and chat.wrong('選穩的比較適合你', set(), 'zh', 'cmp', 200) and chat.wrong('有 5 萬', set(), 'zh', 'done', 200) and not chat.wrong('沒有人能保證', set(), 'zh', 'done', 200)
    assert chat.kept(['怕賠錢', '最好的組合是 80%'], [], ['我很怕賠錢'], 'zh') == ['怕賠錢']; print('旁邊的聊天：關著會說、亂填擋下、試改的次數和頁面一樣')
def whole():
    """Every made-up client from start to both reports."""
    for name, c in PEOPLE.items():
        if name == '紅': d = begin(c); assert d['state'] == 'gap' and d['fit']['level'] == 'red'; post('compare', 400, id=d['id'], kind='cmp'); continue
        d, n = walk(c); assert d['state'] == 'result' and d['at'] == 0 and 1 <= d['near'] <= 4, name; e = post('story', id=d['id']); r = post('report', id=d['id']); assert [m['k'] for m in e['mix']] == sorted(m['k'] for m in e['mix']) and sum(m['share'] for m in e['mix']) == 100
        assert len(r['similar']['rows']) == d['near'] and [q['took'] for q in r['similar']['rows']] == [True]+[False]*(d['near']-1) and [m['share'] for m in r['mix']] == [m['share'] for m in e['mix']]
        text = json.dumps([e, r], ensure_ascii=False); assert not re.search('NaN|undefined|問 AI|Ask AI|聊天|猜猜', text), (name, re.search('NaN|undefined|問 AI|Ask AI|聊天|猜猜', text)); print(f'{name}：比 {n} 次，{d["near"]} 個靠近的，兩份報告都有')
def other():
    """Another one from the map: the conclusion and the reports follow, no question is asked again, and what was learned stays."""
    for c in PEOPLE.values():
        d = begin(c)
        if d['state'] != 'question': continue
        d, _ = compare(d)
        if len(d['similar']['rows']) > 1: break
    n = len(d['similar']['rows']); assert n > 1; s = W.ROOMS[d['id']].s; lp = s.t.lp.copy(); one = post('step', id=d['id'], what='take', at=0); a = post('story', id=d['id']); back = post('back', id=d['id']); assert back['state'] == 'similar'
    two = post('step', id=d['id'], what='take', at=1); b = post('story', id=d['id']); r = post('report', id=d['id']); want = d['similar']['rows'][1]['mix']; share = lambda L: [(m['k'], m['share']) for m in L]; assert share(b['mix']) == share(want) != share(a['mix']) and share(r['mix']) == share(want) and two['at'] == 1 and one['at'] == 0
    assert [q['took'] for q in r['similar']['rows']] == [i == 1 for i in range(n)] and (s.t.lp == lp).all() and two['asked'] == d['asked']; print('換一個：結論和報告跟著換，沒有再問')
def undo():
    """Back goes one step at a time to the first question, and forward again gives the same."""
    first = d = begin(PEOPLE['沒大事']); c0 = post('compare', id=d['id'], kind='cmp')['key']; d, n = compare(first); mix = d['similar']['rows'][0]['mix']; d = post('step', id=d['id'], what='take', at=0)
    for _ in range(n+1): d = post('back', id=d['id'])
    assert d['state'] == 'question' and d['done'] == 0 and post('compare', id=d['id'], kind='cmp')['key'] == c0; d, m = compare(d); assert m == n and d['similar']['rows'][0]['mix'] == mix
    old = post('answer', id=d['id'], n=1, y=1); assert old['state'] == 'similar'; b = begin(PEOPLE['沒大事'], drop=d['id']); assert b['id'] != d['id']; post('compare', 400, id=d['id'], kind='cmp'); print('返回和再走一次一樣，舊的按鈕不會改到東西')
def bad():
    """Wrong or strange input gets a clear no, and other web sites are refused."""
    h = raw('/'); assert 'http' not in h.replace('http://www.w3.org/', '') and '<button id="help" hidden>' in h; d = raw('/api/setup'); assert d['ask'] is False and len(d['colors']) == len(d['names']) == 6 and len({k for k, _ in d['colors']}) == 6
    for p in ('helper', 'helped', 'chat', 'board', 'pick', 'nothing'): raw('/api/'+p, {'id': 'x'}, 404)
    for b in (b'', b'x', b'[]', b'['*9000, b'{"a":1}'+b' '*20000): raw('/api/start', None, 400, b)
    raw('/api/setup', None, 403, Origin='http://example.com'); raw('/api/start', {}, 403, Origin='http://example.com'); raw('/api/setup', None, 403, Host='example.com'); post('start', 400); post('answer', 400, id='no', n=1, y=0); raw('/api/state?id=no', None, 400)
    good = PEOPLE['目標']
    for k, v in (('money', -1), ('money', 'x'), ('money', True), ('plan', 5), ('plan', {**good['plan'], 'age': 300}), ('plan', {**good['plan'], 'income': [[40, -5], [95, 1]]}), ('plan', {**good['plan'], 'blocks': 'x'}), ('plan', {**good['plan'], 'blocks': [{'id': 1}]})): post('start', 400, client={**good, k: v})
    d = begin(good); post('step', 400, id=d['id'], what='x'); post('story', 400, id=d['id']); [post('answer', 400, id=d['id'], n=d['n'], y=y) for y in (7, 'x', True, None)]; d, _ = compare(d); [post('step', 400, id=d['id'], what='take', at=a) for a in (-1, 9, True, 'x')]; print('壞的輸入都擋下，問 AI 關著的時候不回答')
def first():
    """The first question: the middle of the safe ones next to one that swings at least 2.5 times as much or as little. On a very tight plan the furthest there is, and with one mix no question at all."""
    seen_ = set()
    for name, c in {**PEOPLE, '很緊': plan(60, 500000, 0, 0, 1500, 3050)}.items():
        d = begin(c)
        if d['state'] == 'gap': continue
        s = W.ROOMS[d['id']].s; F = s.F[s.ok, 8]; print(f'{name}：{len(s.ok)} 種夠穩，起伏最多差 {F.max()/max(F.min(), 1e-4):.1f} 倍', end='')
        if d['state'] == 'similar': print('，沒有題目，直接看地圖'); assert len(s.ok) == 1 or not s.t.next_question(apart=S.FIRST)[1]; continue
        a, b = s.now['pair']; v = sorted((max(F[a], 1e-4), max(F[b], 1e-4))); k = v[1]/v[0]; pairs = F.max()/max(F.min(), 1e-4) >= S.FIRST; seen_.add(k >= S.FIRST-1e-9); print(f'，第一題差 {k:.1f} 倍'); assert not s.log and (k >= S.FIRST-1e-9 or not pairs)
    assert True in seen_
def switch():
    """Ask AI: put away unless the server is told to turn it on."""
    for v, want in ((None, 0), ('off', 0), ('1', 0), ('on', 2)):
        env = {k: x for k, x in os.environ.items() if k != 'IGM_ASK'}; env.update({} if v is None else dict(IGM_ASK=v)); n = subprocess.run([sys.executable, '-c', "import web; print(web.setup(0)['ask'], sum(k in web.POST for k in ('/api/helper', '/api/helped')))"], capture_output=True, text=True, env=env, cwd=W.HERE).stdout.split(); assert n == [str(want > 0), str(want)], (v, n)
    print('問 AI 的開關：預設是關的')
def case():
    """The what-if on the compare page: the numbers follow, the 3 years, the plan and the safe portfolios do not, back and reset give the old ones, and the answer teaches with the numbers that were shown."""
    c = PEOPLE['沒大事']; d = begin(c); i = d['id']; r = W.ROOMS[i]; safe = r.s.ok.copy(); form = json.dumps(r.form); look = lambda **k: post('compare', id=i, **k); rows = lambda g: [[[round(z[k][j][[*g['at']].index(q['at'])], 6) for j in range(3)] for z in g['sides'] for k in ('total', 'grown')] for q in g['stops']]
    a = look(); less = dict(size=dict(inc=-10), stop=-3); b = look(case=less); assert [q['at'] for q in a['stops']] == [q['at'] for q in b['stops']] and rows(a) != rows(b) and [z['grown'] for z in a['sides']] == [z['grown'] for z in b['sides']] and a['key'] == b['key'] and rows(look()) == rows(a) == rows(look(case={}))
    assert rows(look(case=dict(size=dict(inc=30))))[-1] != rows(a)[-1]
    for bad_ in (dict(size=dict(inc=-7)), dict(size=dict(inc=-35)), dict(size=dict(have=-10)), dict(size=dict(xx=5)), dict(stop=-11), dict(stop=6), dict(stop='x'), dict(size=[1]), [1], 'x'): post('compare', 400, id=i, case=bad_)
    s = r.s; t0 = s.t.lp.copy(); n = d['n']; post('answer', id=i, n=n, y=4, sure=True); plain = s.t.lp-t0; post('back', id=i); assert (s.t.lp == t0).all(); post('answer', id=i, n=n, y=4, sure=True, case=less); new = s.t.lp-t0; assert abs(new-plain).max() > 1e-6 and (s.ok == safe).all() and json.dumps(r.form) == form
    import numpy as np, whatif; print(f'換個情況：{rows(a)[-1]} 變 {rows(b)[-1]}，學到的方向一樣的有 {np.corrcoef(new, plain)[0, 1]:.2f}')
    d = post('back', id=i); assert (s.t.lp == t0).all(); X = whatif.terms(s, (s.now['a'], s.now['b'])); assert abs(s.t.ahead(s.now['pair'], X=X)-s.t.ahead(s.now['pair'])).max() < 1e-9      # with nothing changed it is the old score
    d, _ = compare(d); assert d['state'] == 'similar'
    old = begin(PEOPLE['退休']); post('compare', 400, id=old['id'], case=dict(stop=-1)); post('compare', id=old['id'], case=dict(size=dict(pen=-10)))
def agree():
    """The last page, both reports and the clues for the AI say the same three things: the lowest point, the change that helps most, and when the money runs out."""
    import json as J, lang, letter, report; seen_ = 0
    for n, c in PEOPLE.items():
        d = begin(c)
        if d['state'] == 'gap': continue                          # the money does not last, so there is no last page
        d, _ = compare(d); d = post('step', id=d['id'], what='take', at=0); r = W.ROOMS[d['id']]; page = W.end(r)['page']; R = post('report', id=d['id'], facts=[]); K = ' '.join(letter.clues(r, R, page, [], []).values()); low = page['low']
        assert (R['low'], R['span'], R['money']) == (low['low'], low['span'], low['money']) and f'{low["span"]}運氣差，最低會剩 {low["low"]}' in K, n
        w = page['lives']['low'] if page.get('lives') else None; assert not w or w['text'].startswith('運氣差，'), w
        t = page.get('trouble'); b = R['best']
        if b:
            seen_ += 1; top = min(page['best']['tried'], key=lambda g: g['part']); assert b['text'] == top['text'] and b['was'] == R['ok'] == 100-t['k'] and b['ok'] > b['was'] and b['text'] in K, (n, b, t)
            if '少花' in b['text']: assert '從現在到' in b['text'] and (b['early'] is None or b['early'] > 0), b
        assert post('letter', id=d['id'], said=['你好'], keep=[], facts=[]) == dict(text=None, told=R['told'], why='off'); fixed(R, n)      # no AI here: the page shows the fixed sentences
    P = {'P1': '買車：36 歲開始，一次 4 萬（需求，要付）', 'P2': '小孩：40 歲開始，每月 1,200 元，到 56 歲（需求，要付）'}; E_ = {k: lang.local(v, 'en') for k, v in P.items()}
    assert not lang.ZH.search(' '.join(E_.values())) and letter.misplaced('從 36 歲開始的育兒開銷', P, 'zh') and letter.misplaced('Child costs start at age 36', E_, 'en') and not letter.misplaced('36 歲買車，40 歲有小孩', P, 'zh') and not letter.misplaced('You buy a car at 36 and have kids at 40', E_, 'en')      # a right age next to the wrong event
    assert seen_; print(f'三個數字：{len(PEOPLE)} 個人的結論頁、兩份報告和 AI 線索都一樣，{seen_} 個有最有用的一件')
def fixed(R, n):
    """The fixed sentences hold for this client: every number is one of the report, nothing is promised or ordered, and all of it has English."""
    import lang
    T = R['told']; flat = [x for v in T.values() for x in ([v] if isinstance(v, str) else [y for p in v for y in p])]; all_ = ' '.join(flat); nums = lambda t: {x.replace(',', '').rstrip('.') for x in re.findall(r'\d[\d,.]*', t.replace('\u2060', ''))}
    assert all(flat) and len(T['do']) == 2 and len({q for q, _ in T['ask']}) == 3 and not nums(all_)-nums(json.dumps(R, ensure_ascii=False))-{'90', '100'}, (n, T)
    assert not re.search('一定(?!要付)|很穩|適合你|推薦|應該|None|[{}]|。。', all_), (n, all_); assert not R['must'] or R['ok'] >= 90 or '比我們用的標準 90 個少' in T['why'], (n, T)
    assert not [x for x in flat if lang.ZH.search(lang.en(x))], [x for x in flat if lang.ZH.search(lang.en(x))]
def link():
    """The link without AI: also on a server that has a key, no question goes out, whatever is asked for. The other link does ask."""
    was = ai.USE, ai._ask, W.has_key; out = []
    def none(*a): out.append(1); raise ai.AIError('test')
    ai.USE, ai._ask, W.has_key = 'gemini', none, lambda: True
    try:
        for off in (dict(ai='off'), {}):
            d = begin(PEOPLE['退休'], **off); c = post('compare', id=d['id'], **off); post('talk', None, id=d['id'], text='我想早點退休', page='cmp', **off) if off else None
            if not off: assert not out; post('talk', None, id=d['id'], text='差在哪', page='cmp'); assert out; out.clear()
            d, _ = compare(d); d = post('step', id=d['id'], what='take', at=0, **off); r = post('letter', id=d['id'], said=[], keep=[], facts=[], **off); assert r['text'] is None and r['told']['title'] and r['why'] == ('off' if off else 'busy') and bool(out) != bool(off), (off, r, out)
    finally: ai.USE, ai._ask, W.has_key = was
    print('沒有 AI 的網址：伺服器有 AI 也一次都沒有問；AI 連不上時用固定句子')
if __name__ == '__main__':                                       # python3 test_web.py [whole | other | undo | first | bad | switch | case | agree | link]
    srv = W.make(0); PORT = srv.server_port; threading.Thread(target=srv.serve_forever, daemon=True).start(); t = time.time()
    for part in [globals()[n] for n in sys.argv[1:]] or (whole, other, undo, first, bad, switch, case, talk, functions, agree, link): part()
    print(f'全部通過，{time.time()-t:.0f} 秒')
