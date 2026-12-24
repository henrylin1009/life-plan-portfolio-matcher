"""What the seven cards at the end say. Every number comes from the engine, every sentence from here. No AI.
{0} in a text = the name of the client's own sum, put in by the page."""
import functools
import numpy as np
import engine as E, session as S, words as T
JOB = ['幫忙成長，也配一點息。壞年會跌。', '成長的主力，放在很多國家。壞年也跌得多。', '股票跌的時候，通常比較穩。', '近期要用的錢，隨時拿得到。', '配息多，但股票大漲時賺得比較少。', '還是股票，但通常跌得比一般股票少。']
GOOD, COST = S.GOOD, S.COST
TEN = '零一二三四五六七八九十'
near = lambda v: T.short(float(f'{abs(v):.2g}'))
big = lambda v: T.short(float(f'{v:.3g}'))                    # three figures are enough on a card
tens = lambda f: 10*(1+min(float(f[9]), 0.))                     # what is left of 100,000 after a bad year, in 10,000
def why(s):
    """Card 1. Only what the client really chose, and only a pattern when nothing chosen says the opposite."""
    got = s.taken(); n = len(got); p = s.pattern()
    if s.stay or s.took is not None: return dict(kind='own', title='這是你自己選的組合。', text=f'你比了 {len(s.log)} 次，最後換回一開始挑的那個。' if s.stay else '你看過兩個以後，換成了這一個。')
    if p: k, w, n, b = p; return dict(kind='steady', title=f'你{"兩" if n == 2 else n if n > 10 else TEN[n]}次都選了，{GOOD[k]}的那邊。' if w == n else f'你選了 {n} 次，有 {w} 次選{GOOD[k]}的那邊。', text=f'為了這個，你接受{COST[b]}。')
    if n: a, b = got[-1]; return dict(kind='mixed', title='你沒有一直選同一邊。', text=f'選了 {n} 次，各有取捨。最近一次，你選了{GOOD[a]}，接受{COST[b]}。')
    if s.log: return dict(kind='same', title='兩邊對你來說，都差不多。', text='所以主要照你一開始在圖上挑的位置。' if s.at is not None else '所以照你的情況，選整體比較好的那個。')
    return dict(kind='one', title='照你的情況，適合的不多。', text='所以沒有讓你比，直接看這一個。' if len(s.ok) == 1 else '你沒有比，所以照你的情況選。')
def trade(s):
    """The learned taste as one trade: how much more is usually wanted at the end for a bad year that loses 2% of the account more. Read off the safe portfolios: how a deeper bad year goes with swings and bad luck there. None = they hardly differ."""
    X = E.terms(s.f, s.ok); F = s.F[s.ok]; loss = -F[:, 9]; Y = s.e['years']; m = s.e['money']; step = .02
    if np.ptp(loss) < step or np.ptp(X[:, 0]) < 1e-4: return None
    slope = lambda y, x: float(np.polyfit(x, y, 1)[0]); swing = -X[:, 1]; d = slope(swing, loss)*step; bad = slope(X[:, 0]-X[:, 4], swing); grow = slope(F[:, 0], X[:, 0]); a = s.t.tastes[:, 1]; need = np.maximum((a+E.BAD_END*bad)*d/(1+E.BAD_END), 0); p = s.t.p(); o = np.argsort(need); c = np.cumsum(p[o]); end = float(np.exp(F[int(np.flatnonzero(s.ok == s.ok[s.shown()])[0]), 0])); lo, mid, hi = (end*(np.exp(grow*need[o[min(np.searchsorted(c, q), len(o)-1)]])-1) for q in (.25, .5, .75))
    if mid < 100: return None
    much = f'{near(mid)}' if hi <= 1.4*max(lo, 1) else f'{near(lo)}到 {near(hi)}'; example = None
    for q in reversed(s.log):
        t = s.sides(q['a'], q['b'], q['n']) if q['y'] != 5 else None
        if t and {t[0]['kind'], t[1]['kind']} == {'end', 'fall'}: k = 0 if q['y'] in (0, 1, 4) else 1; example = f'例如你選過「{t[k]["good"]}」，沒有選「{t[1-k]["good"]}」。'; break
    return dict(text=f'大概是：壞的一年多跌 {near(step*m)}，第 {Y} 年底一般要多 {much}，你才覺得划算。', example=example)
def ways(s, row):
    """Each of the client's own numbers a little worse, one at a time: how much the chance of paying everything drops, the heaviest first, and the chance as it is."""
    e = s.e; R = S.futures(e['years']); w = s.MX[row]; Y = e['years']; pay = [i for i in e['ins'] if i.get('pay')]; stop = max((i['end'] for i in pay if i['end'] < Y), default=0); up = (1+e.get('ahead', 0.))**9; way = []
    if not E._items(e)[0]['line'].any(): return None
    def later(i):
        if not i.get('pay') or i['end']-i['start'] < 10 or i['start']: return i
        s_ = i.get('shape') or [[1, 1.], [10, up]]; at = lambda y: float(np.interp(y, *zip(*s_))); return {**i, 'shape': sorted([[y, v if y < 10 else .9*v] for y, v in s_ if y not in (9, 10)]+[[9, at(9)], [10, .9*at(10)]])}
    if stop: e = {**e, 'outs': [q for o in e['outs'] for q in ([{**o, 'end': stop}, {**o, 'start': stop}] if o['start'] < stop < o['end'] and not o.get('shape') and not o.get('extra') and not o.get('flat') else [o])]}      # the part after the stop can then be moved alone
    if any(later(i) is not i for i in pay): way.append(('inc10', '10 年後的收入少一成', {**e, 'ins': [later(i) for i in e['ins']]}))
    if stop and any(o['start'] >= stop for o in e['outs']): way.append(('rout', '退休後的花費多一成', {**e, 'outs': [{**o, 'monthly': o['monthly']*1.1} if o['start'] >= stop else o for o in e['outs']]}))
    if stop and any(i['start'] >= stop for i in e['ins']): way.append(('rin', '退休後的收入少一成', {**e, 'ins': [{**i, 'monthly': i['monthly']*.9} if i['start'] >= stop else i for i in e['ins']]}))
    if stop > 3:
        cut = lambda n: {**n, 'start': n['start']-2 if n['start'] == stop else n['start'], 'end': n['end']-2 if n['end'] == stop else n['end']}; fit = lambda n: {**n, 'shape': [q for q in n['shape'] if q[0] <= n['end']]} if n.get('shape') else n
        if all(cut(n)['end'] > cut(n)['start'] and (not n.get('shape') or n['start'] != stop) for n in e['ins']+e['outs']): way.append(('ret', '早兩年停下來', {**e, 'ins': [fit(cut(n)) for n in e['ins']], 'outs': [fit(cut(n)) for n in e['outs']]}))
    if any(o['start'] == 0 for o in e['outs']): way.append(('out', ('現在' if stop else '每月')+'的花費多一成', {**e, 'outs': [{**o, 'monthly': o['monthly']*1.1} if o['start'] == 0 else o for o in e['outs']]}))
    ok = lambda c: float((E.fates(R, w, c)[1] == 0).mean()); base = ok(e); return sorted(((base-ok(c), k, t) for k, t, c in way), key=lambda g: -g[0]), base
def worst(s, row):
    """Which of the client's own guesses moves the chance of paying most, when each is a little worse. None = nothing stands out."""
    found = ways(s, row)
    if found is None: return None
    got, base = found; guess = set(s.c.get('guess') or [])
    if not got or got[0][0] < .02: return None
    if (mine := [g for g in got if g[1] in guess and g[0] >= .02]): g = mine[0]
    elif len(got) > 1 and got[0][0] < 1.25*got[1][0]: return None
    else: g = got[0]
    then = f'如果{" " if g[2][0].isdigit() else ""}{g[2]}，都夠的機會從 {T.chance(base)} 變成 {T.chance(base-g[0])}。'
    return dict(key=g[1], text=('圖上的虛線是先猜的，這一段值得先弄清楚：' if g[1] in guess else '最影響結果的猜測：')+then)
def character(w):
    g = round(float(w[[0, 1, 4, 5]].sum())*10); return '全部拿來穩住。' if not g else '全部拿來成長。' if g == 10 else f'{TEN[g]}成拿來成長，{TEN[10-g]}成拿來穩住。'.replace('二成', '兩成')
@functools.lru_cache(256)
def back(w):
    """After a bad year (the worst tenth), how long until the investments are back where they were: usual range in years, over 30 years of futures. None = a bad year is no loss."""
    G = np.cumprod(1+S.futures(30) @ np.array(w, 'f4'), 1, dtype=float); L = np.hstack([np.ones((len(G), 1)), G]); at = np.arange(0, 180, 12); y = L[:, at+12]/L[:, at]-1; cut = np.quantile(y, .1)
    if cut >= -.002: return None
    i, j = np.where(y <= cut); wait = np.array([np.argmax(L[a, at[b]+12:] >= L[a, at[b]]) or 999 for a, b in zip(i, j)]); return [float(v) for v in np.quantile(wait, [.25, .75, .9])/12]
def recover(w):
    q = back(tuple(float(v) for v in w))
    if q is None: return None
    a, b = max(1, round(q[0])), max(1, round(q[1])); long = int(np.ceil(q[2])); return (f'通常 {a} 到 {b} 年漲回來' if b > a else '通常一年內漲回來' if q[1] <= 1 else f'通常 {a} 年左右漲回來')+('。' if q[2] > 30 or long <= b else f'，10 次裡有 1 次要超過 {int(q[2])} 年。')
def without(s, w):
    """Take one away and share its part among the others in proportion: what happens. None = it is the only one."""
    R, e = S.futures(s.e['years']), s.e; have = np.flatnonzero(w > 1e-9)
    if len(have) < 2: return {}
    W = [w]
    for k in have: v = w.copy(); v[k] = 0; W.append(v/v.sum())
    W = np.array(W); f = E.simulate(R, W, e); m = e['money']; out = {}; Y = e['years']; good = set(E.filter_feasible(f, e, W))
    for i, k in enumerate(have, 1):
        a, b = f[0], f[i]; fall = (b[9]-a[9])*m; end = np.exp(b[0])-np.exp(a[0]); say = [f'壞的一年{"多" if fall < 0 else "少"}跌 {near(fall)}' if abs(fall) >= .002*m else '壞的一年差不多', f'第 {Y} 年底一般{"多" if end > 0 else "少"}剩 {near(end)}' if abs(end) >= .005*np.exp(a[0]) else f'第 {Y} 年底差不多']
        out[int(k)] = '拿掉它，照比例分給其他幾樣：'+'，'.join(say)+('，而且一定要付的錢會不夠穩' if 0 in good and i not in good else '')+'。'
    return out
def living(s, row):
    """Card 5: of 100 futures, how many pay everything that must be paid. Rounded down, never better than it is."""
    R, e, w = S.futures(s.e['years']), s.e, s.MX[row]; V, year, _ = E.fates(R, w, e); must = E._items(e)[0]['line'].any() or bool(E.points(e, True)) or e['floor'] > 0; n = len(V)
    if not must: c = np.eye(6)[3]; U = E.fates(R, c, e)[0]; ok = (V[:, -1] > U[:, -1]).mean(); return dict(kind='cash', ok=int(ok*100+1e-9), title=f'100 種未來裡，有 {int(ok*100+1e-9)} 種比全放現金多。', lines=['你沒有填一定要付的錢，所以這裡比的是全放現金。'])
    ok = float((year == 0).mean()); k = int(ok*100+1e-9); pay = any(o['monthly'] for o in e['outs']); y = s.tight(row); out = []; name = '生活費' if pay else '要付的錢'
    due = next((j for j, d in enumerate(s.c['needs']) if d['must'] and d['year'] in (y, y-1)), None); stop = any(i['end'] in (y, y-1) and i['end'] < e['years'] for i in e['ins']); out.append(f'最緊的是第 {y} 年'+(f'，剛付完{{{due}}}' if due is not None else '，收入剛停' if stop else '')+'。')
    if ok < 1-1e-9 and pay:
        bad = np.flatnonzero(year); hi = min(max((o['monthly'] for o in e['outs'] if not o.get('extra')), default=0.), 5000.); lo = 0.; r = R[bad]
        less = lambda v: (E.fates(r, w, {**e, 'outs': [o if o.get('extra') else {**o, 'monthly': max(o['monthly']-v, 0.), **({'less': min(o['less'], max(o['monthly']-v, 0.))} if o.get('less') else {})} for o in e['outs']]})[1] == 0).mean()
        if less(hi) >= .5:
            for _ in range(7): mid = (lo+hi)/2; lo, hi = (lo, mid) if less(mid) >= .5 else (mid, hi)
            out.append(f'不夠的那些，有一半只要一開始就每月少花 {int(np.ceil(hi/50)*50):,} 元，就過得去。')
        else: out.append('不夠的那些，少花一點也不容易補回來。')
    return dict(kind='pay', ok=k, title=f'{name}，100 種未來裡{"全部都夠" if ok > 1-1e-9 else f"有 {k} 種都夠" if k else "不到 1 種夠"}。', lines=out)
def others(s, mine):
    """Card 6: five portfolios from all cash to all stocks, next to the one on the page."""
    ok, F = s.ok, s.F[s.ok]; p = s.t.p() @ s.t.S; best = lambda m: int(np.where(m, p, -9).argmax()) if m.any() else None; i = mine; calm, bold = best(F[:, 8] <= .8*F[i, 8]), best((F[:, 8] >= 1.2*F[i, 8]) & (F[:, 0] > F[i, 0])); W = [np.eye(6)[3]]; name = ['全部現金']; other = None if s.mine is None or s.alike(s.mine, s.t.recommend()) else s.t.recommend() if s.stay else s.mine
    if 3 in (s.e.get('avoid') or []): W, name = [], []
    for n, j in (('穩一點', calm), ('你的', mine), ('冒險一點', bold), ('照你的回答' if s.stay else '你一開始挑的', other)):
        if j is not None: W.append(s.MX[ok[j]]); name.append(n)
    if s.mine is None and s.wish is not None: W.append(s.MX[s.wish]); name.append('你一開始挑的')      # not one of the safe ones
    full = [w for t, w in E.ready_mixes(s.e.get('avoid') or []) if t == 10]
    if full: W.append(full[0]); name.append('全部股票')
    W = np.array(W); keep = [k for k, w in enumerate(W) if name[k] == '你的' or np.abs(w-s.MX[ok[mine]]).sum() > 1e-6]; W, name = W[keep], [name[k] for k in keep]; f = E.simulate(S.futures(s.e['years']), W, s.e); good = set(E.filter_feasible(f, s.e, W)); me = f[name.index('你的')]; Y = s.e['years']; must = E._items(s.e)[0]['line'].any(); out = []
    for k, (n, v) in enumerate(zip(name, f)):
        d = np.exp(v[0])-np.exp(me[0]); left = tens(v); fall = f'壞的一年 10 萬會剩 {left:.1f} 萬' if v[9] < -.002 else '壞的一年也幾乎不會跌'; own = '' if f'{left:.1f}' == f'{tens(me):.1f}' else f'，你的是 {tens(me):.1f} 萬'; say = f'第 {Y} 年底一般剩 {big(np.exp(v[0]))}，{fall}。' if n == '你的' else f'第 {Y} 年底一般{"多" if d > 0 else "少"}剩 {near(d)}，{fall}{own}。'
        if k not in good and n != '你的': say += f'一定要付的錢，付得出來的機會是 {T.chance(E.surest(v))}，不夠穩。' if must else '它超過你設的限制。'
        out.append(dict(name=n, safe=n == '你的' or k in good, end=float(np.exp(v[0])), text=say, swings=float(v[8]), change=None if n not in ('你一開始挑的', '照你的回答') else 'mine' if n == '你一開始挑的' else 'answers', weights=[float(q) for q in W[k]]))
    out.sort(key=lambda o: (o['swings']))      # from calm to bold
    far = np.linspace(0, len(ok)-1, min(400, len(ok))).astype(int); return dict(bars=out, dots=[[round(float(F[j, 8]), 4), round(float(np.exp(F[j, 0])))] for j in far], calm=calm)
def make(s):
    """All seven. The page draws them, it works nothing out."""
    j = s.shown(); row = int(s.ok[j]); w = s.MX[row]; f = s.F[row]; e = s.e; m, Y = e['money'], e['years']; o = others(s, j); gone = without(s, w); L = s.lines(); M = S.M
    blocks = [dict(k=int(k), name=M.ASSETS[k], share=round(float(w[k])*100), yuan=T.about(w[k]*m), job=JOB[k], pay=T.about(w[k]*M.YIELD[k]*m), fee=T.about(w[k]*M.MER[k]*m), gone=gone.get(int(k))) for k in np.argsort(-w, kind='stable') if w[k] > 1e-9]
    soft = o['calm']; g = None if soft is None else s.F[s.ok[soft]]; often = Y/10
    two = None if g is None else [['壞的一年，10 萬剩', f'{tens(f):.1f} 萬', f'{tens(g):.1f} 萬'], [f'第 {Y} 年底，一般剩', big(np.exp(f[0])), big(np.exp(g[0]))], [f'第 {Y} 年底，運氣差剩', big(np.exp(f[1])), big(np.exp(g[1]))]]
    return dict(why=why(s), trade=trade(s), worst=worst(s, row), mix=dict(text=character(w), blocks=blocks, pay=T.about(float(f[4])*m), fee=T.about(float(w @ M.MER)*m)), end=dict(year=Y, today=big(np.exp(f[0])/(1+s.c.get('grow', 0.))**Y), usual=big(np.exp(f[0])), low=big(np.exp(f[1]))), bad=dict(left=round(tens(f), 1), loss=bool(f[9] < -.002), back=recover(w), often='10 年裡大約會碰到 1 次', count=f'{Y} 年裡大約會碰到 {round(often)} 次' if often >= 1.5 else '10 年裡大約會碰到 1 次'), living=living(s, row), others={k: v for k, v in o.items() if k != 'calm'}, accept=dict(two=two, weights=None if soft is None else [float(v) for v in s.MX[s.ok[soft]]], done=s.kept, back=bool(s.shaky)), life=dict(line=L['asset'][1], need=L['need'] if L['kind'] == 'need' else None, events=[dict(year=n['year'], text=f'{{{i}}}') for i, n in enumerate(s.c['needs'])]+[dict(year=y, text='收入停') for y in sorted({i['end'] for i in e['ins'] if i['end'] < Y})[:1]]))
