"""Money that comes in as a block of its own: every month or once. Only made-up clients."""
import copy, numpy as np
import engine as E, report, session as S
from test_yours import PEOPLE
MX = E.build_mixes(); PICK = [int(np.abs(MX-np.array(w)).sum(1).argmin()) for w in ([0, 0, 0, 1, 0, 0], [.2, .2, .6, 0, 0, 0], [.5, .5, 0, 0, 0, 0])]
def with_(c, *B):
    c = copy.deepcopy(c); L = c['plan']['blocks']; k = max([b['id'] for b in L], default=0)
    for i, (name, points) in enumerate(B): L.append(dict(id=k+i+1, name=name, dir='in', must=False, loan=False, off=False, until=None, points=points))
    return c
def counts(form): c = E.without_goals(S.clean(form)); return [float((E.fates(S.futures(c['years']), MX[k], c)[1] == 0).mean()) for k in PICK]
def clean(form): return E.without_goals(S.clean(form))
def monthly():
    """A block of 800 a month is the same as 800 more on a line that does not grow with the pay, month by month, in the prices of each year."""
    for n, c in PEOPLE.items():
        a, z = c['plan']['age']+4, c['plan']['age']+14; base = clean(c); new = clean(with_(c, ('租金', [[a, 800], [z, 800]]))); d = E._flows(new)-E._flows(base); Y = new['years']; want = np.zeros(Y*12); up = 1.025
        for y in range(4, min(14, Y)): want[y*12:(y+1)*12] = 800*up**y
        assert np.allclose(d, want, atol=.01), n
def once():
    """A sum of 100,000 comes in on one day, at the prices of that year."""
    for n, c in PEOPLE.items():
        a = c['plan']['age']+6; d = E._flows(clean(with_(c, ('遺產', [[a, 1e5/12], [a+1, 1e5/12]]))))-E._flows(clean(c)); at = np.flatnonzero(np.abs(d) > .01); assert len(at) == 1 and at[0] == 6*12-1 and np.isclose(d[at[0]], 1e5*1.025**6), (n, at, d[at])
def better():
    """More money is never worse, for the counts too, and a tenth less of it is one of the rows of the report."""
    for n in ('黃', '退休', '沒大事'):
        c = PEOPLE[n]; a = c['plan']['age']+4; x, y, z = counts(c), counts(with_(c, ('租金', [[a, 500], [a+15, 500]]))), counts(with_(c, ('遺產', [[a, 6e4/12], [a+1, 6e4/12]]))); assert all(q >= p for p, q in zip(x, y)) and all(q >= p for p, q in zip(x, z)), n; print(f'{n}：現金、穩、衝，本來 {[round(v*100, 1) for v in x]}，每月多 500 {[round(v*100, 1) for v in y]}，一次多 6 萬 {[round(v*100, 1) for v in z]}')
    f = with_(PEOPLE['黃'], ('租金', [[a, 500], [a+15, 500]])); L = {i[1]: i[2] for i in report.items(f)}; assert L['租金'] == -1; less = next(i[4] for i in report.items(f) if i[1] == '租金')(.9); assert less['plan']['blocks'][-1]['points'] == [[a, 450], [a+15, 450]]
if __name__ == '__main__': monthly(); once(); better(); print('全部通過')
