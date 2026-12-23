"""What the taps really taught, in plain words. Read off the possible people that are still likely (the same ones that decide the recommendation): how much they mind swings, and how much they like dividends.
Each is told as a place from 0 to 1 among the people thought possible at the very start, so .5 = no idea yet. Fixed sentences, no AI. Nothing clear = nothing is said."""
import numpy as np
SWING, PAY = 1, 2                                                # columns of the tastes
MOVED, SURER, CLEAR = .06, .92, .70                              # moved this far = a change; the spread shrank to this part = surer; this likely on one side = clear
SAW = {SWING: 1.25, PAY: .01}                                    # the two sides differ enough in it for the client to have seen it: times the swings, points of dividend
LEVEL = {(SWING, 1): '比較想要路上平穩', (SWING, 0): '比較能接受上上下下', (PAY, 1): '想多領一點配息', (PAY, 0): '沒有很在意配息'}
NEW = {(SWING, 1): '你好像比較想要路上平穩，成長少一點也沒關係。', (SWING, 0): '你好像比較能接受上上下下，換多一點成長。', (PAY, 1): '你好像比較想多領一點配息。', (PAY, 0): '你好像沒有很在意配息。'}
MORE = {(SWING, 1): '你比我原本想的更想要路上平穩。', (SWING, 0): '你比我原本想的更能接受上上下下。', (PAY, 1): '你比我原本想的更想要配息。', (PAY, 0): '你沒有我原本想的那麼在意配息。'}
LEVEL.update({(SWING, 2): '可以接受一點起伏，但不要太多', (PAY, 2): '覺得有一點配息就好'})      # 2 = known well, and in the middle
def places(t, k):
    v = t.tastes[:, k]; u = np.sort(v); return (np.searchsorted(u, v, 'left')+np.searchsorted(u, v, 'right'))/2/len(v)
def belief(t, lp, k):
    """(middle place, spread, chance of being on the upper side)."""
    p = np.exp(lp-lp.max()); p /= p.sum(); u = places(t, k); m = float(p @ u); return m, float((p @ (u-m)**2)**.5), float(p @ (u > .5))
def seen(s, q, k):
    a, b = s.F[q['a']], s.F[q['b']]; return abs(a[4]-b[4]) >= SAW[PAY] if k == PAY else max(a[8], b[8]) >= SAW[SWING]*max(min(a[8], b[8]), 1e-4)
def asked(s, k): return any(seen(s, q, k) for q in s.log)
def side(m, d, up):
    """1 = the upper side, 0 = the lower, 2 = well known and in the middle, None = not clear yet."""
    if d <= .12 and abs(m-.5) < .2: return 2
    return (1 if up >= CLEAR else 0 if up <= 1-CLEAR else None) if abs(m-.5) >= .14 else None
def last(s):
    """One line on what the last answer taught, or None. The same line is not said twice in a row."""
    n = len(s.log); new = line(s, n); return None if not new or n > 1 and new == line(s, n-1) else new
def line(s, n):
    if not n: return None
    lps = {len(b['log']): b['lp'] for b in s.before}; q = s.log[n-1]; was = lps.get(n-1); now_ = s.t.lp if n == len(s.log) else lps.get(n)
    if was is None or now_ is None: return None
    got = []; tie = q['y'] == 5; a, b = s.F[q['a']], s.F[q['b']]; new = q['y'] in (0, 1, 4)
    for k in (SWING, PAY):
        if not seen(s, q, k): continue
        m0, d0, _ = belief(s.t, was, k); m1, d1, up = belief(s.t, now_, k); way = int(m1 > m0)
        chose = int((a[8] < b[8]) == new) if k == SWING else int((a[4] > b[4]) == new)      # the side taken: calmer, or more dividend
        got.append(dict(k=k, by=abs(m1-m0), way=way, now=side(m1, d1, up), surer=d1 <= SURER*d0, fits=tie or way == chose, chose=chose))
    if not got: return None
    g = max(got, key=lambda g: g['by']); k = g['k']
    if g['by'] >= MOVED and g['fits']: return ('你說差不多，' if tie else '從上一題看，')+(NEW if g['now'] == g['way'] else MORE)[k, g['way']]
    for g in got:
        if g['surer'] and g['now'] is not None and (tie or g['now'] in (2, g['chose'])):      # never "surer" of the side that was just turned down
            return f'這題讓我更確定：你{LEVEL[g["k"], g["now"]]}。'
    return '你說差不多，這題沒有改變我對你的了解。' if tie else None
def end(s):
    """What the client cares about, for the first card at the end. None = nothing was answered."""
    if not s.log: return None
    out = []
    for k, name in ((SWING, '起伏'), (PAY, '配息')):
        if not asked(s, k): out.append(dict(name=name, text='這次沒有問到，所以我不猜。', sure=None, side=None)); continue
        m, d, up = belief(s.t, s.t.lp, k); w = side(m, d, up); p = max(up, 1-up)
        out.append(dict(name=name, text='問過了，但還看不出來。' if w is None else f'你{LEVEL[k, w]}。', sure=None if w in (None, 2) else f'大約 {min(int(p*10+1e-9), 9)} 成把握', side=w))
    first = next((o for o in out if o['side'] is not None), None)
    return dict(title=first['text'] if first else '你沒有特別偏哪一邊。', parts=out)

# ---------- the page after the last comparison: the trade this client made, and the choices that show it
TASTE = {(1, 1): '你願意少賺一點，換少跌一點，也換每年多領一點。', (1, None): '你願意少賺一點，換少跌一點。', (0, 1): '你願意多跌一點，換多賺一點，也想每年多領一點。', (0, None): '你願意多跌一點，換多賺一點。', (2, 1): '你可以跌一點，但不要太多，也想每年多領一點。', (2, None): '你可以跌一點，但不要太多。', (None, 1): '你願意以後少一點，換每年多領一點。', (None, None): '你沒有特別偏哪一邊。'}
SHOWS = {('fall', 'end'): '每少跌 1 元，要少賺約 {} 元，你還是選少跌。', ('end', 'fall'): '每多跌 1 元，能多賺約 {} 元，你選了多賺。', ('pay', 'end'): '每年多領 1 元，以後要少約 {} 元，你還是選多領。', ('end', 'pay'): '每年少領 1 元，以後能多約 {} 元，你選了以後多。', ('fall', 'pay'): '少跌和多領只能選一個，這次你選少跌。', ('pay', 'fall'): '少跌和多領只能選一個，這次你選多領。'}
def said(kind, money, w):
    """One side of a choice, as what it would have given."""
    return {'end': f'{w}多 {money}', 'bad': f'運氣差時，{w}多 {money}', 'fall': f'壞的一年少跌 {money}', 'pay': f'每年多領 {money}'}[kind]
def who(s):
    """title: the trade in one sentence. rows: at most three real choices that show it best, one the other way when there is one. unsure: what is still not known. all: every real choice, for the adviser."""
    import say
    n = len(s.log); same = sum(q['y'] == 5 for q in s.log); L = {}
    for k in (SWING, PAY): L[k] = side(*belief(s.t, s.t.lp, k)) if n > same and asked(s, k) else None      # always "about the same" = nothing was said, also when the first pick leans somewhere
    title = '你沒有比，所以照你的情況選。' if not n else TASTE[L[SWING], 1 if L[PAY] == 1 else None]; w = say.when(s, say.look(s)); C = [dict(t, price=(t['b']/t['a'] if t['took'] in ('fall', 'pay') else t['a']/t['b']) if t['gave'] and t['took'] and t['a'] and t['b'] else None) for t in say.told(s)]; real = [t for t in C if t['gave'] and t['took']]
    calm = [t for t in real if t['took'] in ('fall', 'bad') and t['gave'] == 'end']; bold = [t for t in real if t['took'] == 'end' and t['gave'] in ('fall', 'bad')]; more = [t for t in real if t['took'] == 'pay' and t['gave'] == 'end']; less = [t for t in real if t['took'] == 'end' and t['gave'] == 'pay']
    top = lambda T: max(T, key=lambda t: t['price'], default=None); low = lambda T: min(T, key=lambda t: t['price'], default=None)      # the dearest price that was paid, the smallest gain that was enough
    order = [low(bold), top(calm)] if L[SWING] == 0 else [top(calm), low(bold)]; order += [top(more) if L[PAY] == 1 else None, low(less) if L[PAY] == 1 else None]
    if L[PAY] == 1 and L[SWING] is None: order = order[2:]+order[:2]
    pick = []; backs = sorted(calm if L[SWING] == 1 else bold if L[SWING] == 0 else [], key=lambda t: -t['price'] if L[SWING] == 1 else t['price'])      # what is left is filled with choices that go with the title first
    for t in order+backs+sorted(real, key=lambda t: t['n']):
        if t is not None and t not in pick and len(pick) < 3: pick.append(t)
    def row(t):
        p = t['price']; k = (t['took'].replace('bad', 'fall'), t['gave'].replace('bad', 'fall')); num_ = None if p is None else f'{p:.0f}' if p >= 10 else f'{p:.1f}'
        note = '' if 'bad' in (t['took'], t['gave']) or k not in SHOWS or '{}' in SHOWS[k] and p < .1 else SHOWS[k].format(num_)
        return dict(n=t['n'], gave=said(t['gave'], t['lost'], w), got=said(t['took'], t['got'], w), note=note+('這題你看過提醒以後才改選。' if t['turned'] else ''), turned=t['turned'])
    unsure = []
    if n and same == n: unsure.append('每一題你都說差不多，所以照你一開始挑的位置。' if s.mine is not None else '每一題你都說差不多，所以選整體比較好的那個。')
    elif n:
        for k, name, a, b, one, two in ((SWING, '起伏', calm, bold, '選少跌', '選多賺'), (PAY, '配息', more, less, '選多領', '選以後多')):
            if L[k] is not None: continue
            unsure.append(f'{name}這次沒有問到，所以我不猜。' if not asked(s, k) else f'{name}還不清楚：{len(a)} 次{one}，{len(b)} 次{two}，所以我不猜。' if a and b else f'{name}還看不出來，所以我不猜。')
    return dict(title=title, count=n, rows=[row(t) for t in pick], unsure=unsure[:2], all=[row(t) for t in real], same=same)
