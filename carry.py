"""Does the plan hold: what the page after the animation shows, and which single change is enough when it does not."""
import numpy as np
import engine as E, session as S
BARS = 24
def full(v): return int(np.floor(float(v)*100+1e-6))                    # times out of 100, never rounded up to the line
def bars(s):
    """All portfolios that are allowed, from calm to bold in equal steps of the swings. For each step its best one: times out of 100 that are enough, and 2 = fits, 1 = enough but not as sure as the best, 0 = not enough. None = no portfolio swings like that."""
    may = np.flatnonzero(E.allowed(s.MX, s.e)); p = E.surest(s.F[may]); x = s.F[may, 8]; k = np.minimum(((x-x.min())/max(np.ptp(x), 1e-12)*BARS).astype(int), BARS-1); ok = set(s.ok.tolist()); out = []
    for b in range(BARS):
        at = np.flatnonzero(k == b)
        if not len(at): out.append(None); continue
        i = at[p[at].argmax()]; out.append([full(p[i]), 2 if int(may[i]) in ok else 1 if p[i] >= s.e['sure']-1e-9 else 0])
    return out
def cash(s): return full(E.surest(s.F[(s.MX[:, 3] > .999).argmax()]))
def chances(client, W=None):
    """For each portfolio the chance that everything that must be paid is, also when it is small."""
    c = E.without_goals(client); R = S.futures(c['years']); MX = E.build_mixes(); w = MX[E.allowed(MX, c)]; w = w if W is None else w[W]; cut = E._cut(R)
    b = E._quick_basics(*cut, c, w) if cut is not None and E._simple(c) else np.array([E._basic(R[:, :c['years']*12], v, c, E._flows(c), np.nonzero(E._items(c)[0]['line'])[0], E._later(E._items(c))[0], E._soft(c), E.points(c, True)) for v in w])
    return E.surest(b)
def ways(s, kinds, settle):
    """kinds: for each kind of change the plans after it, the smallest change first. For each the first one that is enough: [which one, times out of 100], None = not even the largest is. A few good portfolios find the step, all of them give the number."""
    may = np.flatnonzero(E.allowed(s.MX, s.e)); p = E.surest(s.F[may]); x = np.argsort(s.F[may, 8], kind='stable'); some = np.unique(np.r_[np.argsort(-p, kind='stable')[:90], x[::max(1, len(x)//60)]]); out = []
    for L in kinds:
        lo, hi = 0, len(L)-1
        if hi < 0: out.append(None); continue
        top = chances(settle(L[hi]), some).max(); line = s.e['sure']+E.NEAR if top >= s.e['sure']+E.NEAR else s.e['sure']      # a little above the line, so that there is more than one portfolio to choose from
        if top < line-1e-9: out.append(None); continue
        def good(i): return chances(settle(L[i]), some).max() >= line-1e-9
        while lo < hi:
            m = (lo+hi)//2; lo, hi = (lo, m) if good(m) else (m+1, hi)
        out.append([hi, full(chances(settle(L[hi])).max())])
    return out
