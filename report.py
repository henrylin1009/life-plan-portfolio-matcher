"""The two reports from the last page: one for the client, one for the adviser. Only facts and sentences are put together here, the page draws them.
Every number comes from the model or from what the client put in. No AI."""
import copy
import numpy as np
import ending, engine as E, learn, market as M, say, session as S, you, yours
CASH = np.eye(6)[3]

def facts(d):
    """What the page knows about each answer: name, value, was it only a first guess. Only short plain texts are let in."""
    out = []
    for f in d if isinstance(d, list) else []:
        if isinstance(f, dict) and all(isinstance(f.get(k), str) and 0 < len(f[k]) <= 60 for k in ('k', 'n')) and isinstance(f.get('t'), str) and 0 < len(f['t']) <= 120: out.append(dict(k=f['k'], n=f['n'], t=f['t'], g=bool(f.get('g'))))
    return out[:60]

def months(s):
    """What is left over or missing in a month, year by year, in today's money. Only what must be paid every month: a sum paid in one go is not in here, see sums()."""
    e = s.e; every = lambda L: [n for n in L if not n.get('once')]; f = E._stretch(e, every(e['ins']))-np.maximum(E._stretch(e, every(E._musts(e))), 0); up = 1+e.get('grow', 0.)
    return [round(float(f[12*y])/up**y) for y in range(e['years'])]
def sums(form, a):
    """What must be paid in one go from this age on, oldest first: [(age, name, amount of today)]."""
    out = []
    for b in ((form or {}).get('plan') or {}).get('blocks') or []:
        l = b['points']
        if b.get('must') and not b.get('off') and b['dir'] == 'out' and l[0][0] >= a and l[1][0] == l[0][0]+1 and (len(l) == 2 or l[2][0] == l[1][0]): out.append((l[0][0], b['name'], l[0][1]*12))
    return sorted(out)

def life(s, form):
    """The things on the way, oldest first."""
    p = (form or {}).get('plan'); out = []
    if not p: return out
    now = p['age']; stop = S_stop(p)
    for b in p.get('blocks') or []:
        if b.get('off') or b['name'] == '房租': continue
        l = b['points']; a, z = l[0][0], l[-1][0]; one = z <= a+1; big = len(l) > 2 and l[1][0] == a+1 and l[2][0] == a+1
        text = f'先付 {say.big(l[0][1]*12)}，之後每月 {l[2][1]:,.0f} 元' if big else f'一次 {say.big(l[0][1]*12)}' if one else f'每月 {l[0][1]:,.0f} 元，到 {z:.0f} 歲'
        out.append(dict(age=a, name=b['name'], text=text, must=bool(b.get('must')), inc=b['dir'] == 'in'))
    if stop and stop > now: out.append(dict(age=stop, name='退休', text='薪水停了', must=True, inc=False))
    return sorted(out, key=lambda o: o['age'])
def S_stop(p):
    import askai
    return askai.stop_of(p)

def wanted(s, form):
    """What the client would like. The amounts leave it out. rent: it goes on and on because the home it waits for is not in them."""
    B = ((form or {}).get('plan') or {}).get('blocks') or []; ids = {b['id'] for b in B if not b.get('must') and not b.get('off')}; names = [o['name'] for o in life(s, form) if not o['must'] and not o['inc']]
    return dict(wants=names, words=f'剩多少錢的數字只算需求，不含目標：{"、".join(names)}。' if names else '', rent=any(b['name'] == '房租' and b.get('until') in ids for b in B if b.get('until') is not None))

def together(s, form, row):
    """The same portfolio in the same futures when the goals must be paid too, and rent stops at the home. None = there is no goal."""
    import askai
    W = wanted(s, form); c = S.whole(form) if W['wants'] else None
    if c is None: return None
    L = min(say.look(s), c['years']); got, bad, _ = askai.numbers(s, c, s.MX[row], L, c['years']); n = 100-ending.missed(bad); need = 100-ending.missed(float((E.fates(S.futures(s.e['years']), s.MX[row], s.e)[1] > 0).mean())); when = say.when(s, L)
    return dict(n=n, need=need, names=W['wants'], text=W['words'], all=f'目標也一起做，{when}一般剩 {got[when+"一般有"]}。', low=('買了就不用再付房租，所以沒有比較緊。' if W['rent'] and n > need else '') if n >= 100*s.e['sure'] else f'目標還沒到 {s.e["sure"]*100:.0f} 個，不夠穩。')

def gap(s, net, form):
    """A month in retirement: how much has to come out of the savings. None = nobody retires in this plan."""
    e = s.e; stop = max((i['end'] for i in e['ins'] if i.get('pay') and i['end'] < e['years']), default=None)
    y = stop if stop is not None else 0 if (s.c.get('age') or 0) >= 60 else None
    if y is None or y >= len(net): return None
    v = net[y]; when = say.when(s, y) if y else '現在'
    more = [f'另外 {a} 歲的{n}，一次要付 {say.big(m)}。' for a, n, m in sums(form, (s.c.get('age') or 0)+y)[:3]]; return dict(at=y, v=v, more=more, text=f'{when}起，每月要從存款拿 {say.big(-v)}。' if v < -5 else f'{when}起，每月的收入夠付一定要付的錢。')

def parts(l, stop):
    """A line of the plan before and after the stop. Without a stop everything is the first part."""
    i = next((i for i, (a, b) in enumerate(zip(l, l[1:])) if a[0] == stop == b[0]), None) if stop else None
    if i is not None: return l[:i+1], l[i+1:]
    return ([q for q in l if q[0] < stop]+[[stop, yours.at(l, stop)]], [[stop, yours.at(l, stop)]]+[q for q in l if q[0] > stop]) if stop and l[0][0] < stop < l[-1][0] else (l, [])
def pension_at(p): return next((i for i, b in enumerate(p.get('blocks') or []) if b['name'] == '退休金' and b['dir'] == 'in' and not b.get('off') and max(v for _, v in b['points']) > 0), None)
def items(form):
    """Every amount of the plan that can turn out differently, as (key, name, the way that hurts, how much now, the plan with it k times as large). Goals are left out, they do not count for "enough". What the client does not have is left out too."""
    p = form['plan']; stop = S_stop(p); out = []
    if stop and stop <= p['age']: stop = None
    def line(k, part):
        def f(t): d = copy.deepcopy(form); q = parts(d['plan'][k], stop); d['plan'][k] = [[a, v*(t if i == part else 1)] for i in (0, 1) for a, v in q[i]]; return d
        return f
    def block(i): return lambda t: yours.smaller(form, i, t)
    def cash(t): return {**copy.deepcopy(form), 'money': form['money']*t}
    for k, names, bad in (('income', (('inc', '薪水'), ('pen', '退休金')) if stop else (('pen', '每月的收入'),), -1), ('living', (('out', '現在的花費'), ('rout', '退休後的花費')) if stop else (('out', '每月的花費'),), 1)):
        for i, (key, name) in enumerate(names):
            v = max((v for _, v in parts(p[k], stop)[i]), default=0)
            if v > 0: out.append((key, name, bad, parts(p[k], stop)[i][0][1] or v, line(k, i)))
    pen = pension_at(p) if stop else None                        # a block of its own, right after the pay
    if pen is not None: out.insert(1 if out and out[0][0] == 'inc' else 0, ('pen', '退休金', -1, p['blocks'][pen]['points'][0][1], block(pen)))
    if form['money'] > 0: out.append(('have', '現在有的錢', -1, form['money'], cash))
    for i, b in enumerate(p.get('blocks') or []):
        if i != pen and not b.get('off') and (b.get('must') or b['dir'] == 'in'): out.append((f'e{b["id"]}v', b['name'], -1 if b['dir'] == 'in' else 1, None, block(i)))
    return out
def count(s, form, row):
    """The part of the futures in which this one portfolio pays everything that must be paid, with another plan. None = that plan can not be drawn."""
    try: c = E.without_goals(S.clean(form))
    except S.Bad: return None
    return float((E.fates(S.futures(c['years']), s.MX[row], c)[1] == 0).mean())
of100 = lambda v: int(v*100+1e-9)                                # rounded down, as everywhere
STEP = .1; SHOWN = 4                                             # every amount is moved by a tenth; how many are shown
def worse(s, form, row):
    """Each amount a tenth worse, one at a time, the portfolio stays. now: as it is, rows: the ones that cost the most first, better: what the client can do, a tenth the other way, the one that helps most."""
    now = count(s, form, row); L = items(form); rows = [dict(key=k, name=n, less=way < 0, ok=count(s, f(1+STEP*way), row)) for k, n, way, _, f in L]; rows = sorted((q for q in rows if q['ok'] is not None and of100(q['ok']) < of100(now)), key=lambda q: q['ok'])
    can = [dict(key=k, name=n, by=None if v is None else v*STEP, ok=count(s, f(1-STEP), row)) for k, n, way, v, f in L if way > 0]; top = max((q for q in can if q['ok'] is not None), key=lambda q: q['ok'], default=None)
    done = lambda q: dict(q, ok=of100(q['ok'])); return dict(now=of100(now), rows=[done(q) for q in rows[:SHOWN]], better=done(top) if top and of100(top['ok']) > of100(now) else None)
def helps(s, form, row, page):
    """The one change that helps most, the same as on the last page. early: how much less a month it takes when only the years until the stop are cut, None when that is not the change or not enough."""
    b = page.get('best')
    if not b or not b['helps'] or not page.get('trouble'): return None
    top = min(b['tried'], key=lambda g: g['part']); early = None; stop = S_stop(form['plan'])
    if '少花' in top['text'] and stop and stop > form['plan']['age']:
        now = min(v for a, v in form['plan']['living'] if a <= stop); n = yours.first(int(now*yours.HALF//10), lambda i: (count(s, yours.cut(form, i*10), row) or 0) >= 1-top['part']-1e-9); early = n and n*10
    return dict(text=top['text'], was=100-ending.missed(page['trouble']['part']), ok=100-ending.missed(top['part']), early=early)
def sides(s):
    """How often the client took the calmer and the bolder of the two, and how often neither."""
    F = s.F; out = dict(calm=0, bold=0, n=len(s.log))
    for q in s.log:
        if q['y'] == 5 or q.get('view') == 'pay': continue
        a, b = (q['a'], q['b']) if q['y'] in (0, 1, 4) else (q['b'], q['a'])
        if F[a, 8] != F[b, 8]: out['calm' if F[a, 8] < F[b, 8] else 'bold'] += 1
    return out
def stocks(s, row, cash):
    """Said when nearly everything is stocks, with the reason only where it is one: cash alone would not do, or the client leans that way."""
    if float(s.MX[row][[0, 1, 4, 5]].sum()) < .9-1e-9: return None
    return '幾乎全是股票，因為計畫需要成長。' if cash is not None and cash < 100*s.e['sure'] else '幾乎全是股票，因為喜好偏衝。' if you.lean(s) == 'bold' else '幾乎全是股票。'
def mixed(s, r): w = s.MX[int(r)]; return [dict(k=k, name=say.NAMES[k], share=round(float(w[k])*100)) for k in range(6) if w[k] > 1e-9]
def asked(s):
    """Every comparison: both in full, which one was taken, and whether it did not fit the answers before it."""
    out = []
    for q in s.log:
        y = q['y']; a, b = (q['a'], q['b']) if y in (0, 1, 4) else (q['b'], q['a']); out.append(dict(n=q['n'], got=mixed(s, a), left=mixed(s, b), how='差不多，選不出來' if y == 5 else '跟前面選的方向不一樣' if q.get('odd') else '直接選', case=bool(q.get('case'))))
    return out

def near(r):
    """Everything the page of the closest portfolios offered, the picked one marked. bolder: the picked one swings clearly more than the steadiest one offered."""
    import choices
    s = r.s; whole = r.whole(); got = choices.page(s, r.form, whole); J = choices.rows(s, r.form, whole); me = s.shown(); out = []; money = s.e['money']
    for j, q in zip(J, got['rows']):
        k = int(s.ok[j]); v = yours.side(s, k, r.form, whole); out.append(dict(name=q['name'], far=q['far'], mix=q['mix'], needs=v['needs'], goals=v['goals'], when=v['when'], span=v['span'], mid=say.big(v['mid']), bad=say.big(v['bad']), low=say.big(v['low']), pay=say.big(v['pay']), fee=float(s.MX[k] @ M.MER)*money, took=j == me))
    swing = [float(s.F[int(s.ok[j]), 8]) for j in J]; return dict(rows=[dict(q, fee=f'{q["fee"]:,.0f} 元') for q in out], fee=sum(q['fee'] < next(p['fee'] for p in out if p['took'])-.5 for q in out), dear=sum(q['fee'] > next(p['fee'] for p in out if p['took'])+.5 for q in out), bolder=float(s.F[int(s.ok[me]), 8]) >= min(swing)*(1+choices.CLEAR))      # fee, dear: how many of them cost less and more

def make(r, page, F):
    """page: the last page. F: the client's answers from facts()."""
    s = r.s; row = int(s.ok[s.shown()]); must = page['living']['kind'] == 'pay'; net = months(s); mine = yours.side(s, row, r.form, r.whole()); after = mine['after']
    cash = int((E.fates(S.futures(s.e['years']), CASH, s.e)[1] == 0).mean()*100+1e-9) if must else None; bills = [o['name'] for o in life(s, r.form) if o['must'] and not o['inc'] and o['name'] != '退休']
    out = dict(must=must, level=say.fit(s)['level'] if must else None, top=say.fit(s)['best'], ok=page['living']['ok'], cash=cash, taste=you.lean(s), stocks=stocks(s, row, cash), sides=sides(s), mix=mixed(s, row), bills=bills, last=page['lives']['last'], lives=page['lives'], together=page['together'], hundred=page.get('hundred'),
                low=say.big(mine['low']), span=mine['span'], money=say.big(s.e['money']), after=after and dict(name=after['name'], bad=say.big(after['bad'])), gap=gap(s, net, r.form), worse=worse(s, r.form, row) if must else None, best=helps(s, r.form, row, page) if must else None, similar=near(r), asked=asked(s), clash=bool(you.ask(s, s.no)), facts=F, changed=r.changed, back=page['back_for'])
    h = page.get('hundred')
    if h:                                                        # one count in the whole report, the same as on the page: in how many of the hundred lives the money lasts
        out.update(ok=h['n'], cash=h['cash'], worse=h['worse'], together=None, best=None, stocks=stocks(s, row, h['cash']+100*s.e['sure']-80), level='green' if h['n'] >= 80 else 'yellow' if h['n'] >= 50 else 'red')
        for q, o in zip(out['similar']['rows'], h['others']): q['needs'] = o['n']
    return out

def told(form):
    """The plan in the client's words, only to see what was changed between two tries."""
    import facts as sheet                                        # facts in this file is another thing
    p = (form or {}).get('plan'); o = {}
    if not p: return o
    stop = S_stop(p); at = lambda k, i: p[k][i][1]; o['可以投資的錢'] = say.big(form['money']); o['現在每月的收入'] = f'{at("income", 0):,.0f} 元'; o['現在每月的生活費'] = f'{at("living", 0):,.0f} 元'
    if stop and (last := sheet.path(p['income'], stop).get('退休前最後一年')): o['退休前最後一年每月的收入'] = last.replace('每月 ', '')+' 元'
    if stop: o['退休'] = f'{stop:.0f} 歲'; i = pension_at(p); o['退休金'] = f'{at("income", -1) if i is None else p["blocks"][i]["points"][0][1]:,.0f} 元'; o['退休後每月的生活費'] = f'{at("living", -1):,.0f} 元'
    for b in p.get('blocks') or []:
        if stop and b['name'] == '退休金' and b['dir'] == 'in' and not b.get('off'): continue
        l = b['points']; v = b.get('price') or (l[0][1]*12 if l[1][0] <= l[0][0]+1 else l[0][1]); o[b['name']] = '不算進去' if b.get('off') else f'{l[0][0]:.0f} 歲，{say.big(v)}'+('' if b.get('must') else '，目標')
    return o
def diff(old, new):
    a, b = told(old), told(new); return [dict(n=k, a=a.get(k) or '沒有', b=b.get(k) or '沒有') for k in dict.fromkeys([*a, *b]) if a.get(k) != b.get(k)]
