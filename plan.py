"""What the client would like without the plan, next to what the plan can carry. One rule for everybody:
1 the mix the client would like passes the client's own test (every must is paid in at least 90 of 100 futures): nothing to say
2 else the must payments of the next N years are kept in cash, N = 1 to 5, and the rest stays in that mix: the first N that passes
3 else the mix the program recommends."""
import functools
import numpy as np
import engine as E, session as S
MOST = 5; LARGE = .2                                            # years kept in cash at most; from this part in cash on, a year is drawn as careful
@functools.lru_cache(4)
def alone(years):
    """The table for money that is only left alone: no income, no spending. The same for every client with as many years."""
    return E.simulate(S.futures(years), E.build_mixes(), dict(money=1e5, years=years, ins=[], outs=[], needs=[], goal=0, floor=0, sure=.9, other=0., other_use=False))
def scores(s):
    """For each possible person and each mix that is allowed, how much it is liked without the plan: growth, swings, yield and bad luck, nothing about what must be paid. Large, so it is not kept."""
    F = alone(s.e['years']); may = np.flatnonzero(E.allowed(s.MX, s.e)); X = np.stack([F[may, 6], -F[may, 8], F[may, 4], F[may, 17]], 1); U = s.t.tastes[:, [0, 1, 2, 4]] @ X.T; return may, U/np.maximum(np.ptp(U, 1), 1e-9)[:, None]
def board(s):
    """The picture of the first pick, place by place: row numbers of the big table, over every mix that is allowed. Nothing about the plan."""
    if getattr(s, 'wide_', None) is None: may = np.flatnonzero(E.allowed(s.MX, s.e)); s.wide_ = may[E.board(alone(s.e['years'])[may], s.MX[may])]
    return s.wide_
def hear(s, at):
    """The first pick as one answer about taste, the same sum as in Talk.hear, with the scores that know nothing of the plan."""
    may, U = scores(s); G = board(s); S_ = U[:, np.searchsorted(may, G.ravel())]; z = np.exp(E.PICK*(S_-S_.max(1, keepdims=True))); s.t.lp += np.log(.8*z[:, at[0]*G.shape[1]+at[1]]/z.sum(1)+.2/S_.shape[1]); s.t.picked = True
def bare(s): return dict(money=s.e['money'], years=s.e['years'], ins=[], outs=[], needs=[], goal=0, floor=0, sure=.9, other=0., other_use=False, grow=s.e.get('grow', 0.))
def want(s): may, U = scores(s); return int(may[(s.t.p() @ U).argmax()])
def ahead(c, n):
    """The cash to hold each month: the most that is missing at any time in the next n years, with the income of those years counted."""
    f = E._flows(c); M = len(f); d = np.r_[0, np.cumsum(-f)]; return np.array([max(float(d[t+1:min(t+12*n, M)+1].max()-d[t]), 0.) if t < M else 0. for t in range(M)])
def walk(s, w, n=0):
    """The share of futures in which something is not paid, the year each one goes wrong, the money at the end of each year, and the cash held."""
    c = E.without_goals(s.e); R = S.futures(c['years']); r = R[:, :c['years']*12]; f = E._flows(c); must = np.nonzero(E._items(c)[0]['line'] != 0)[0]; first = ahead(c, n) if n else E._first(c)
    _, V, raw, _ = E._walk(r, w, c['money'], f, E._soft(c), first); raw = E._helped(R, raw, c); lost = np.zeros(raw.shape, bool); lost[:, must] = raw[:, must] < -1e-6
    for t, a in E.points(c, True): lost[:, t] |= V[:, t] < a-1e-6
    lost[:, -1] |= V[:, -1] < c['floor']-1e-6; return dict(bad=float(lost.any(1).mean()), year=np.where(lost.any(1), lost.argmax(1)//12+1, 0), money=V[:, 11::12], first=first, V=V)
def find(s):
    """Which of the three it is, with the numbers."""
    w = s.MX[want(s)]; sure = s.e['sure']; a = walk(s, w); out = dict(want=w, case=1, a=a)
    if 1-a['bad'] >= sure-1e-9: return out
    for n in range(1, MOST+1):
        b = walk(s, w, n)
        if 1-b['bad'] >= sure-1e-9: return {**out, 'case': 2, 'years': n, 'b': b}
    return {**out, 'case': 3, 'b': walk(s, s.MX[int(s.ok[s.shown()])])}
