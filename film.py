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
