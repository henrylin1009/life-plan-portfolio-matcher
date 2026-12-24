"""What the moving pictures show. Nothing here changes a number: every line is one future of the engine, taken evenly and never picked for its looks."""
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import engine as E, session as S

SOME = 40; FEW = 10; OWN = 60; MIXES = 24
def today(V, c): return V/(1+c.get('grow', 0.))**np.arange(V.shape[1])      # money in today's money
def tidy(v): return [[float(f'{q:.4g}') for q in p] for p in v]
def group(R, w, c, take, name=None):
    V, year, _ = E.fates(R, np.asarray(w, float), c); V = today(V, c); at = np.linspace(0, len(V)-1, take).round().astype(int)
    late = year[year > 0]; return dict(name=name, ok=int((year == 0).sum()), of=len(V), safe=bool((year == 0).mean() >= c.get('sure', .9)-1e-9), paths=tidy(V[at]), fail=year[at].tolist(), when=int(np.median(late)) if len(late) else 0), V
def tries(client):
    """For the light page while the big table is being worked out: a few portfolios with a name, then more of them, evenly from the list."""
    c = E.without_goals(client); R = S.futures(c['years']); MX = E.build_mixes(); may = E.allowed(MX, c); named = [('全部現金', (0, 0, 0, 1, 0, 0)), ('一半股票，一半債券', (.2, .2, .5, 0, .1, 0)), ('全部股票', (.4, .4, 0, 0, .2, 0))]; out = []; top = 0
    for n, w in named:
        w = np.array(w); i = np.abs(MX-w).sum(1).argmin()
        if np.abs(MX[i]-w).sum() > 1e-9 or (n != '全部現金' and not may[i]): continue
        g, V = group(R, w, c, SOME, n); out.append(g); top = max(top, float(np.percentile(V.max(1), 60)))
    rows = np.flatnonzero(may); rows = rows[np.random.default_rng(7).permutation(len(rows))[:MIXES]]; rows = rows[np.argsort(MX[rows][:, [0, 1, 4, 5]].sum(1), kind='stable')]      # fewest stocks first, like the dots
    more = [group(R, MX[i], c, FEW)[0] for i in rows]
    return dict(groups=out, more=more, must=bool(E._items(c)[0]['line'].any()), top=max(top, c['money'])*1.1)
def span(s, n=60):
    """How the usual money moves, over all the portfolios that hold: the lowest, the middle and the highest of their usual lines, every year. n of them, evenly from the lowest to the highest end, both ends always in."""
    if not len(s.ok): return None
    order = s.ok[np.argsort(s.F[s.ok, 0])]; pick = order[np.unique(np.linspace(0, len(order)-1, min(n, len(order))).round().astype(int))]; L = np.array([[s.e['money'], *s.story(int(r))['left'][1]] for r in pick])
    return tidy([L.min(0), np.median(L, 0), L.max(0)])
def settle(s):
    """Where the light page comes to rest. gap: nothing holds, so the best portfolio with its own futures instead."""
    if s.zone == 1 and len(s.ok): return dict(span=span(s), count=len(s.ok), best=None)
    may = E.allowed(s.MX, s.e) & (-s.F[:, 3] <= s.e.get('max_fall', 1.)); i = int(np.where(may, E.surest(s.F), -1).argmax()); return dict(span=None, count=len(s.ok), best=own(s, s.MX[i])['base'])
def board(s):
    """Everything the picture to pick on needs, worked out once: moving the finger only changes what is shown. For each portfolio on it: the mix, the numbers, the money every year (bad luck, usual, good luck) and some of its futures."""
    import plan; G = plan.board(s); cells, at = np.unique(G, return_inverse=True); R = S.futures(s.e['years']); m = s.e['money']; c = plan.bare(s); F = plan.alone(s.e['years'])
    def one(j):
        r = int(j); V, year, _ = E.fates(R, s.MX[r], c); f = F[r]; k = np.arange(20)*(len(V)//20); return dict(w=[round(float(v), 2) for v in s.MX[r]], bad=round(float(-f[9]*m)), fall=round(float(-f[9])*100, 1), pay=round(float(f[4]*m)), lines=tidy(np.percentile(V, [10, 50, 90], axis=0)), paths=[[float(f'{q:.3g}') for q in p] for p in V[k]], fail=year[k].tolist())
    with ThreadPoolExecutor(4) as pool: rows = list(pool.map(one, cells))
    return dict(size=list(G.shape), at=at.reshape(G.shape).tolist(), rows=rows, years=s.e['years'], count=len(np.unique(G)), F=F[cells])
def own(s, w):
    """One portfolio and its own futures. The share that fails among the lines is the true share. draws: futures taken at random, for "one more future"."""
    R = S.futures(s.e['years']); out = {}
    for k, buys in dict(base=(), after=[(n['year'], n['amount'], n.get('rise')) for _, n in s.wants]).items():
        if k == 'after' and not buys: out[k] = None; continue
        V, year, g = E.fates(R, np.asarray(w, float), s.e, buys); ok, bad = np.flatnonzero(year == 0), np.flatnonzero(year); m = int(round(OWN*len(bad)/len(V)))
        if len(bad) and not m: m = 1
        if len(ok) and m == OWN: m = OWN-1
        even = lambda a, n: a[np.linspace(0, len(a)-1, n).round().astype(int)] if n else a[:0]; at = np.sort(np.concatenate([even(ok, OWN-m), even(bad, m)])); one = np.random.default_rng(11).permutation(len(V))[:40]
        out[k] = dict(ok=len(ok), of=len(V), paths=tidy(V[at]), fail=year[at].tolist(), draws=[dict(path=tidy([V[i]])[0], fail=int(year[i]), worst=int(g[i].argmin())+1, fall=round(float(-g[i].min())*100)) for i in one])
    return out
