"""The hundred lives of one plan, and in how many of them the money lasts. The page draws the lives: every block may start a little earlier or later, and what is not certain may not happen at all. Here each life is walked through many markets with one portfolio.
A life is enough when at least 90 of 100 markets last to the end. All amounts are in today's money, one step a year: half of what comes in or goes out that year already grows with it."""
import copy
import numpy as np
import engine as E, session as S
MOST = 14; LIVES = 100; EVERY = 4                                # blocks of a plan and lives, at most; every fourth of the 2,000 futures: 500 markets
LINE = 90                                                        # markets of 100 that must last
LATER = 2; LESS = .9                                             # the two changes that are always looked at: retire later, live on a tenth less
def everything(f, MX): return np.where(E.allowed(MX, f['client']))[0]
def open_gate():
    """The questions show every portfolio, also with a tight plan: how often it is enough is told at the end. engine.py keeps its own rule for whoever uses it alone."""
    E.safety = everything
def read(d):
    """The lives from outside, checked. rows: one for each block. t: its amount in each year of the plan, by = 1 when t is by age and 0 when it is by years since the start (at). lives: [there or not, from, to] for each life, years from now. stop: the block whose start ends this one."""
    bad = S.Bad('lives', '資料的格式不對')
    if not isinstance(d, dict): raise bad
    Y, have, R = d.get('years'), d.get('have'), d.get('rows'); real = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and 0 <= v <= 1e9
    if type(Y) is not int or not 1 <= Y <= 82 or not real(have) or not real(d.get('grow')) or d['grow'] > 10 or not isinstance(R, list) or not 1 <= len(R) <= 2*MOST: raise bad
    out = []
    for r in R:
        if not isinstance(r, dict) or not isinstance(r.get('t'), list) or len(r['t']) != Y or not all(map(real, r['t'])) or not isinstance(r.get('lives'), list) or not 1 <= len(r['lives']) <= LIVES or len(r['lives']) != len(R[0]['lives']): raise bad
        if any(not isinstance(l, list) or len(l) != 3 or any(type(v) is not int or not -90 <= v <= 200 for v in l) for l in r['lives']) or type(r.get('stop')) not in (int, type(None)) or r.get('stop') is not None and not 0 <= r['stop'] < len(R) or type(r.get('at')) is not int or not 0 <= r['at'] < Y: raise bad
        out.append(dict(k=str(r.get('k'))[:12], n=str(r.get('n') or '其他')[:14], into=bool(r.get('into')), by=bool(r.get('by')), end=r.get('end') if r.get('end') in ('a', 'b') else None, at=r['at'], t=np.array(r['t'], float), stop=r.get('stop'), L=np.array(r['lives'], int)))
    return dict(years=Y, have=float(have), grow=d['grow']/100, rows=out)
def flows(d, off=None, later=0, less=1.):
    """What is left over in each year of each life. off: this block does not happen in any life, later: everybody retires so many years later, less: the living costs times this."""
    Y = d['years']; y = np.arange(Y); out = 0.
    for i, r in enumerate(d['rows']):
        if i == off: continue
        on, a, b = r['L'][:, 0] > 0, r['L'][:, 1]+later*(r['end'] == 'a'), r['L'][:, 2]+later*(r['end'] == 'b')
        if r['stop'] is not None: q = d['rows'][r['stop']]['L']; b = np.where((q[:, 0] > 0) & (r['stop'] != off), q[:, 1], Y)
        here = on[:, None] & (y >= a[:, None]) & (y < b[:, None]); at = np.broadcast_to(y, here.shape) if r['by'] else r['at']+y-a[:, None]; out = out+np.where(here, r['t'][np.clip(at, 0, Y-1)], 0)*(1 if r['into'] else -1)*(less if r['k'] == 'out' else 1)
    return out
def walked(d, W, F):
    """[portfolio, life]: markets of 100 in which the money lasts, rounded down."""
    R = S.futures(d['years'])[::EVERY]; out = []; f = F.astype('f4')
    for w in np.atleast_2d(W):
        G = (np.prod((1+R[:, :d['years']*12]@w).reshape(len(R), d['years'], 12), 2)/(1+d['grow'])).astype('f4'); v = np.full((len(f), len(G)), d['have'], 'f4'); fine = np.ones(v.shape, bool)
        for y in range(d['years']): v = v*G[:, y]+f[:, y, None]*(1+G[:, y])/2; fine &= v >= 0; v = np.maximum(v, 0)
        out.append((fine.mean(1)*100+1e-6).astype(int))
    return np.array(out)
def count(d, W): return (walked(d, W, flows(d)) >= LINE).sum(1)
def all_of(d, W): m = walked(d, W, flows(d)); return dict(ap=m.tolist(), n=(m >= LINE).sum(1).tolist())
def causes(d, w):
    """One thing changed in all the lives, the portfolio stays: in how many of them the money lasts then. The one that helps most first."""
    was = int(count(d, w)[0]); out = []; one = lambda **k: int((walked(d, w, flows(d, **k)) >= LINE).sum())
    for i, r in enumerate(d['rows']):
        if not r['into'] and r['k'] not in ('out', 'rent') and r['stop'] is None and (r['L'][:, 0] > 0).any(): out.append(dict(kind='off', name=r['n'], some=bool((r['L'][:, 0] == 0).any()), n=one(off=i)))
    if any(r['end'] == 'b' for r in d['rows']): out.append(dict(kind='later', by=LATER, n=one(later=LATER)))
    out.append(dict(kind='less', n=one(less=LESS))); return dict(was=was, all=sorted(out, key=lambda q: -q['n']))
def money(d, w, short=False, one=None):
    """The money at the end of each year (first: today) over all the lives and 100 markets for each, in today's money: 10 to 90 of 100, and the middle. short: once the money is gone, what comes in and goes out is added up without growth, below zero = missing, and the first year in which one of ten has run out is told too (0 = never). one: this life alone, in 500 markets."""
    R = S.futures(d['years'])[::20 if one is None else EVERY]; f = flows(d).astype('f4'); f = f if one is None else f[[one]]; G = (np.prod((1+R[:, :d['years']*12]@np.asarray(w)).reshape(len(R), d['years'], 12), 2)/(1+d['grow'])).astype('f4'); v = np.full((len(f), len(G)), d['have'], 'f4'); lost = [False]; dead = np.zeros(v.shape, bool); gone = np.zeros(v.shape, 'f4'); out = [np.full(9, d['have'])]
    for y in range(d['years']): v = v*G[:, y]+f[:, y, None]*(1+G[:, y])/2; new = v < 0; gone = np.where(dead, gone+f[:, y, None], np.where(new, v, 0)); dead |= new; v[dead] = 0; out.append(np.percentile(np.where(dead, gone, v) if short else v, (10, 20, 30, 40, 60, 70, 80, 90, 50))); lost.append(dead.mean() >= .1)
    q = np.array(out).T; return (q, int(np.argmax(lost))) if short else q
def bands(d, W, one=0):
    """For the film: bad, usual and good luck in each year. one: one life in many markets, with the portfolio that is enough most often. mix: all the lives, for each portfolio."""
    cut3 = lambda g: [*([int(float(f"{x:.3g}")) for x in g[0][i]] for i in (0, 8, 7)), g[1]]; n = count(d, W); return dict(en=n.tolist(), one=cut3(money(d, W[int(np.argmax(n))], True, one)), mix=[cut3(money(d, w, True)) for w in W])
def picture(s, d, w):
    """The same picture as ending.lives(), over all the lives."""
    import say, spans
    q = money(d, w); low_ = money(d, w, True)[0][0]; Y = d['years']; at = [12*y for y in range(Y+1)]; L = min(say.look(s), Y); big = lambda k: [say.big(q[i][k]) for i in (0, 8, 7)]; k = np.flatnonzero((q[0][1:] < 1) & (q[0][:-1] >= 1)); low = None
    if len(k) and s.c.get('age'): low = dict(at=12*int(k[0]+1), text=f'運氣差，{s.c["age"]+int(k[0])+1} 歲用完')
    return dict(at=at, fan=dict(mid=spans.short(q[8]), band=[spans.short(low_), spans.short(q[7])], need=None, goal=None), low=low, when=say.when(s, L), three=big(L), end=big(-1), last=say.when(s, Y), stop=spans.stop(s)*12 or None, big=[], open=[0, Y])
def over(s, d, got):
    """The compare page: the money until the end is that of all the lives, not of one plan. Between two years: a straight line."""
    if d is None: return got
    at = np.array(got['at'])/12; y = np.arange(d['years']+1)
    for c, v in zip(got['cards'], got['sides']): q = money(d, s.MX[c['row']])[[0, 8, 7]]; v.update(total=[[float(f'{x:.4g}') for x in np.interp(at, y, l)] for l in q], need=None)
    return got
MANY = 80                                                        # of 100 lives: mostly enough. The same line as MANY6 on the page
def worst(d, w):
    """Two amounts a tenth worse, one at a time, the portfolio stays: [(name, less or more, lives)], the ones that cost lives only."""
    was = int(count(d, w)[0]); out = []
    for k, name, less in (('out', '每月的花費', False), ('inc', '薪水', True)):
        if any(r['k'] == k for r in d['rows']): c = scaled(d, k, .9 if less else 1.1); out.append(dict(key=k, name=name, less=less, ok=int(count(c, w)[0])))
    return dict(now=was, rows=sorted((q for q in out if q['ok'] < was), key=lambda q: q['ok']), better=None)
def scaled(d, k, f): return dict(d, rows=[dict(r, t=r['t']*f) if r['k'] == k else r for r in d['rows']])
def changed(d, form, ch):
    """The lives after the changes the client asks for in the talk, None = this one can not be drawn as lives. What a change means in numbers is read off the plan before and after it, see askai.one()."""
    import askai
    d = dict(d, rows=[dict(r, t=r['t'].copy(), L=r['L'].copy()) for r in d['rows']]); f = copy.deepcopy(form); Y = d['years']; age = f['plan']['age']; end = lambda k: [r for r in d['rows'] if r['k'] == k]
    for c in ch:
        k = c.get('what')
        if k == 'mix': continue
        old = copy.deepcopy(f); askai.one(f, c); p, q = old['plan'], f['plan']
        if k == 'end':
            n = q['end']-age; was = d['years']; d['years'] = Y = n
            for r in d['rows']: r['t'] = r['t'][:n] if n < was else np.pad(r['t'], (0, n-was), 'edge'); r['at'] = min(r['at'], n-1); r['L'][:, 2] = np.where(r['L'][:, 2] >= was, n, r['L'][:, 2])
            continue
        if k == 'prices': d['grow'] = f['grow']/100
        elif k == 'money': d['have'] = float(f['money'])
        elif k in ('spend', 'earn'):
            a, b = (x['living' if k == 'spend' else 'income'][0][1] for x in (p, q))
            for r in end('out' if k == 'spend' else 'inc'): r['t'] = np.maximum(0, r['t']*b/a if c.get('percent') and a else np.where(r['t'] > 0, r['t']+(b-a)*12, 0))
        elif k == 'retire':
            n = askai.stop_of(q)-askai.stop_of(p)
            for r in d['rows']:
                if r['end'] == 'b': r['L'][:, 2] += n; last = r['t'][r['t'] > 0]; r['t'] = np.where(r['t'] > 0, r['t'], last[-1]) if r['by'] and len(last) else r['t']
                elif r['end'] == 'a' and n > 0: r['L'][:, 1] += n
        elif k == 'no_income':
            z = [x[0] for x in q['income'] if x[1] == 0]; a = int(c.get('age') or age)-age; b = a+int(c.get('years') or 1)
            for r in end('inc'): r['t'][max(0, a):max(0, b)] = 0
        elif k == 'sudden':
            a = q['blocks'][-1]['points'][0]; y = int(a[0])-age; n = len(d['rows'][0]['L']); t = np.zeros(Y); t[0] = a[1]*12; d['rows'].append(dict(k='sudden', n='突然要付的錢', into=False, by=False, end=None, at=0, t=t, stop=None, L=np.tile([1, y, y+1], (n, 1))))
        else:
            b = askai.named(p, c.get('name')); r = next((r for r in d['rows'] if r['n'] == b['name']), None); e = next((x for x in q['blocks'] if x['id'] == b['id']), None)
            if r is None: return None
            if k == 'drop': r['L'][:, 0] = 0
            elif k == 'price': r['t'] = r['t']*(e['points'][0][1]/b['points'][0][1] if b['points'][0][1] else 1)
            elif k == 'move':
                n = int(e['points'][0][0]-b['points'][0][0]); r['L'][:, 1:] += n
                if r['by']: r['t'] = np.roll(r['t'], n)
            else: return None
    return d
def table(s, d, form, w0, ch):
    """The answer to a what-if in the talk: how many lives are enough and the money at the end, before and after."""
    import askai, say
    try: c = changed(d, form, ch)
    except (askai.No, S.Bad): return None
    if c is None: return None
    m = next((x['name'] for x in ch if x.get('what') == 'mix'), None); w = askai.weights(s, m) if m else w0; a, b = int(count(d, w0)[0]), int(count(c, w)[0]); A, B = money(d, w0), money(c, w); of = lambda n: f'{n} 種' if n else '不到 1 種'
    rows = [dict(name='100 種人生裡夠用', before=of(a), after=of(b)), *(dict(name=f'到最後，{t}有', before=say.big(A[i][-1]), after=say.big(B[i][-1])) for i, t in ((8, '一般'), (0, '運氣差')))]
    return dict(rows=[r for r in rows if not r['before'] == r['after'] == say.big(0)], same=all(r['before'] == r['after'] for r in rows), unsafe=b < MANY <= a, first=[f'100 種人生裡，夠用的會從 {of(a)}變成 {of(b)}。' if a != b else f'100 種人生裡，還是 {of(a)}夠用。'])
def soonest(d, form, w):
    """The youngest age to stop working at which the money still lasts in most of the lives, None = none."""
    import askai
    stop = askai.stop_of(form['plan']); age = form['plan']['age']; found = None
    for y in range(min(stop+10, form['plan']['end']-2), age, -1):
        c = d if y == stop else changed(d, form, [dict(what='retire', age=y)])
        if c is None or count(c, w)[0] < MANY: return found
        found = y
    return found
def only(x):
    """A sheet for the AI without the counts over markets alone: the page tells the count of lives, and two counts would be mixed up."""
    return {k: only(v) for k, v in x.items() if '100 種市場裡' not in k and '夠用的意思' not in k} if isinstance(x, dict) else x
