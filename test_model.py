"""The model against sums done by hand, one month at a time: the account, every number of the table, need line, the gap above it, the gap card, the best portfolio, and that one changed fact changes everything after it.
python3 test_model.py [sums | shape | less | hold | elsewhere | rules | gap [0/3 1/3 2/3]]   (no word = all; the parts can run side by side)"""
import sys
import numpy as np
import engine as E, market as M, session as S
def same(a, b):
    """The same numbers everywhere. A number that is not worked out (nan) is the same as another one that is not."""
    a, b = np.asarray(a), np.asarray(b); return np.array_equal(a, b, equal_nan=True) if a.dtype.kind == b.dtype.kind == "f" else np.array_equal(a, b)
def times(n, y):
    """How many times the first year's amount a line is in year y (0 = the first year of the plan)."""
    s = n.get('shape') or [[n['start']+1, 1.]]; y += 1
    if y >= s[-1][0]: return s[-1][1]
    (a, p), (b, q) = next((u, v) for u, v in zip(s, s[1:]) if u[0] <= y < v[0]); return p+(q-p)*(y-a)/(b-a)
def by_hand(R, w, c):
    """One future. Musts are paid first, then what can be cut, as far as a tenth more than the need line is left, then wishes in order. What cannot be paid is not paid: the account never goes below 0."""
    soft = lambda n: min(n.get('less', 0.), n['monthly']); held = lambda m: max([n['amount'] for n in c.get('keep') or [] if n['year']*12 == m+1 and n['must']], default=0.); keep = {}; rest = c['floor']                # keep: a tenth more than the need line after each month, straight from its meaning
    for m in range(c['years']*12-1, -1, -1):
        y = m//12; rest = max(rest, held(m)); keep[m] = 1.1*rest; pay = sum((n['monthly']-(soft(n) if k == 'outs' else 0))*times(n, y)*(1+c['grow'])**y*sign for k, sign in (('outs', 1), ('ins', -1)) for n in c[k] if n['start'] <= y < n['end'])+sum(n['amount'] for n in c['needs'] if n['must'] and n['year']*12 == m+1); rest = max(0., rest+pay)/(1+.024-.0013)**(1/12)
    asked = got = 0.; cut = False; put = float(c['money'])
    v = float(c['money']); g = top = start = 1.; fall = 0.; years = []; took = 0.; worth = [v]; good = True; wish = [True]*len(E.wishes(c)); book = []
    for m in range(c['years']*12):
        y = m//12; last = m % 12 == 11; r = float(R[m] @ w.astype('f4')); before = v; gain = v*r; v += gain; g *= 1+r; top = max(top, g); fall = max(fall, 1-g/top)
        if last: years.append(g/start-1); start = g
        price = (1+c['grow'])**y; comes = sum(n['monthly']*times(n, y)*price for n in c['ins'] if n['start'] <= y < n['end'])
        must = sum((n['monthly']-soft(n))*times(n, y)*price for n in c['outs'] if n['start'] <= y < n['end'])+sum(n['amount'] for n in c['needs'] if n['must'] and last and n['year'] == y+1)
        wants = [n['amount'] if last and n['year'] == y+1 else 0. for n in E.wishes(c)]; v += comes; put += max(0., comes-must-sum(wants)); paid = min(must, v); short = must-paid; good &= short <= 1e-6; v -= paid
        if last: there = held(m)
        want = sum(soft(n)*times(n, y)*price for n in c['outs'] if n['start'] <= y < n['end']); give = min(want, max(0., v-keep[m])); cut |= give < want-1e-6; asked += want; got += give; paid += give; v -= give
        for j, a in enumerate(wants):
            give = min(a, v); wish[j] &= give >= a-1e-6; paid += give; v -= give
        good &= not last or v >= there-1e-6; took += max(0., paid-comes); worth.append(v+took); book.append((before+comes+gain-paid, v, v-short)); assert v >= 0
    # what it takes, in cash, to pay everything still to come: from the last month back
    need = c['floor']; cost = 0.; least = 1e18; rate = (1+.024-.0013)**(1/12)
    for m in range(c['years']*12-1, -1, -1):
        y = m//12; need = max(need, held(m)); have = book[m][1]; year = 12*sum((n['monthly']-soft(n))*times(n, y)*(1+c['grow'])**y for n in c['outs'] if n['start'] <= y < n['end']); big = max(need, year)
        if big > 1e-9: cost += np.exp(-min(9, max(-1, (have-need)/big))/.5); least = min(least, have-need)
        net = sum((n['monthly']-(soft(n) if k == 'outs' else 0))*times(n, y)*(1+c['grow'])**y*sign for k, sign in (('outs', 1), ('ins', -1)) for n in c[k] if n['start'] <= y < n['end'])+sum(n['amount'] for n in c['needs'] if n['must'] and n['year']*12 == m+1); need = max(0., need+net)/rate
    return dict(put=put, cut=cut, share=got/asked if asked else 1., cost=cost/(c['years']*12), least=least if least < 1e18 else 0., v=v, book=book, worth=worth[1:], fall=fall, years=years, good=good, wish=wish)
def plan(rng, y, tight=1):
    n = lambda k: range(int(rng.integers(0, k))); at = lambda: int(rng.integers(0, y)); some = lambda lo, hi: dict(monthly=float(rng.integers(lo, hi)*100), start=(s := at()), end=int(rng.integers(s+1, y+1)))
    c = dict(money=float(rng.integers(5, 60)*1e4), years=y, goal=2e5, floor=float(rng.integers(0, 4)*1e4), max_fall=1., avoid=[], sure=float(rng.choice([.9, .8, .95])), grow=float(rng.choice([0, .021])), cap=float(rng.choice([.3, 1.])), against='cash', now=None, most=15)
    c['ins'] = [some(5, 60) for _ in n(4)]; c['outs'] = [some(5, 60*tight) for _ in range(int(rng.integers(1, 4)))]; c['needs'] = [dict(year=at()+1, amount=float(rng.integers(1, 9)*1e4*tight), must=bool(rng.random() < .5)) for _ in n(4)]; return c
base = dict(money=1.68e5, years=6, goal=2e5, floor=0., max_fall=1., avoid=[], sure=.9, grow=.02, cap=1., against='cash', now=None, most=12, ins=[dict(monthly=5000., start=0, end=3)], outs=[dict(monthly=4500., start=0, end=6)], needs=[])
def sums():
    rng = np.random.default_rng(3); ALL = E.build_mixes(); R12 = S.futures(8)[:12]; close = lambda a, b: np.allclose(a, b, rtol=1e-6, atol=2e-5); broke = cuts = 0; own = np.random.default_rng(4)
    for t in range(80):
        y = int(rng.integers(1, 9)); c = plan(rng, y)
        if t % 2: c['outs'] = [{**n, 'less': float(np.floor(n['monthly']*.1*(t % 11)))} for n in c['outs']]
        if t % 3 == 0:
            for n in c['outs']+c['ins']:
                if n['end']-n['start'] > 1: ys = sorted({n['start']+1, n['end'], int(own.integers(n['start']+1, n['end']+1))}); n['shape'] = [[v, 1. if j == 0 else float(own.integers(0, 25)/10)] for j, v in enumerate(ys)]
        if t % 4 == 1: c['keep'] = [dict(year=int(v), amount=float(own.integers(1, 40)*1e4), must=bool(own.random() < .5)) for v in own.choice(np.arange(1, y+1), min(y, int(own.integers(1, 4))), replace=False)]
        w = ALL[rng.integers(len(ALL))]; f = E.facts(c, R12, w[None]); F = f['table'][0]; e = f['client']; H = [by_hand(p[:y*12], w, e) for p in R12]; K = [by_hand(p[:y*12], np.eye(6)[3], e) for p in R12]; end = np.maximum([h['v'] for h in H], 1); Y = np.concatenate([h['years'] for h in H])
        _, V, _, _ = E._walk(R12[:, :y*12], w, e['money'], E._flows(e), E._soft(e)); assert V.min() >= 0; told = E.story(R12, w, e)['cut']; assert (told is None) == (not any(n.get('less') for n in c['outs'])); cuts += bool(told and told[0]); assert not told or np.allclose(told, [np.mean([h['cut'] for h in H]), *np.percentile([h['share'] for h in H], [50, 10])], atol=1e-6)
        for i, h in enumerate(H): assert close([b[0] for b in h['book']], [b[1] for b in h['book']]) and np.allclose(V[i], [b[1] for b in h['book']], rtol=1e-6, atol=.01); broke += not h['good']      # start + income + return - paid = end, every month
        ratio = np.array([np.maximum(h['worth'], 1)/np.maximum(k['worth'], 1) for h, k in zip(H, K)]); falls = [h['fall'] for h in H]
        want = [np.log(np.median(end)), np.log(np.percentile(end, 10)), (end >= c['goal']).mean(), -np.percentile(falls, 80), w @ M.YIELD, (end < c['floor']).mean(), np.mean([np.log1p(h['years']).sum()/y for h in H]), np.percentile(falls, 95), Y.std(), np.percentile(Y, 10), (Y < 0).mean(), np.mean([h['good'] for h in H]), np.log(np.median(ratio[:, -1])), np.log(np.percentile(ratio[:, -1], 10)), np.percentile(ratio.min(1), 5)-1, np.mean([h['cost'] for h in H]), np.percentile([h['least'] for h in H], 10), np.log(np.percentile([h['worth'][-1] for h in H], 10)/H[0]['put'])/y-np.log(1+c['grow']), *np.mean([h['wish'] for h in H], 0), *(q for n in c.get('keep') or [] for q in (np.mean([h['book'][n['year']*12-1][1] >= n['amount']-1e-6 for h in H]), np.percentile([h['book'][n['year']*12-1][1] for h in H], 10)))]
        assert len(want) == len(F) and close(F, want), (c, F, want)
    assert broke > 50 and cuts > 5; print(f'80 個隨機客戶：每個月對得上（期初 + 收入 + 報酬 − 付出 = 期末），帳戶不會變負數，每個數字都跟一個月一個月算的一樣。其中 {broke} 條未來付不出，{cuts} 位客戶有減過可以少的花費')
    grow = (1+.024-.0013)**(1/12)
    for t in range(120):                                                         # exactly the need line is enough, a cent less is not
        y = int(rng.integers(1, 8)); c = plan(rng, y); c['keep'] = [dict(year=int(own.integers(1, y+1)), amount=float(own.integers(1, 30)*1e4), must=t % 3 > 0)] if t % 2 else []; L = E.need_line(c); f = E._stretch(c, c['ins'])-E._items(c)[0]['line']
        def fine(v, a):
            for m in range(a, y*12):
                v = v*(grow if m > a else 1)+f[m]
                if v < max(c['floor'] if m == y*12-1 else 0, *[n['amount'] for n in c.get('keep') or [] if n['year']*12 == m+1 and n['must']], 0)-1e-6: return False
            return True
        for a in range(0, y*12, 7): assert fine(L[a]+1e-5, a) and (L[a] == 0 or not fine(L[a]-.01, a))
    print('需求線：剛好那麼多就夠付，少一分錢就不夠')
def goals():
    """The two chances of a goal, month by month by hand, and that each way out really is the smallest one."""
    rng = np.random.default_rng(5); R = S.futures(12)[:200]
    for k in range(12):
        Y = int(rng.integers(3, 13)); c = {**base, 'years': Y, 'money': float(rng.integers(10, 60)*1e4), 'ins': [dict(monthly=float(rng.integers(0, 40)*100), start=0, end=Y)], 'outs': [dict(monthly=float(rng.integers(10, 60)*100), start=0, end=Y)], 'needs': [dict(year=int(rng.integers(1, Y+1)), amount=2e4, must=True), dict(year=1, amount=9e4, must=False)]}
        w = rng.multinomial(10, [1/6]*6)/10; y = int(rng.integers(1, Y+1)); a = float(rng.integers(2, 30)*1e4); buy = both = 0
        for p in R[:, :Y*12]:
            v = c['money']; ok = good = True
            for m in range(Y*12):
                price = (1+c['grow'])**(m//12); v = v*(1+float(p[m] @ w.astype('f4')))+c['ins'][0]['monthly']*price-c['outs'][0]['monthly']*price-(2e4 if m == c['needs'][0]['year']*12-1 else 0); now = m == y*12-1; v -= a if now else 0; good &= v >= -1e-4; ok &= v >= -1e-4 or not now; v = max(v, 0.)
            buy += ok; both += ok and good
        g = E.Goals(R, w, c); got = g.chance([(y, a)]); assert abs(got[0]-buy/200) < .006 and abs(got[1]-both/200) < .006, (k, got, buy/200, both/200)
        f = g.ways(y, a, .8)
        if f and f['save']: assert g.chance([(y, a)], f['save'], y)[1] >= .8 > g.chance([(y, a)], f['save']-100, y)[1]
        if f and f['cheaper']: assert g.chance([(y, f['cheaper'])])[1] >= .8 > g.chance([(y, f['cheaper']+1000)])[1]
        if f and f['later']: assert g.chance([(f['later'], a)])[1] >= .8 and all(g.chance([(z, a)])[1] < .8 for z in range(y, f['later']))
    print('買得到、買了又付得出後面：和逐月手算一樣')
def together():
    """Goals rise in price until they are bought, and money for one goal is not there for the next."""
    R = S.futures(12)[:300]; c = {**base, 'years': 12, 'money': 3e5, 'ins': [], 'outs': [dict(monthly=800., start=0, end=12)], 'needs': []}; w = np.array([.3, .3, .4, 0, 0, 0]); g, up = E.Goals(R, w, c), E.Goals(R, w, {**c, 'rise': .05}); a, b = (4, 9e4), (8, 13e4)
    assert up.chance([a]) == g.chance([(4, 9e4*1.05**4)]) and up.chance([a, b]) == g.chance([(4, 9e4*1.05**4), (8, 13e4*1.05**8)]); one, two, both = g.chance([a])[1], g.chance([b])[1], g.chance([a, b])[1]; assert both < min(one, two) and g.chance([b, a]) == g.chance([a, b])
    f = up.ways(8, 13e4, .8, [a]); assert f and up.chance([a, (8, f['cheaper'])])[1] >= .8 > up.chance([a, (8, f['cheaper']+1000)])[1] and up.chance([a, b], f['save'], 8)[1] >= .8 > up.chance([a, b], f['save']-100, 8)[1]; print(f'兩個目標：分開 {one:.0%}、{two:.0%}，一起 {both:.0%}。改法', f)
def cash_first():
    """The least cash by hand, and what it does to the portfolios."""
    L = lambda v, a, b, **k: dict(monthly=v, start=a, end=b, **k); c = {**base, 'years': 20, 'money': 9e5, 'ins': [L(2000., 0, 20)], 'outs': [L(4000., 0, 20, less=1000.), L(500., 3, 9)], 'needs': [dict(year=1, amount=1e4, must=True), dict(year=1, amount=9e4, must=False), dict(year=2, amount=5e4, must=True)]}
    full = dict(spare_months=3, spare_near=1., spare_share=.02); assert E.reserve(c) is None and E._first(c) is None; k = {**c, **full, 'grow': .02}; r = E.reserve(k); assert (r['near'], r['sudden'], r['share']) == (22000, 9000, 18000) and abs(r['part']-49/900) < 1e-12
    f = E._first(k); assert np.allclose(f[12:24], 1.02*(12*1000+3*3000+18000)+50000) and np.allclose(f[24:36], 1.02**2*39000) and np.allclose(f[36:48], 1.02**3*(12*1500+3*3500+18000))      # paid sums go, new spending comes
    rng = np.random.default_rng(3); R = S.futures(20)[:25]
    for money in (2e4, 3e5, 9e5):
        for less in (0., 1000.):
            k = {**c, **full, 'grow': .02, 'money': money, 'outs': [L(4000., 0, 20, less=less), L(500., 3, 9)]}; w = rng.multinomial(10, [1/6]*6)/10; first, flow, soft = E._first(k), E._flows(k), E._soft(k); G, V, raw, out = E._walk(R, w, money, flow, soft, first); rest = np.r_[w[:3], 0, w[4:]]/(1-w[3])
            for p in range(25):
                v = money; g = 1.
                for m in range(240):
                    cash = min(v, max(first[m], w[3]*v)); new = cash*(1+float(R[p, m, 3]))+(v-cash)*(1+float(R[p, m].astype('f8') @ rest)); g *= new/v if v > 1e-9 else 1+float(R[p, m, 3]); new += flow[m]
                    if soft: new -= min(max(new+soft[2][m]-soft[1][m], 0), soft[0][m])
                    v = max(new, 0); assert abs(v-V[p, m]) < .05+v*1e-6 and abs(g-G[p, m]) < 1e-4*g, (p, m, v, V[p, m])
    MX = E.build_mixes()[::301]; big = {**c, 'money': 9e7}; a, b = E.simulate(R, MX, big), E.simulate(R, MX, {**big, 'spare_months': 3}); own = MX[:, 3] > 0; assert np.allclose(a[own], b[own], atol=1e-5)      # enough cash already: nothing changes
    assert E.reserve({**c, **full, 'spare_months': 0})['share'] == 0 and E.reserve({**c, **full, 'avoid': [3]}) is None and E.reserve({**c, **full, 'money': 1e4})['part'] == 1; print('先留的現金：金額每年對，逐月用手算也對')
def near_cash():
    """The same with cash kept first. On all portfolios: with one in nine the steps between them are too big to judge."""
    R = S.futures(10); c = {**base, 'years': 10, 'needs': [], 'floor': 0., 'goal': 0., 'ins': [], 'outs': [dict(monthly=3000., start=0, end=10)], 'cap': 1., 'max_fall': 1.}; need = E.need_line(c)[0]
    for share in (0., .02):
        got = []
        for k in (2., 1.4, 1.2, 1.1, 1.05): b = {**c, 'money': need*k, 'spare_months': 3, 'spare_near': 1., 'spare_share': share}; X = E.build_mixes(); f = E.facts(b, R, X); s = E.safety(f, X); got.append([X[s[E.solve(f, s, np.array([[1, p, .25, 0, E.BAD_END, 0]]))]][[0, 1, 4, 5]].sum() for p in (.1, .35, 1.)])
        got = np.array(got); print('先留現金，錢越少，股票', (got*100).round().astype(int).tolist()); assert (np.diff(got, axis=0) <= .11).all() and (got[-1] <= got[0]+1e-9).all() and got[-1].max() <= .35, got
def near():
    """Same client, less and less money, as long as cash is enough: never clearly more stocks. And the rule keeps only what is nearly as sure as the surest."""
    ALL = E.build_mixes(); MX = np.r_[ALL[::9], np.eye(6)[3:4]]; R = S.futures(10); c = {**base, 'years': 10, 'needs': [], 'floor': 0., 'goal': 0., 'ins': [], 'outs': [dict(monthly=3000., start=0, end=10)], 'cap': 1., 'max_fall': 1.}; need = E.need_line(c)[0]; stock = lambda w: w[[0, 1, 4, 5]].sum(); got = []
    for k in (2., 1.4, 1.2, 1.1, 1.05):
        f = E.facts({**c, 'money': need*k}, R, MX); ok = E.filter_feasible(f['table'], f['client'], MX); s = E.safety(f, MX); p = E.surest(f['table']); assert set(s) <= set(ok) and p[s].min() >= p[ok].max()-E.NEAR-1e-6 and len(s); got.append([stock(MX[s[E.solve(f, s, np.array([[1, b, .25, 0, E.BAD_END, 0]]))]]) for b in (.1, .35, 1.)])
    got = np.array(got); assert (np.diff(got, axis=0) <= .11).all() and (got[-1] <= got[0]+1e-9).all() and got[-1].max() <= .35, got; print('錢越少，股票', (got*100).round().astype(int).tolist())
def picture():
    """The need line of the picture stands after the payments of each year, like the money next to it."""
    c = {**base, 'years': 5, 'grow': 0., 'ins': [], 'outs': [], 'needs': [dict(year=3, amount=50000., must=True)]}; n = E.need_years(c); assert len(n) == 6 and n[0] < n[1] < n[2] < 50000 and n[3:] == [0, 0, 0]
    k = E.need_years({**c, 'needs': [], 'keep': [dict(year=3, amount=50000., must=True)]}); assert k[3] == 50000 and k[4] == 0 and E.need_years({**c, 'needs': []}) == [0.]*6; print('圖上的需求線：付完才降，要保有的那年還在')
def shape():
    """Spending that changes over the years: level = exactly as before; the line is read year by year in today's prices and prices are added on top."""
    MX = np.r_[E.build_mixes()[::15], np.eye(6)[3:4]]; R = S.futures(20); form = lambda s=None, **k: S.clean(dict(money=3.6e5, years=20, goal=0, ins=[], outs=[dict(monthly=2000, start=0, end=20, **({'shape': s} if s else {}))], needs=[], **k))
    old = form(); assert form([[1, 1], [20, 1]]) == old and form([[1, 1], [7, 1], [20, 1]]) == old                 # level lines leave nothing behind
    a = E.simulate(R, MX, old); lvl = {**old, 'outs': [{**old['outs'][0], 'shape': [[1, 1.], [20, 1.]]}]}; assert same(a, E.simulate(R, MX, lvl)) and same(E.need_line(old), E.need_line(lvl))      # and even if they did, every number is the same
    c = form([[1, 1], [11, .5], [20, 2]]); f = -E._flows(c)[::12]/1.021**np.arange(20); assert np.allclose(f[[0, 5, 10, 19]], [2000, 1500, 1000, 4000]) and np.allclose(np.diff(f[:11]), -100)
    down, up = ([[1, 1.3], [20, .7]], [[1, .7], [20, 1.3]]); best = []
    for s in (down, up): m = 2000*s[0][1]; c = {**old, 'outs': [dict(monthly=m, start=0, end=20, shape=[[y, v/s[0][1]] for y, v in s])]}; assert np.isclose(E._flows({**c, 'grow': 0.}).sum(), -480000); best.append(E.simulate(R, MX, c)[:, 11].max())
    flat = a[:, 11].max(); assert best[0] < flat < best[1]
    long = S.turn(form([[1, 1], [20, .5]]), [dict(key='years', value=30)])['outs'][0]; assert long['shape'] == [[1, 1.], [30, .5]]; cut = S.turn(form([[1, 1], [11, .5], [20, .5]]), [dict(key='years', value=6)])['outs'][0]; assert cut['end'] == 6 and np.allclose(cut['shape'], [[1, 1], [6, .75]])
    late = S.turn(form([[1, 1], [11, .5], [20, .5]]), [dict(key='out0_start', value=6)])['outs'][0]; assert late['monthly'] == 1500 and np.allclose(late['shape'], [[6, 1], [11, 2/3], [20, 2/3]])
    print(f'花費的線：平的跟以前完全一樣。總數一樣，前面多後面少，最好的把握 {best[0]:.0%}，平的 {flat:.0%}，前面少後面多 {best[1]:.0%}')
def less():
    """Spending that can be cut: none of it = exactly as before, more of it = safer, and never paid out of what the musts need."""
    MX = np.r_[E.build_mixes()[::15], np.eye(6)[3:4]]; R = S.futures(20); c = {**base, 'money': 4.2e5, 'years': 20, 'goal': 0., 'ins': [], 'outs': [dict(monthly=2000., start=0, end=20)]}; of = lambda v, **k: E.facts({**c, **k, 'outs': [dict(monthly=2000., start=0, end=20, less=float(v))]}, R, MX)
    f0 = E.facts(c, R, MX); z = of(0); assert same(z['table'], f0['table']) and same(z['N'], f0['N']) and E._soft(z['client']) is None
    all3 = [z, of(300), of(600)]; F = [f['table'] for f in all3]; paid = [t[:, 11].max() for t in F]; ok = [len(E.safety(f, MX)) for f in all3]; assert paid[0] < paid[1] < paid[2] and ok[0] < ok[2]; f = all3[2]; assert f['N'][0] < f0['N'][0]*.72
    w = MX[F[2][:, 11].argmax()]; _, V, raw, out = E._walk(R, w, c['money'], E._flows(f['client']), E._soft(f['client'])); want, keep, _ = E._soft(f['client']); p = E._flows(f['client'])-out; assert (p >= 0).all() and (p <= want+1e-6).all() and (V[p > 1e-6] >= np.broadcast_to(keep, V.shape)[p > 1e-6]-1e-4).all() and (p[V > keep+1e-4] >= np.broadcast_to(want, V.shape)[V > keep+1e-4]-1e-4).all()
    all_ = E.story(R, w, {**c, 'money': 9e6, 'outs': f['client']['outs']})['cut']; assert all_[0] == 0 and np.allclose(all_[1:], 1)
    # the first guess from "what would you do in a fall", for a client with nothing to pay, so that only growth, swings and yield are left
    g = E.facts({**c, 'outs': []}, R, MX); talk = lambda n: E.Talk({**g, 'client': {**g['client'], 'nerve': n}}, E.safety(g, MX)); see = lambda t: (t.p() @ t.tastes)[1]; a, m, b, z = (see(talk(n)) for n in (0, None, 1, 2)); assert a < m < b < z
    t = talk(2); Z = g['table'][t.ok]; dg, ds = (Z[:, k][:, None]-Z[:, k] for k in (6, 8)); wild, mild = np.unravel_index((ds-80*abs(dg-.45*ds)-3*abs(Z[:, 4][:, None]-Z[:, 4])).argmax(), ds.shape); k = 0        # two portfolios that only someone who minds swings would tell apart
    while see(t) >= m: t.update((int(wild), int(mild)), 0); k += 1; assert k <= 4, (m, z, see(t))
    print(f'可以少的花費：填 0 完全一樣；2,000 元裡有 0、300、600 可以少，最好的把握是 {paid[0]:.0%}、{paid[1]:.0%}、{paid[2]:.0%}。一開始說會全部賣掉，之後選起伏大的，{k} 題就推翻')
def hold():
    """Money to have at the end of a year without spending it. Without a point every number is as before; a point is not a payment; the same tastes give fewer stocks for 5 years than for 30."""
    ALL = E.build_mixes(); MX = np.r_[ALL[::15], np.eye(6)[3:4]]; R = S.futures(20); form = lambda keep=None, **k: S.clean({**dict(money=5e5, years=20, goal=0, ins=[], outs=[dict(monthly=1500, start=0, end=20)], needs=[]), **k, **({} if keep is None else {'keep': keep})}); point = lambda y, a, must: dict(year=y, amount=float(a), must=must)
    c = form(); assert form([]) == c; a = E.facts(c, R, MX); low = E.facts(form([point(5, 1, True)]), R, MX); assert same(a['table'], low['table'][:, :a['table'].shape[1]]) and same(a['N'], low['N'])          # one dollar asks for nothing new
    nice, must = (E.facts(form([point(8, 3.6e5, m)]), R, MX) for m in (False, True)); T = [f['table'] for f in (a, nice, must)]; assert same(E.safety(a, MX), E.safety(nice, MX)) and len(E.safety(must, MX)) < len(E.safety(a, MX)) and not (T[2][:, 15] < T[0][:, 15]).any() and same(T[1][:, 15], T[0][:, 15])
    assert all(same(T[0][:, :11], t[:, :11]) for t in T[1:]) and same(nice['N'], a['N']) and np.isclose(must['N'][95], 3.6e5+1500*1.021**7) and same(must['N'][96:], a['N'][96:])          # the money stays in the account, only the line is lifted up to that day
    for part in ([point(3, 4e5, True)], [point(3, 4e5, 1)], [point(21, 1e5, True)], [point(3, 1e5, True), point(3, 2e5, True)], [point(y, 1e5, True) for y in (1, 2, 3, 4)]):
        try: ok = bool(form(part))
        except S.Bad as e: ok = False; assert e.field == 'keep'
        assert ok == (part[0]['must'] is True and len(part) == 1 and part[0]['year'] < 21)
    short = S.turn(form([point(5, 1e5, True), point(12, 2e5, False)]), [dict(key='years', value=5)])['keep']; assert short == [point(5, 2e5, False)] and S.turn(form([point(5, 1e5, True)]), [dict(key='keep0_year', value=9)])['keep'] == [point(9, 1e5, True)]
    # nothing to pay and nothing to hold: a client who minds the bad luck end. Same tastes, only the years differ
    small = ALL[((ALL*5 % 1 < 1e-9).all(1) | (ALL.max(1) > .999)) & (ALL[:, 4] <= .3)]; few = np.r_[small, np.array([c for c in ALL if c[[0, 2]].sum() > .999])]; stock = lambda w: round(100*w[[0, 1, 4, 5]].sum()); got = {}
    for name, w in (('不太怕起伏', [1, .1, .25, 0, E.BAD_END, 0]), ('一般', [1, .35, .25, 0, E.BAD_END, 0]), ('沒有運氣差那一份', [1, .1, .25, 0, 0, 0])):
        got[name] = [stock(few[(s := E.safety(f, few))[E.solve(f, s, w)]]) for y in (5, 10, 20, 30) for f in [E.facts(form(years=y, outs=[]), S.futures(y), few)]]
    assert got['不太怕起伏'][0] <= got['不太怕起伏'][-1]-20 and all(got[k] == sorted(got[k]) for k in ('不太怕起伏', '一般')) and len(set(got['沒有運氣差那一份'])) == 1; print('想保有的錢：沒填完全一樣，「最好有」不刪組合，「一定要」會。看 5、10、20、30 年的股票比例：', got)
    # the same person, only the year of the point changes. It must matter, and never be counted in the gap as well
    far = S.futures(20); moved = {}
    for word, k, w in (('一定要', True, [1, .1, 0, 0, E.BAD_END, 0]), ('最好有', False, [1, .1, 0, E.NICE, E.BAD_END, 0])):
        moved[word] = [stock(few[(s := E.safety(f, few))[E.solve(f, s, w)]]) for y in (3, 10, 20) for f in [E.facts(form([point(y, 4.75e5*1.021**y, k)], outs=[]), far, few)]]
    assert all(v == sorted(v) and v[0] <= v[-1]-20 for v in moved.values()), moved; assert not E.terms(must, E.safety(must, MX))[:, 3].any() and E.terms(nice, E.safety(nice, MX))[:, 3].min() < 0; rich = E.facts(form([point(8, 2e4, False)]), R, MX); assert not E.terms(rich, E.safety(rich, MX))[:, 3].any()          # once it is there, nothing changes
    print('   在第 3、10、20 年有今天的 95%：', moved)
    # before any answer the years must matter as well, and a client who fears every fall must still be able to get there
    full = {y: E.facts(form(years=y, outs=[]), S.futures(y), ALL) for y in (5, 10, 20, 30)}; first = [stock(ALL[s[E.Talk(f, s, seed).recommend()]]) for seed in (0, 1) for y, f in full.items() for s in [E.safety(f, ALL)]]      # the whole list: with steps of 20% this hangs on a hair
    assert all(v[0] <= v[-1]-20 and v == sorted(v) for v in (first[:4], first[4:])), first; W = E.Talk(free_f := E.facts(form(years=20, outs=[]), far, few), E.safety(free_f, few)).tastes; assert (W[:, 4] == E.BAD_END).all() and not W[:, 3].any() and .2 < W[:, 1].mean() < .25 and W[:, 1].max() > .85
    print('   還沒答題，看 5、10、20、30 年：', first[:4], first[4:])
def elsewhere():
    """Cash elsewhere: none = the same numbers; every total by hand, month by month; locked it never pays; more of it never means clearly fewer stocks, and there is no jump."""
    L = lambda v, a, b: dict(monthly=float(v), start=a, end=b); tight = S.clean(dict(goal=0, money=440000, years=20, ins=[L(2000, 0, 20)], outs=[L(4000, 0, 20)], needs=[], spare_months=3, spare_near=100)); form = lambda c, **k: S.clean({**S.as_form(c), **k}); rng = np.random.default_rng(5); few = S.futures(20)[:12]; ALL = E.build_mixes()
    assert same(E.simulate(few, ALL[::301], tight), E.simulate(few, ALL[::301], form(tight, other=0, other_ready=True, other_use=True))) and not form(tight, other=0, other_use=True)['other_ready']
    for use in (False, True):
        for other in (30000., 400000.):
            c = form(tight, other=other, other_ready=True, other_use=use); w = rng.multinomial(10, [1/6]*6)/10; first, flow = E._first(c), E._flows(c); g = 1.021**np.arange(20); assert np.allclose(first[::12], 24000*g+np.maximum(12000*g-other*(1+E.CASH)**np.arange(20), 0)); rest = np.r_[w[:3], 0, w[4:]]/(1-w[3]); paid = own = 0; years = []; grown = []; kept = []; had = all_ = 0.
            for p in range(12):
                v, o, G, y, took, ok, alone = c['money'], other, 1., 1., 0., True, True
                for m in range(240):
                    cash = min(v, max(first[m], w[3]*v)); r3 = float(few[p, m, 3]); had += v; all_ += v+o; new = cash*(1+r3)+(v-cash)*(1+float(few[p, m].astype('f8') @ rest)); newo = o*(1+r3); up = (new+newo)/(v+o) if v+o > 1 else 1+r3; G *= up; y *= up; new += flow[m]; short = max(-new, 0); alone &= short <= 1e-6; pay = min(short, newo) if use else 0.; ok &= short-pay <= 1e-6; took += -flow[m]-(short-pay); v, o = max(new, 0), newo-pay
                    if m % 12 == 11: years.append(y-1); y = 1.
                paid += ok; own += alone; grown.append(np.log(G)/20); kept.append(v+o+took)
            row = E.simulate(few, w[None], c)[0]; q = row[-E.OTHER:]; part = had/all_; assert np.allclose(q[:5], [np.mean(grown), np.std(years), part*row[4]+(1-part)*M.YIELD[3], np.log(np.percentile(kept, 10)/(c['money']+other))/20-np.log(1.021), np.percentile(years, 10)], atol=2e-5) and np.isclose(row[11], paid/12) and np.isclose(q[7], own/12), (use, other, q, paid, own)
            assert use or row[11] == q[7]
    MX = ALL[((ALL*5 % 1 < 1e-9).all(1) | (ALL.max(1) > .999)) & (ALL[:, 4] <= .3)]; stock = lambda w: round(100*w[[0, 1, 4, 5]].sum()); fear = (.1, .35, 1., 2.)
    def best(c): f = E.facts(c, S.futures(c['years']), MX); s = E.safety(f, MX); return [stock(MX[s[E.solve(f, s, np.array([[1, a, .25, 0, E.BAD_END, 0]]))]]) for a in fear]
    free = S.clean(dict(goal=0, money=1e5, years=20, ins=[], outs=[], needs=[])); all_ = [best(form(free, other=1e5*k)) for k in (0, .5, 1, 2, 3, 5, 9)]; d = np.diff(all_, axis=0); assert (d >= -10).all() and d.max() <= 40 and (np.array(all_[-1]) >= all_[0]).all() and all_[-1][-1] < 100, all_
    years = [best(form(S.clean({**S.as_form(free), 'years': y}), other=1e5)) for y in (5, 10, 20, 30)]; assert (np.diff(years, axis=0) >= -10).all() and (np.array(years[-1]) >= years[0]).all(), years
    c = {**base, 'years': 10, 'needs': [], 'floor': 0., 'goal': 0., 'ins': [], 'outs': [L(3000, 0, 10)]}; need = E.need_line(c)[0]; close = [best({**c, 'money': need*k, 'other': need*k, 'other_ready': True, 'other_use': False}) for k in (2., 1.4, 1.2, 1.1, 1.05)]; assert (np.diff(close, axis=0) <= 20).all() and max(close[-1]) <= 40 and (np.array(close[-1]) <= close[0]).all(), close
    print('別處的錢：填 0 完全一樣，逐月用手算也對。別處 0 到 9 倍，股票', all_, '年數', years, '越接近線', close)
def edge():
    """Almost nothing going out must give almost the same advice as nothing at all."""
    ALL = E.build_mixes(); few = ALL[((ALL*5 % 1 < 1e-9).all(1) | (ALL.max(1) > .999)) & (ALL[:, 4] <= .3)]; stock = lambda w: round(100*w[[0, 1, 4, 5]].sum()); all_ = {}
    for Y in (5, 20):
        f = [E.facts(S.clean(dict(money=5e5, years=Y, goal=0, ins=[], outs=[dict(monthly=v, start=0, end=Y)] if v else [], needs=[])), S.futures(Y), few) for v in (0, 100, 500)]
        for a in (.1, .35, 1.): got = all_[Y, a] = [stock(few[(s := E.safety(g, few))[E.solve(g, s, [1, a, .25, 0, E.BAD_END, 0])]]) for g in f]; assert abs(got[1]-got[0]) <= 1 and abs(got[2]-got[0]) <= 20, (Y, a, got)
    print('每月付 0、100、500，推薦的股票：', all_)
def rules():
    passing = lambda f, MX: E.filter_feasible(f['table'], f['client'], MX)      # the formula is checked on every portfolio that passes, near() checks which of them stay
    a = np.zeros((40, 48), 'f4'); a[:, 3] = -.5; a[:, 15] = 1.; R3 = np.repeat(a[:, :, None], 6, 2); w1 = np.eye(6)[0]; assert E.recovery(R3, w1, .4) == 1. and E.recovery(R3, w1, .6) is None; a[:, 15] = 0; assert E.recovery(np.repeat(a[:, :, None], 6, 2), w1, .4) is None          # halves in month 4, doubles in month 16: one year
    ALL = E.build_mixes(); MX = np.r_[ALL[::7], np.eye(6)[3:4]]; R, far = S.futures(6), S.futures(11)
    f0 = E.facts(base, R, MX); s0 = passing(f0, MX); T0 = f0['table']; best = lambda f, *w: s0[E.solve(f, s0, w)]
    assert best(f0, 1, .5, 1, 0, 0, 0) == s0[E.total(f0, s0, [1, .5, 1, 0, 0, 0])[0].argmax()] and MX[best(f0, 1, 0, 0, 0, 0, 0)][[0, 1, 4, 5]].sum() >= .6 and T0[best(f0, 1, 1e6, 0, 0, 0, 0), 8] == T0[s0, 8].min() and T0[best(f0, 1, 0, 0, 0, 1e6, 0), 17] == T0[s0, 17].max()
    assert np.allclose(E.terms(f0, s0)[:, 4], T0[s0, 17]) and (E.Talk(f0, s0).tastes[:, 4] == E.BAD_END).all() and not E.Talk(f0, s0).tastes[:, 3].any() and np.allclose(E.terms(f0, s0)[:, :3], T0[s0][:, [6, 8, 4]]*[1, -1, 1]) and np.allclose(T0[-1, 12:15], 0)          # all cash next to all cash
    talk = E.Talk(f0, s0); talk.update((3, 9), 0); talk.update((20, 4), 3); assert talk.recommend() == E.solve(f0, s0, talk.tastes, talk.p())
    for change in (dict(money=1.62e5), dict(outs=[dict(monthly=4600., start=0, end=6)]), dict(needs=[dict(year=2, amount=1e4, must=True)])):              # one changed fact, and everything after it is worked out again
        f = E.facts({**base, **change}, R, MX); s = passing(f, MX); assert not np.allclose(f['N'], f0['N']) or 'money' in change
        both = np.intersect1d(s, s0); assert not np.allclose(f['table'][:, :2], T0[:, :2]) and len(s) != len(s0) and (not len(both) or not np.allclose(f['table'][both, 11], T0[both, 11])), (change, len(s), len(s0))
    print('改一個事實：兩條線、過關的組合都跟著變')
    # the gap: shown, not scored
    c = f0['client']; n = c['years']*12; need = E._need(c)[1]; big = E.scale_of(c, need); steady = (need+.6*big)[None]; wave = need+(.6+.5*np.where(np.arange(n) % 2, 1, -1))*big; assert E._gap(wave[None], c)[0] > 1.2*E._gap(steady, c)[0] and np.isclose(E._gap(steady, c)[0], np.exp(-1.2)); print(f'平均餘地一樣，晃動大的扣 {E._gap(wave[None], c)[0]:.2f}，平穩的扣 {E._gap(steady, c)[0]:.2f}')
    slim = E.facts({**base, 'money': 5e5, 'years': 20, 'ins': [], 'outs': [dict(monthly=2500., start=0, end=20)]}, S.futures(20), MX)['table']; assert slim[-1, 15] > 1.2*slim[:, 15].min(); print(f'吃緊的客戶：全現金扣 {slim[-1, 15]:.2f}，扣最少的組合 {slim[:, 15].min():.2f}（股票類 {MX[slim[:, 15].argmin()][[0, 1, 4, 5]].sum()*10:.0f} 成）')
    none = E.facts({**base, 'outs': [], 'ins': []}, R, MX); assert not none['table'][:, 15:17].any() and not E.has_need(none['client'])
    many = [len(passing({**f0, 'client': {**f0['client'], 'sure': p}}, MX)) for p in (.5, .8, .9, .95, .99)]; assert many == sorted(many, reverse=True) and many[0] > many[-1]; print('把握拉高，過關的變少', many)
    c = {**f0['client'], 'cap': .3}; s = E.filter_feasible(T0, c, MX); assert MX[s, 4].max() <= .3+1e-9 and set(s) == {i for i in s0 if MX[i, 4] <= .3+1e-9} and len(s) < len(s0); print('高息產品最多三成：超過的都不見了')
    none = E.facts({**base, 'goal': 0.}, R, MX); t0 = E.Talk(none, s0); assert not t0.tastes[:, 5].any() and not E.terms(none, s0)[:, 5].any() and talk.tastes[:, 5].any() and .4 < (talk.tastes[:, 2] == 0).mean() < .6                    # the goal counts only when the client gave one
    t = E.Talk(f0, s0); F = T0[s0]; a, b = next((i, j) for i in range(len(F)) for j in range(len(F)) if F[i, 4]-F[j, 4] >= .01 and F[i, 0] < F[j, 0] and abs(F[i, 8]-F[j, 8]) < .03); assert F[a, 4]-F[b, 4] >= .01 and F[a, 0] < F[b, 0] and abs(F[a, 8]-F[b, 8]) < .03; m = lambda y: (lambda k: (k.update((a, b), y, True), k.p() @ k.tastes)[1])(E.Talk(f0, s0)); no, yes = m(3), m(0); mid = t.p() @ t.tastes
    assert no[2] < mid[2] < yes[2]; print(f'配息那題：不要 {no[2]:.2f}，原本 {mid[2]:.2f}，要 {yes[2]:.2f}')
    calm, bold = E.calmer_bolder(talk); i = talk.recommend(); assert (calm is None or F[calm, 8] <= .8*F[i, 8]) and (bold is None or F[bold, 8] >= 1.2*F[i, 8] and F[bold, 0] > F[i, 0])
    # green, yellow for both reasons, red
    look = lambda **k: (lambda f: E.light(R, far, f['table'], f['client'], MX))(E.facts({**base, **k}, R, MX)); spend = lambda v: [dict(monthly=float(v), start=0, end=6)]
    assert look(outs=spend(2000)) == ('green', [], True); kinds = {(l, c) for l, _, c in (look(outs=spend(v)) for v in range(3000, 6400, 200))}; assert ('yellow', True) in kinds and ('red', False) in kinds, kinds
    weak = next(w for v in range(3000, 6400, 100) for l, w, c in [look(outs=spend(v))] if (l, c) == ('yellow', True)); assert weak and set(weak) <= set(E.PRESS)
    c = f0['client']; p = E.pressed(R, far, MX[s0], c); assert all(v.sum() <= len(s0) for v in p.values()) and p['price'].sum() < len(s0) and same(p['price'], np.isin(s0, passing({**f0, 'table': E.simulate(R, MX, {**c, 'grow': .03})}, MX))); print('綠黃紅：現金平常過、壞日子不過會變黃，說是', [E.PRESS[k] for k in weak], '；付不出是紅')
    print('規則全部通過')
def speed():
    """The loops in C give what the Python ones give: every column, every month, for all kinds of clients. And the quick look before the big table never drops a portfolio."""
    assert E.fast.LIB, '沒有編譯器，用的是慢的方法'; ALL = E.build_mixes(); rng = np.random.default_rng(5); L = lambda m, a, b, **k: dict(monthly=float(m), start=a, end=b, **k); lib = E.fast.LIB; worst = far = 0; some = set()
    for t in range(40):
        Y = int(rng.integers(1, 12)); R = S.futures(Y)[:700]; m = float(rng.choice([5e4, 2e5, 6e5])); out = float(rng.uniform(0, 1.6))*m/Y/12; c = dict(money=m, years=Y, ins=[L(rng.uniform(0, 3000), 0, Y)] if t % 3 else [], outs=[L(out, 0, Y, **(dict(less=out*.3) if t % 4 == 1 else {}))], needs=[dict(year=int(rng.integers(1, Y+1)), amount=m*.1, must=bool(t % 2))] if t % 5 else [], spare_months=int(rng.choice([0, 6])), spare_near=100, spare_share=float(rng.choice([0, 20])))
        if t % 3 == 1 and Y > 1: c['keep'] = [dict(year=Y, amount=m*.4, must=bool(t % 2)), dict(year=1, amount=m*.2, must=not t % 2)]
        if t % 4 > 1: c.update(other=m*float(rng.choice([1, 9])), other_ready=True, other_use=t % 4 == 3)
        c = E.without_goals(S.clean(c)); W = ALL[[285, *rng.integers(0, len(ALL), 11)]]; W[0] = np.eye(6)[3]; f = E._flows(c); items = E._items(c); r = R[:, :Y*12]; soft = E._soft(c); first = E._first(c); some |= {k for k, v in dict(first=first, soft=soft, other=c.get('other'), use=c.get('other_use'), hold=E.points(c, True)).items() if v is not None and np.size(v) and v is not False}
        still = E._still(r, c, f); a, ea = E.simulate(R, W, c, ends=True); b, eb = zip(*(E._slow_row(r, w, c, f, items, still, True) for w in W)); worst = max(worst, np.abs(a-np.array(b)).max()); assert same(ea, np.array(eb)), t
        for w in W[:3]:
            for x, y in zip(E._walk(r, w, c['money'], f, soft, first), E._slow_walk(r, w, c['money'], f, soft, first)): far = max(far, np.abs(x-y).max()/m)
        k = E._keeps(a, c); q = E._keeps(E.basics([(R, c)], W)[0], c); assert same(k, q) and E.any_basic(R, c, W) == bool(k.any()), (t, k, q)
        E.fast.LIB = None; s = E._keeps(E.basics([(R, c)], W)[0], c); E.fast.LIB = lib; assert same(s, q), t
    assert worst < 1e-9 and far < 1e-9 and some == {'first', 'soft', 'other', 'use', 'hold'}, (worst, far, some); print('快的和慢的算法：40 位客戶，每一欄都一樣（最大差', f'{worst:.0e}）')
def gap(part=0, of=1, n=30):
    ALL = E.build_mixes(); MX = np.r_[ALL[::15], np.eye(6)[3:4]]; rng = np.random.default_rng(8); cards = seen = 0; kinds = set()
    def card(c): s = S.Session(c); R = S.futures(c['years']); s.f = E.facts(c, R, MX); s.F, s.e = s.f['table'], s.f['client']; return s, R, len(E.safety(s.f, MX))
    def check(s, R, c):
        s.gap = E.gap_card(R, MX, s.F, s.e); ok = lambda c: len(E.safety(E.facts(c, R, MX), MX)) > 0
        for x in s.fixes(): kinds.add(x['key'].rstrip('0123456789').split('_')[0].rstrip('0123456789')); assert ok(s.fixed(x['key'])), (x, c)
        return len(s.fixes())
    for t in range(n):
        y = int(rng.integers(2, 7)); c = plan(rng, y, 3)
        if t % 3 == 0: c['keep'] = [dict(year=1+t % y, amount=1.5*c['money'], must=True)]
        if t % of != part: continue
        s, R, good = card(c)
        if not good: cards += 1; seen += check(s, R, c)
    if part == 0:                                                # one where a cap is in the way
        c = next({**base, 'cap': 0., 'outs': [dict(monthly=float(v), start=0, end=6)]} for v in np.arange(4500., 9000., 50.) if not card({**base, 'cap': 0., 'outs': [dict(monthly=float(v), start=0, end=6)]})[2]); s, R, _ = card(c); cards += 1; seen += check(s, R, c)
    print(f'{cards} 張差距卡，{seen} 個改法都真的做得到：', '、'.join(sorted(kinds))); assert 'out' in kinds, kinds
def raises():
    """Wages rise faster than prices. With both at 2.1% everything is as before; otherwise each line is what the words say, year by year."""
    form = lambda out=None, **k: S.clean(dict(money=3e5, years=20, goal=0, ins=[dict(monthly=6000, start=0, end=12, pay=True), dict(monthly=1500, start=12, end=20)], outs=[dict(monthly=4000, start=0, end=20, follow=True, **(out or {})), dict(monthly=500, start=0, end=20)], needs=[dict(year=5, amount=5e4, must=False, house=True), dict(year=5, amount=5e4, must=False)], **k)); y = np.arange(20); up = 1.031/1.021
    old = {**form(), **{k: [{a: b for a, b in n.items() if a not in ('pay', 'follow', 'rise')} for n in form()[k]] for k in ('ins', 'outs', 'needs')}}; flat = form(wage=2.1); assert same(E._flows(E.without_goals(old)), E._flows(E.without_goals(flat)))
    for part in (0, 50, 100):
        c = form(follow=part); got_in, got_out = (E._stretch(c, c[k])[::12]/1.021**y for k in ('ins', 'outs')); more = (1+(up-1)*part/100)**np.minimum(y, 11)
        assert np.allclose(got_in, np.where(y < 12, 6000*up**y, 1500)) and np.allclose(got_out, 4000*more+500), part
    drawn = form(dict(shape=[[1, 1.], [20, .5]])); assert E.lift(drawn, drawn['outs'][0]) is None; none = S.clean(dict(money=3e5, years=20, goal=0, ins=[dict(monthly=1500, start=0, end=20)], outs=[dict(monthly=4000, start=0, end=20, follow=True)], needs=[])); assert E.lift(none, none['outs'][0]) is None
    g = E.Goals(S.futures(20), np.eye(6)[3], form()); assert abs(g.price(5, 5e4, form()['needs'][0]['rise'])-5e4*1.031**5) < 1e-6 and abs(g.price(5, 5e4)-5e4*1.021**5) < 1e-6
    MX = np.r_[E.build_mixes()[::40], np.eye(6)[3:4]]; R = S.futures(20); ends = [E.simulate(R, MX, E.without_goals(form(follow=p)))[:, 0] for p in (0, 50, 100)]; assert (ends[0] > ends[1]).all() and (ends[1] > ends[2]).all(); print('加薪：都設 2.1% 時一樣，三種花法逐年對，房子每年 3.1%')
def fates():
    """The lines of the moving pictures are the futures of the engine: the share that fails is the one of the big table, and the drawn share is right."""
    for c in (dict(money=5e5, years=25, ins=[dict(monthly=8000, start=0, end=5, pay=True)], outs=[dict(monthly=4300, start=0, end=25, follow=True, less=500)], needs=[dict(year=6, amount=4e4, must=False)]), dict(money=6e5, years=20, ins=[], outs=[dict(monthly=2300, start=0, end=20)], needs=[dict(year=8, amount=5e4, must=True)], keep=[dict(year=15, amount=1e5, must=True)])):
        c = S.clean(dict(goal=0, **c)); s = S.Session(c); s.run(); R = S.futures(c['years'])
        for i in range(0, len(s.MX), 400):
            V, year, g = E.fates(R, s.MX[i], s.e); ok = (year == 0).mean(); assert ok <= E.surest(s.F)[i]+1e-9 and (c.get('keep') or abs(ok-s.F[i, 11]) < 1e-9) and np.allclose(np.maximum(np.percentile(V[:, 1:], [10, 50], axis=0), 1), s.story(i)['left'])
    print('動畫的線：付不出來的比例跟大表一樣')
def house():
    """The mortgage: the payment itself, fixed while prices rise, the rent that stops, and a wish never touches what must be paid."""
    p = E.mortgage(320000, .045, 25); assert abs(p-1771) < 2, p; left = 320000.; i = (1+.045/2)**(1/6)-1
    for _ in range(300): left = left*(1+i)-p
    assert abs(left) < .01 and [round(E.least_down(v)) for v in (4e5, 5e5, 6e5, 1.4e6, 1.5e6)] == [20000, 25000, 35000, 115000, 300000] and E.mortgage(12000, 0, 1) == 1000
    base = dict(money=2e5, years=40, goal=0, grow=2.1, house=3.1, spare_months=0, ins=[dict(monthly=6000, start=0, end=30), dict(monthly=2500, start=30, end=40)], outs=[dict(monthly=4300, start=0, end=40)]); buy = lambda **k: dict(base, needs=[{**dict(year=7, amount=80000, house=True, price=400000, term=25, must=True, rent=0), **k}])
    line = lambda c: E._items(S.clean(c))[0]['line']; none, own, rent = line(dict(base, needs=[])), line(buy()), line(buy(rent=1500)); up = 1.031**7
    assert np.allclose(own[:83], none[:83]) and abs((own-none)[83]-80000*up) < .01 and np.allclose((own-none)[84:384], p*up) and np.allclose((own-none)[384:], 0)      # a fixed amount for 25 years, then nothing
    assert np.allclose((own-rent)[84:], 1500*1.021**(np.arange(84, 480)//12)) and np.allclose(line(buy(must=False)), none) and np.allclose(line(buy(rate=0))[84]-none[84], 320000*up/300)
    c = S.clean({**buy(must=False), 'ins': [dict(monthly=5000, start=0, end=30), dict(monthly=2500, start=30, end=40)]}); g = E.Goals(S.futures(40), np.array([.2, .2, .4, .2, 0, 0]), c); n = c['needs'][0]; just = g.chance([(7, 80000., .031)]); full = g.chance([(7, n['amount'], n['rise'])]); assert full[0] == just[0] and full[1] < just[1]      # paying it down is part of the chance
    for bad in (dict(amount=19000), dict(term=0), dict(term=31), dict(price='x'), dict(rent=-1), dict(rate=21), dict(rate=True)):
        try: S.clean(buy(**bad)); assert 0, bad
        except S.Bad: pass
    t = S.turn(c, [dict(key='need0_amount', value=60000)]); assert abs(t['needs'][0]['price']-300000) < 1 and S.clean({**S.as_form(c)})['needs'][0]['rise'].home == n['rise'].home
    print(f'房子：40 萬、頭期款 8 萬、25 年、4.5%，每月 {p:,.0f} 元；不隨物價漲；想要的不進安全那層；都付得出來的機會 {just[1]:.0%} → {full[1]:.0%}')
def blocks():
    """Random pictures: the money the engine takes out and puts in, month by month, against a separate sum of the drawn areas. Steps, slopes, sums in one go, loans, money in, linked ends, blocks that are off."""
    r = np.random.default_rng(5); seen = dict.fromkeys(('step', 'once', 'loan', 'in', 'until', 'off', 'must', 'wish'), 0)
    def area(p, y):                                              # the drawn height in the middle of year y: at a step the later value counts
        q = y+.5; k = max(i for i in range(len(p)-1) if p[i][0] <= q and p[i+1][0] > p[i][0]); (a, v), (b, w) = p[k], p[k+1]; return v+(w-v)*(q-a)/(b-a)
    for _ in range(400):
        age = int(r.integers(18, 70)); end = 90; Y = end-age; g = float(r.choice([0, 2.1])); up = 1+g/100; flat = lambda v: [[age, float(v)], [end, float(v)]]; B = []
        for i in range(int(r.integers(1, 6))):
            a = int(r.integers(age, end-2)); p = [[a, float(r.integers(1, 80)*50)]]; loan = bool(r.random() < .3)
            for _ in range(int(r.integers(1, 5))):
                x = p[-1][0]
                if x >= end: break
                b = int(min(end, x+r.choice([1, 1, 2, 5, 20]))); p.append([b, p[-1][1] if r.random() < .6 or loan else float(r.integers(0, 80)*50)])
                if b < end and r.random() < .6: p.append([b, float(r.integers(1, 80)*50)])
            if len(p) > 2 and p[-1][0] == p[-2][0]: p.pop()
            B.append(dict(id=i+1, name='x', dir='in' if r.random() < .25 else 'out', must=bool(r.random() < .5), loan=loan, off=bool(r.random() < .15), until=int(r.integers(1, 6)) if r.random() < .25 else None, points=p))
        c = S.clean(dict(money=1e5, years=1, goal=0, grow=g, plan=dict(age=age, end=end, income=flat(3000), living=flat(2000), blocks=B))); want = np.zeros(Y*12); m = np.arange(Y*12)//12; want += (3000-2000)*up**m; on = {b['id']: b for b in B if not b['off']}
        for b in on.values():
            p = [list(q) for q in b['points']]
            if b['until'] is not None: p[-1][0] = max(p[-2][0]+1, on[b['until']]['points'][0][0] if b['until'] in on and b['until'] != b['id'] else end); seen['until'] += 1
            sign = 1 if b['dir'] == 'in' else -1; jumps = [p[0][0]]+[q[0] for o, q in zip(p, p[1:]) if o[0] == q[0]]+[p[-1][0]]; last = jumps[-2]; seen['step'] += len(jumps) > 2; seen['must' if b['must'] else 'wish'] += 1; seen['in'] += sign > 0; seen['loan'] += b['loan']
            for a, z in zip(jumps, jumps[1:]):
                for y in range(a, z):
                    v = area(p, y); t = y-age
                    if t >= Y: continue
                    price = up**(a-age) if b['loan'] and a == last else up**t
                    if z-a == 1: seen['once'] += 1; k = max(t, 1); want[k*12-1] += sign*12*v*up**k
                    else: want[t*12:t*12+12] += sign*v*price
        seen['off'] += len(B)-len(on); f = E._stretch(c, c['ins'])-E._stretch(c, c['outs'])
        for n in c['needs']:
            if n['must']: f -= E._once(c, n)
        E._buy(c, f, [(n['year'], n['amount'], n.get('rise')) for n in c['needs'] if not n['must']]); assert np.allclose(f, want, atol=.02*12*len(B)+.6*len(B)), (np.abs(f-want).max(), B, age)
    assert min(seen.values()) > 20, seen; bad = 0
    P = dict(age=32, end=90, income=[[32, 1.], [90, 1.]], living=[[32, 1.], [90, 1.]]); one = dict(id=1, name='x', dir='out', points=[[40, 1.], [41, 1.]])
    for p in (dict(P, age=17), dict(P, end=101), dict(P, income=[[33, 1], [90, 1]]), dict(P, income=[[32, -1], [90, 1]]), dict(P, blocks=[dict(one, points=[[41, 1], [40, 1]])]), dict(P, blocks=[dict(one, points=[[40, 1], [40, 2]])]), dict(P, blocks=[one, one]), dict(P, blocks=[dict(one, dir='x')]), dict(P, blocks=[dict(one, points=[[40, float('nan')], [41, 1]])]), 'x'):
        try: S.clean(dict(money=1, years=1, plan=p)); assert False, p
        except S.Bad: bad += 1
    home = lambda y: S.clean(dict(money=1e5, years=1, goal=0, plan=dict(P, blocks=[dict(id=1, name='買房', dir='out', loan=True, points=[[39, 6667.], [40, 6667.], [40, 1771.], [65, 1771.]]), dict(id=2, name='房租', dir='out', must=True, until=1, points=[[32, 1500.], [90, 1500.]])]))); c = home(0); n, = c['needs']; f = np.zeros(58*12); E._buy(c, f, [(9, n['amount']/2, n['rise'])]); assert np.isclose(-f[107], 40002*1.021**9) and np.isclose(-f[10*12], 1771/2*1.021**10-1500*1.021**10) and np.isclose(-f[34*12+11], 1771/2*1.021**10-1500*1.021**34) and np.isclose(-f[35*12], -1500*1.021**35) and f[:107].sum() == 0      # two years later and half the size: everything moves along
    print(f'積木換成錢：400 張隨機的圖跟另外算的一樣 {seen}，{bad} 種壞資料會擋下')
def search():
    """The fast search of a what-if gives the same best count as working out every portfolio."""
    rng = np.random.default_rng(11); ALL = E.build_mixes(); n = 0
    for _ in range(40):
        y = int(rng.integers(8, 60)); c = plan(rng, y, float(rng.choice([.4, .7, 1.]))); R = S.futures(y); F = E.simulate(R, ALL, c); full = float(np.nanmax(np.where(E.allowed(ALL, c), E.surest(F), 0))); assert abs(E.search(R, c)-full) < 1e-9, (y, full, E.search(R, c)); n += 0 < full < 1
    assert n > 5; print(f'快的算法：40 個隨機計畫跟全部算的一樣，{n} 個不是全過也不是全敗')
if __name__ == '__main__':
    for part in (blocks, house, raises, fates, sums, goals, together, cash_first, near, near_cash, picture, shape, less, hold, edge, elsewhere, speed, rules, search, gap):
        if len(sys.argv) < 2 or part.__name__ in sys.argv: part(*(map(int, sys.argv[2].split('/')) if part is gap and len(sys.argv) > 2 else ()))
    print('全部通過')
