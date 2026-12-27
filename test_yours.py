"""What was made for the compare page: the need line agrees with the 90 of 100 test, the same counts everywhere, the smallest change is really the smallest, and the walk without AI. No AI is asked, only made-up clients."""
import copy, json, os, time
os.environ['IGM_AI'] = 'off'
import numpy as np
import lang, ai, choices as C, engine as E, report, session as S, spans, web as W, yours as Y
def plan(age, money, stop, pay, pension, living, blocks=()):
    inc = [[age, pay], [stop, pay], [stop, pension], [95, pension]] if stop else [[age, pension], [95, pension]]
    return dict(money=money, years=95-age, goal=0, sure=90, why=[0], guess=[], keep=[], plan=dict(age=age, end=95, income=inc, living=[[age, living], [95, living]], blocks=[dict(id=i+1, dir='out', loan=False, off=False, until=None, **b) for i, b in enumerate(blocks)]))
TRIP = dict(name='旅行', must=False, points=[[65, 1200], [80, 1200]]); ROOF = dict(name='修屋頂', must=True, points=[[45, 2500], [46, 2500]])
PEOPLE = dict(目標=plan(40, 120000, 65, 5600, 2000, 3700, [ROOF, TRIP]), 沒目標=plan(40, 120000, 65, 5600, 2000, 3700, [ROOF]), 沒大事=plan(45, 220000, 66, 6500, 2200, 4300), 退休=plan(70, 400000, 0, 0, 1500, 2600), 黃=plan(65, 300000, 0, 0, 1500, 2600), 紅=plan(65, 300000, 0, 0, 1500, 3400))
def room(c):
    r = W.Room(S.clean(c)); r.form = c; W.ROOMS[r.id] = r
    while r.state == 'working': time.sleep(.05)
    return r
def pair(s): o = s.ok[np.argsort(s.F[s.ok, 8])]; return int(o[len(o)//5]), int(o[len(o)*4//5])
def numbers():
    for name, c in PEOPLE.items():
        r = room(c); s = r.s; whole = r.whole(); lv = {'黃': 'yellow', '紅': 'red'}.get(name, 'green'); assert r.fit(s)['level'] == lv, (name, r.fit(s)['level'], r.fit(s)['best']); assert (whole is not None) == (name == '目標'), name
        if name == '紅': assert not len(s.ok); continue
        d = spans.make(s, *pair(s), whole); f = Y.findings(s, d, c, whole)
        for card in d['cards']:
            row = card['row']; z = spans.Side(s, row); n = z.count(); assert n == int(E.surest(s.F[row])*100+1e-9); assert (s.e['money'] >= z.line([0])[0]-1) == (n >= 90)
            y = Y.side(s, row, c, whole); assert y['needs'] == n
            if whole: t = report.together(s, c, row); assert (t['n'], t['need']) == (y['goals'], n)
            assert all(a['need'] <= (a['goal'] if a['goal'] is not None else a['need'])+1e-6 and a['bad'] <= a['mid'] <= a['good'] for a in y['rows'])
        assert ('change' in f) == (whole is not None and any(Y.side(s, k['row'], c, whole)['goals'] < 90 for k in d['cards']))
    print('需求線和 90 次的檢查一致，次數到處一樣')
def smallest():
    c = plan(40, 120000, 65, 5600, 2000, 4100, [ROOF, TRIP]); r = room(c); s = r.s; row = pair(s)[0]; w = s.MX[row]
    def n(f): e = E.without_goals(S.whole(f)); return (E.fates(S.futures(e['years']), w, e)[1] == 0).mean()
    assert n(c) < .9, n(c); before = copy.deepcopy(c); L = Y.changes(s, row, c); assert L and c == before
    v = next(v for v in range(50, 3000, 50) if n(Y.cut(c, v)) >= .9); y = next(y for y in range(1, 9) if n(Y.later(c, y)) >= .9)
    for t in L: assert (f'少花 {v:,}' in t) if '少花' in t else (f'晚 {y} 年' in t) if '退休' in t else '旅行' in t, (t, v, y)
    print('改法是最小的一步：', L)
def talk():
    """Without AI everything goes on. The question back has fixed words, and "about the same" is a middle answer."""
    r = room(PEOPLE['沒大事']); n = 0; asked = 0
    while r.state == 'question' and n < 20:
        n += 1; c = W.compare(dict(id=r.id, kind='cmp')); assert 3 <= len(c['stops']) <= 5 and c['stops'][-1]['at'] == 12*r.s.e['years']
        k = r.s.now['n']; calm = n > 2; W.answer(dict(id=r.id, n=k, y=6 if (r.s.F[r.s.now['b'], 8] < r.s.F[r.s.now['a'], 8]) == calm else 4))
        if r.doubt: asked += 1; assert r.view()['doubt']['text'].endswith('？'); W.answer(dict(id=r.id, n=k, y=5, sure=True)); assert r.doubt is None
    assert r.state == 'similar' and 3 <= n <= 8; print(f'AI 關掉也走得完，回了 {n} 次，反問 {asked} 次')
def near():
    """The closest ones: the distance is the lost score over the possible people, the best one is always there, the others are near enough and different enough, and the small words come from the numbers."""
    for name in ('目標', '沒大事', '退休', '黃'):
        r = room(PEOPLE[name]); n = 0
        while r.state == 'question': n += 1; W.answer(dict(id=r.id, n=r.s.now['n'], y=0 if n % 2 else 1, sure=True))
        s = r.s; t = s.t; p = t.p(); S_ = t.S; d = E.distance(t); some = range(0, len(s.ok), max(1, len(s.ok)//25))
        assert all(abs(d[j]-100*sum(p[i]*(S_[i].max()-S_[i, j]) for i in range(len(p)))) < 1e-6 for j in some) and (d >= -1e-9).all() and d.argmin() == t.recommend()
        J = C.rows(s, r.form, r.whole()); W_ = s.MX[s.ok[J]]; far = lambda a, b: np.abs(a-b).sum()/2; assert J[0] == s.base() and 1 <= len(J) <= E.OFFERS and all(d[j] <= E.CLOSE+1e-9 for j in J[1:]) and [d[j] for j in J[1:]] == sorted(d[j] for j in J[1:])
        assert all(far(W_[a], W_[b]) >= E.SPREAD-1e-9 for a in range(len(J)) for b in range(a))
        if len(J) < E.OFFERS: assert all(d[j] > E.CLOSE or min(far(s.MX[s.ok[j]], w) for w in W_) < E.SPREAD for j in range(len(d)))      # nothing was left out
        P = C.page(s, r.form, r.whole()); F = s.F[s.ok[J]]; assert P['edge'] >= max(q['far'] for q in P['rows']) and P['rows'][0]['name'] == '最像你' and len({q['name'] for q in P['rows']}) == len(J)
        for q, f in zip(P['rows'][1:], F[1:]):
            want = [w for k, up, down in ((8, '衝一點', '穩一點'), (4, '配息多一點', '配息少一點')) for w in ([up] if f[k] >= 1.05*F[0][k] and f[k] > F[0][k] else [down] if f[k] <= .95*F[0][k] and f[k] < F[0][k] else [])]; assert q['apart'] == '，'.join(want), (q['apart'], want)
            assert sum(x for x, _ in q['out']) == sum(x for x, _ in q['into']) and all([m['k'] for m in v['mix']] == sorted(m['k'] for m in v['mix']) for v in P['rows'])
        E.CLOSE, old = -1., E.CLOSE
        try: assert E.similar(t, s.MX) == [t.recommend()]      # the best one stays, however far
        finally: E.CLOSE = old
    print('最靠近的組合：距離、門檻、差別的字都對')
if __name__ == '__main__':
    for part in (numbers, smallest, talk, near): part()
    print('全部通過')
