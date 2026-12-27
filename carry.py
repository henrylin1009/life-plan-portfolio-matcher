"""Does the plan hold: what the page with the blocks shows."""
import numpy as np
import engine as E
BARS = 24
def full(v): return int(np.floor(float(v)*100+1e-6))                    # times out of 100, never rounded up to the line
def steps(s):
    """Which portfolio stands for each bar: all cash first, then all the others that are allowed, from calm to bold in equal steps of the swings, and for each step its best one. None = no portfolio swings like that."""
    coin = int((s.MX[:, 3] > .999).argmax()); may = np.flatnonzero(E.allowed(s.MX, s.e)); may = may[may != coin]; p = E.surest(s.F[may]); x = s.F[may, 8]; k = np.minimum(((x-x.min())/max(np.ptp(x), 1e-12)*BARS).astype(int), BARS-1); out = [coin]
    for b in range(BARS): at = np.flatnonzero(k == b); out.append(int(may[at[p[at].argmax()]]) if len(at) else None)
    return out
def bars(s):
    """For each bar: times out of 100 that are enough, and 2 = as sure as the client asks for, 1 = still okay, 0 = not enough."""
    one = lambda p: [full(p), dict(green=2, yellow=1, red=0)[E.level(p, s.e['sure'])]]
    return [None if r is None else one(E.surest(s.F[r])) for r in steps(s)]
def fan(s, row):
    """The picture of the money with one portfolio: with bad, usual and good luck (10, 50 and 90 of 100 are lower) and how much is needed, today and at the end of each year, in today's money. What is needed is enough in as many futures as the client asks for."""
    import spans
    z = spans.Side(s, row); at = [12*y for y in range(s.e['years']+1)]; must = bool(E._items(s.e)[0]['line'].any())
    low, mid, high = np.percentile(z.v[:, at], (10, 50, 90), axis=0); return dict(low=spans.short(low), mid=spans.short(mid), high=spans.short(high), need=spans.short(z.line(at)) if must else None)
def roads(s, row):
    """One hundred futures for the moving picture: as many of them run short as the count says. Both kinds are taken evenly from their own row, sorted by the money at the end or by the year it runs short, and never picked for their looks.
    The money today and at the end of each year, in today's money, and the year in which something that must be paid could not be paid (0 = never)."""
    import spans
    z = spans.Side(s, row); must = E._items(s.e)[0]['line'] != 0; short = (z.raw < -1e-6) & must; year = np.where(short.any(1), short.argmax(1)//12+1, 0); good, bad = (np.flatnonzero(q) for q in (year == 0, year > 0)); n = full(len(good)/len(year))
    even = lambda l, k: l[np.linspace(0, len(l)-1, k).round().astype(int)] if k and len(l) else l[:0]
    i = np.r_[even(good[np.argsort(z.v[good, -1], kind='stable')], n), even(bad[np.argsort(year[bad], kind='stable')], 100-n)]; i = i[np.random.default_rng(7).permutation(len(i))]
    return dict(paths=[spans.short(v) for v in np.maximum(z.v[i][:, ::12], 0)], fail=year[i].tolist())
def best(s): B = bars(s); m = max(b[0] for b in B if b); return next(i for i, b in enumerate(B) if b and b[0] == m)
def fans(s): return [None if r is None else fan(s, r) for r in steps(s)]
def cash(s): return full(E.surest(s.F[(s.MX[:, 3] > .999).argmax()]))
