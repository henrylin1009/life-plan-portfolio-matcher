"""What two portfolios mean for this one client. The program works out one sheet: the money at the moments of this life, three questions with their numbers, and what could be changed. The AI only puts the sheet into words, and every number it writes is checked against it.
Which question matters, what is said about it and what could be changed is chosen here, never by the AI. All amounts are in today's money and pay for the goals too."""
import copy, json, re, sys
import numpy as np
import ai, askai, engine as E, lang, record, say, session as S, spans
CLEAR = .03; TIGHT = .15; STEP = 50; LATER = 5; HALF = .5        # two amounts differ clearly, two amounts at the tightest moment differ clearly, dollars a month, years, and the most that is taken off the spending
NAMES = {'穩一點': '穩的', '衝一點': '衝的', '配息少一點': '配息少的', '配息多一點': '配息多的'}
def at(l, a):
    """A line of the picture at one age, after a step at that age."""
    return next((v+(w-v)*(a-x)/(y-x) for (x, v), (y, w) in zip(l, l[1:]) if x <= a < y), l[-1][1])
def flows(form, a):
    """What comes in and goes out in a month at this age, goals too. A sum paid in one go is not a monthly cost."""
    p = form['plan']; a = min(a, p['end']-1); come, go = at(p['income'], a), at(p['living'], a); start = {b['id']: b['points'][0][0] for b in p['blocks'] if not b.get('off')}
    for b in p['blocks']:
        l = b['points']; end = start.get(b.get('until'), p['end']) if b.get('until') is not None else l[-1][0]; one = l[1][0] == l[0][0]+1 and (len(l) == 2 or l[2][0] == l[1][0])
        if b.get('off') or not l[0][0]+one <= a < end: continue
        if b['dir'] == 'in': come += at(l, a)
        else: go += at(l, a)
    return come, go
def moments(s, form, whole):
    """[(month, label)]: now, 3 years, after each big payment, retirement, 80, the end."""
    c = whole or s.c; Y = c['years']; age = c.get('age') or 0; names = c.get('names') or []; stop = spans.stop(s); out = {0: '現在'}
    if Y > 3: out[36] = say.when(s, 3)
    for j, n in enumerate(c['needs']):
        if n['must'] and n['year'] < Y: out[n['year']*12] = f'{say.when(s, n["year"])}，{spans.paid(names[j] if j < len(names) else "大筆支出")}'
    if stop: out[stop*12] = f'{say.when(s, stop)}，退休'
    if age and age < 80 < age+Y: out.setdefault((80-age)*12, '80 歲')
    out[Y*12] = f'{say.when(s, Y)}，最後'; return sorted(out.items())
def key_moment(s):
    """The moment of the first question: retirement, or 80 for who has stopped already, or the end."""
    stop = spans.stop(s); age = s.c.get('age') or 0; Y = s.e['years']; y = stop or (80-age if age and age < 80 < age+Y else Y); return y*12, say.when(s, y)
def side(s, row, form, whole):
    """Everything about one portfolio. Kept with the client, because the same one comes back in the next question and at the end."""
    keep = s.__dict__.setdefault('sides_', {}); k = int(row)
    if k in keep: return keep[k]
    v, = spans.views(s, (k,), whole); at = {m: i for i, m in enumerate(v['at'])}; rows = []; money = float(s.e['money']); n = len(v['near']['low'])-1; low, high = v['band'][0], v['band'][-1]
    for m, name in moments(s, form, whole):
        i = at[m]; need = float(v['need'][i]) if v['need'] is not None else 0.; goal = float(v['goal'][i]) if whole else None; come, go = flows(form, form['plan']['age']+m//12); mid = float(v['mid'][i])
        rows.append(dict(at=m, name=name, bad=float(low[i]), mid=mid, good=float(high[i]), need=need, goal=goal, over=mid-(goal if whole else need), come=come, go=go, months=mid/go if go >= 1 else None))
    m, when = key_moment(s); i = at[m]; y, name, once = spans.middle(s, whole); j = at[y*12]; q = dict(mid=float(v['mid'][j]), bad=float(low[j]))
    keep[k] = dict(row=k, rows=rows, when=when, mid=float(v['mid'][i]), bad=float(low[i]), needs=v['needs'], goals=v['goals'], low=float(v['near']['low'][-1]), tight=dict(name=spans.paid(name) if once else say.when(s, y), **q) if name and y*12 != m else None, after=dict(name=spans.paid(name), **q) if name and once else None, span=f'{n//12} 年內' if n >= 12 else f'{n} 個月內', pay=float(s.F[k, 4])*money); return keep[k]
# ---------- what could be changed, so that the goals are done in 90 of 100
def cut(form, v):
    """Spend v less a month until the work stops, or to the end when it has stopped already."""
    f = copy.deepcopy(form); p = f['plan']; stop = askai.stop_of(p); l = p['living']
    if not stop or stop <= p['age']: p['living'] = [[a, max(0., q-v)] for a, q in l]; return f
    i = next((i for i, (a, b) in enumerate(zip(l, l[1:])) if a[0] == stop == b[0]), None); pre, post = (l[:i+1], l[i+1:]) if i is not None else ([q for q in l if q[0] < stop]+[[stop, at(l, stop)]], [[stop, at(l, stop)]]+[q for q in l if q[0] > stop])
    p['living'] = [[a, max(0., q-v)] for a, q in pre]+post; return f
def later(form, n): f = copy.deepcopy(form); askai.one(f, dict(what='retire', years=n)); return f
def smaller(form, i, k):
    f = copy.deepcopy(form); b = f['plan']['blocks'][i]; b['points'] = [[a, v*k] for a, v in b['points']]
    if b.get('price'): b['price'] *= k
    return f
def first(n, ok):
    """The smallest step from 1 to n that is enough. More is never worse, so half of them are ruled out each time. None = not even the last one."""
    if n < 1 or not ok(n): return None
    lo, hi = 0, n
    while hi-lo > 1: mid = (lo+hi)//2; lo, hi = (lo, mid) if ok(mid) else (mid, hi)
    return hi
def changes(s, row, form):
    """The smallest single changes with which this portfolio does the goals in 90 of 100, in words, at most two. Everything is worked out again in the same futures."""
    keep = s.__dict__.setdefault('ways_', {}); k = int(row)
    if k in keep: return keep[k]
    w = s.MX[k]; sure = s.e['sure']; p = form['plan']; age = p['age']; stop = askai.stop_of(p); working = bool(stop) and stop > age; got = []
    def ok(f):
        try: c = S.whole(f)
        except askai.No: return False
        if c is None: return False
        e = E.without_goals(c); return float((E.fates(S.futures(e['years']), w, e)[1] == 0).mean()) >= sure-1e-9
    now = min(v for a, v in p['living'] if not working or a <= stop); n = first(int(now*HALF//STEP), lambda i: ok(cut(form, i*STEP)))
    if n: got.append((n*STEP/max(now, 1), f'{"退休前" if working else ""}每月少花 {n*STEP:,} 元'))
    if working:
        def years(i):
            try: return ok(later(form, i))
            except askai.No: return False
        n = first(min(LATER, p['end']-stop-2), years)
        if n: got.append((n/LATER/2, f'晚 {n} 年退休，改成 {stop+n} 歲'))
    best = None
    for i, b in enumerate(p['blocks']):                           # each goal on its own, the one that has to give up the least
        if b['dir'] == 'in' or b.get('must') or b.get('off'): continue
        l = b['points']; one = l[1][0] == l[0][0]+1; full = b.get('price') or l[0][1]*(12 if one else 1); step = STEP if not one else 1e4 if full >= 1e5 else 1e3; n = first(int((full-1)//step), lambda j: ok(smaller(form, i, 1-j*step/full)))
        if n and (best is None or n*step/full < best[0]): left = full-n*step; best = n*step/full, f'目標「{b["name"]}」改成{"" if one else "每月 "}{say.big(left) if one else f"{left:,.0f} 元"}'
    if best: got.append(best)
    keep[k] = [t for _, t in sorted(got, key=lambda g: g[0])[:2]]; return keep[k]
# ---------- the three questions
def pair(a, b, x, y, to):
    """One number for both sides, or said once when it is the same."""
    x, y = to(x), to(y); return f'兩邊都是 {x}' if x == y else {a: x, b: y}
def goals_of(form): return [b['name'] for b in form['plan']['blocks'] if b['dir'] == 'out' and not b.get('must') and not b.get('off')]
def findings(s, d, form, whole):
    """The sheet for two portfolios: {enough, bear, change (only when it is needed)}, what each side is good at, and the numbers that have to be in the words."""
    a, b = (NAMES[c['name']] for c in d['cards']); A, B = (side(s, c['row'], form, whole) for c in d['cards']); big = say.big; n = spans.times; when = A['when']; two = lambda k, to=big: pair(a, b, A[k], B[k], to); far = lambda x, y, r=CLEAR: abs(x-y) > r*max(x, y, 1.)
    enough = {'需求，100 種市場裡做得到': two('needs', n)} if A['needs'] is not None else {}
    if whole: enough['目標也一起做，100 種市場裡做得到'] = two('goals', n)
    enough[f'{when}總共的錢，一般運氣'] = two('mid'); enough[f'{when}總共的錢，運氣差'] = two('bad'); t, u = A['tight'], B['tight']
    if t and far(t['mid'], u['mid'], TIGHT) and big(t['mid']) != big(u['mid']): enough[f'最緊的時候，{t["name"]}，一般運氣還剩'] = {a: big(t['mid']), b: big(u['mid'])}
    good = {a: [], b: []}; more = lambda k, r, words: far(A[k], B[k], r) and good[a if A[k] > B[k] else b].append(words)
    more('low', .01, '前幾年運氣差時少得比較少')
    if whole and abs(A['goals']-B['goals']) > 2: good[a if A['goals'] > B['goals'] else b].append('比較常做得到目標')
    if A['needs'] is not None and abs(A['needs']-B['needs']) > 2: good[a if A['needs'] > B['needs'] else b].append('比較常付得出需求')
    then = '退休那年' if spans.stop(s) else '後來'; more('mid', CLEAR, f'一般運氣時，{then}的錢比較多'); more('bad', CLEAR, f'運氣差時，{then}的錢比較多')
    if a not in ('穩的', '衝的'): good[b if s.F[B['row'], 4] > s.F[A['row'], 4] else a].insert(0, '每年領到的配息比較多')
    years = min(3, s.e['years']); out = dict(names=[a, b], whole=bool(whole), good=good, enough=enough, bear={'現在的錢': big(s.e['money']), f'前 {years} 年運氣差時，最低剩': two('low')})
    if whole:
        short = [(m, z) for m, z in ((a, A), (b, B)) if z['goals'] < round(100*s.e['sure'])]
        if short: out['change'] = {f'{m}：要在 100 種市場裡有 {s.e["sure"]*100:.0f} 種做得到目標，選一樣就夠': changes(s, z['row'], form) or '試過少花、晚退休、目標小一點，單獨一樣都不夠' for m, z in short}
    return out
def table(z):
    """The moments of one portfolio in words, for Ask AI and the adviser."""
    big = say.big; return [{'時候': r['name'], '運氣差': big(r['bad']), '一般': big(r['mid']), '運氣好': big(r['good']), '需求要有': big(r['need']), **({'需求加目標要有': big(r['goal'])} if r['goal'] is not None else {}), '一般比要有的': ('多 ' if r['over'] >= 0 else '少 ')+big(abs(r['over'])), '每月收入': f'{round(r["come"], -1):,.0f} 元', '每月支出': f'{round(r["go"], -1):,.0f} 元', **({'一般的錢夠花': f'{r["months"]:.0f} 個月'} if r['months'] is not None else {})} for r in z['rows']]
