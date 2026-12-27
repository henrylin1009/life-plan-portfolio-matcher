"""The map page, where the client picks one of the closest portfolios: up to four portfolios close to the client's preference, see similar() in engine.py. No AI."""
import numpy as np
import engine as E, say, you, yours
FEW = .10                                                         # below this share of safe portfolios the plan is called tight
# ---------- the similar ones
def three(q): a = q['after']; return [(f'{q["when"]}一般有', q['mid']), (f'{a["name"]}，運氣差時剩', a['bad']) if a else (f'{q["span"]}運氣差時最低剩', q['low']), ('一年配息和利息', q['pay'])]
def rows(s, form, whole):
    """The places in ok, the best first. Kept until something new is learned."""
    base = s.base(); k = (base, len(s.log), s.t.lp.tobytes(), s.cap); keep = s.__dict__.get('near_')
    if keep and keep[0] == k: return keep[1]
    got = E.similar(s.t, s.MX, base, None if s.cap is None else 1.05*s.F[s.ok[s.cap], 8]); s.near_ = (k, got); return got
rough = lambda v: float(f'{v:.3g}') if v >= 1e3 else round(float(v), -1)      # the amount as the page writes it, so the differences add up
CLEAR = .05                                                       # a difference to the best one is only named from here, as a part of the best one's
def apart(s, r, best):
    """How a portfolio differs from the best one, in a few words, and only what is clear."""
    a, b = s.F[r], s.F[best]; out = []
    for k, up, down in ((8, '衝一點', '穩一點'), (4, '配息多一點', '配息少一點')):
        if abs(a[k]-b[k]) >= CLEAR*abs(b[k])-1e-12 and a[k] != b[k]: out.append(up if a[k] > b[k] else down)
    return '，'.join(out)
def page(s, form, whole):
    J = rows(s, form, whole); R = [int(s.ok[j]) for j in J]; W = [s.MX[r] for r in R]; N = [three(yours.side(s, r, form, whole)) for r in R]; out = []; used = set(); w = you.page(s); d = E.distance(s.t)
    for i, r in enumerate(R):
        w_ = np.round((W[i]-W[0])*100).astype(int); name = '最像你'; nums = []
        if i:
            up, down = say.NAMES[int(w_.argmax())], say.NAMES[int(w_.argmin())]; name = next((n for n in (f'多一點{up}', f'少一點{down}') if n not in used), f'多一點{up}，少一點{down}')
        used.add(name)
        for (n, v), (_, b) in zip(N[i], N[0]): x, y = rough(v), rough(b); nums.append(dict(n=n, v=say.big(v), d=None if not i else '一樣' if abs(x-y) < 1 else f'{"多" if x > y else "少"} {say.big(abs(x-y))}'))
        out.append(dict(name=name, far=round(float(d[J[i]]), 2), apart=apart(s, r, R[0]) if i else '', out=[[int(-w_[k]), say.NAMES[k]] for k in range(6) if w_[k] < 0], into=[[int(w_[k]), say.NAMES[k]] for k in range(6) if w_[k] > 0], mix=[dict(k=k, name=say.NAMES[k], share=int(round(float(W[i][k])*100))) for k in range(6) if W[i][k] > 1e-9], nums=nums))
    n = len(out); f = say.fit(s); tight = f['level'] != 'green' or f['count'] < FEW*f['total']
    return dict(title='這個最靠近你' if n == 1 else f'這 {n} 個最靠近你', why=w['title'], only=None if n > 1 else '你的計畫比較緊，沒有別的這麼近。' if tight else '別的都沒有這麼近。', edge=max(E.CLOSE, *(q['far'] for q in out)), rows=out)
ROADS = 15                                                       # so many grey roads, from the least growth to the most
def taste(s, form, whole):
    """The page "this is you": where the client stands in both tastes (0 = left, 100 = right, wide = half the width of the bar, None = not asked), the one price, and the road of the portfolio that fits best among all that are enough."""
    import carry, learn, spans
    if not s.log: return None
    row = int(s.ok[rows(s, form, whole)[0]])
    if row not in (road := s.__dict__.setdefault('road_', {})):
        o = s.ok[np.argsort(s.F[s.ok, 0])]; at = [12*y for y in range(s.e['years']+1)]; f = carry.fan(s, row)
        road[row] = dict(mid=f['mid'], need=f['need'], grey=s.__dict__.setdefault('grey_', None) or [spans.short(np.median(spans.Side(s, int(o[i])).v[:, at], axis=0)) for i in np.unique(np.linspace(0, len(o)-1, min(ROADS, len(o))).round().astype(int))]); s.grey_ = road[row]['grey']
    bars = []
    for k, p in zip((learn.SWING, learn.PAY), learn.end(s)['parts']):
        m, d, _ = learn.belief(s.t, s.t.lp, k); bars.append(dict(text=p['text'], at=round(100*(1-m if k == learn.SWING else m)) if learn.asked(s, k) else None, wide=round(100*d)))
    return dict(bars=bars, worth=you.worth(s), age=s.c.get('age'), **road[row])
