"""Does the plan hold: what the page with the blocks shows."""
import numpy as np
import engine as E
BARS = 24
def full(v): return int(np.floor(float(v)*100+1e-6))                    # times out of 100, never rounded up to the line
def bars(s):
    """All cash first, then all the other portfolios that are allowed, from calm to bold in equal steps of the swings. For each step its best one: times out of 100 that are enough, and 2 = as sure as the client asks for, 1 = still okay, 0 = not enough. None = no portfolio swings like that."""
    one = lambda p: [full(p), dict(green=2, yellow=1, red=0)[E.level(p, s.e['sure'])]]; coin = int((s.MX[:, 3] > .999).argmax())
    may = np.flatnonzero(E.allowed(s.MX, s.e)); may = may[may != coin]; p = E.surest(s.F[may]); x = s.F[may, 8]; k = np.minimum(((x-x.min())/max(np.ptp(x), 1e-12)*BARS).astype(int), BARS-1); out = [one(E.surest(s.F[coin]))]
    for b in range(BARS): at = np.flatnonzero(k == b); out.append(one(p[at].max()) if len(at) else None)
    return out
def cash_line(s):
    """Everything in cash, for the picture under the blocks: the money with bad luck (10 of 100 are lower) and how much is needed, today and at the end of each year, in today's money. The same rule as everywhere: what is needed is enough in as many futures as the client asks for."""
    import spans
    z = spans.Side(s, int((s.MX[:, 3] > .999).argmax())); at = [12*y for y in range(s.e['years']+1)]; must = bool(E._items(s.e)[0]['line'].any())
    low, mid, high = np.percentile(z.v[:, at], (10, 50, 90), axis=0); return dict(low=spans.short(low), mid=spans.short(mid), high=spans.short(high), need=spans.short(z.line(at)) if must else None)
def cash(s): return full(E.surest(s.F[(s.MX[:, 3] > .999).argmax()]))
