"""The words of the pages: a plain sentence, the same thing in the client's own months of living, and the amounts in small print. Every threshold is here. No AI.
All amounts on a page are in today's money: the money of a later year divided by how much prices have risen until then."""
import re
import numpy as np
import engine as E, session as S, words as T, cards as K
FEEL = ((.02, '路很平，走得慢'), (.055, '有一點起伏，慢慢往前'), (.095, '會顛，走得比較快'), (9., '很顛，也可能走最遠'))      # by how much a bad year (1 in 10) takes away
CLEAR = .5; STEP = dict(end=.10, bad=.10, fall=.02, pay=.01)      # one clear step: a tenth of the money, 2 points in a bad year, 1 point of yield. Less than half a step is "about the same"
MONTHS = 18                                                      # below this in months, above it in years
TITLE = {('end', 'fall'): ('走得快，路比較顛', '走得慢，路比較平'), ('end', 'pay'): ('留著，長得比較多', '每年多領一點錢'), ('end', 'bad'): ('平常時候，剩得多', '運氣差時，剩得多'), ('bad', 'fall'): ('運氣差時，剩得多', '壞的一年，跌得少'), ('bad', 'pay'): ('運氣差時，剩得多', '每年多領一點錢'), ('fall', 'pay'): ('壞的一年，跌得少', '每年多領一點錢')}
NAMES = ['加拿大股', '全球股', '債券', '現金', '配息股', '低波動股']; JOB = ['本地的公司，不用擔心匯率。', '靠全世界的公司長大。', '股票跌的時候，通常比較穩。', '急用時馬上拿得到。', '用一部分上漲的機會，換多一點配息。', '還是股票，但通常跌得比一般股票少。']
def feel(bad): return next(t for v, t in FEEL if bad < v)
def big(v): return T.short(float(f'{v:.3g}')) if v >= 1e3 else f'{round(v, -1):.0f} 元'
def life(v, living):
    """An amount as so much of today's living costs. living: a month, without rent and events. None = there is nothing to measure with."""
    if living < 100: return None
    m = abs(v)/living; return '幾乎沒有' if m < .05 else '不到 1 個月的生活費' if m < 1 else f'約 {m:.0f} 個月的生活費' if m < MONTHS else f'約 {m/12:.0f} 年的生活費'
def look(s):
    """The year every card looks at: when the pay stops, else 30 years from now, at most the end."""
    Y = s.e['years']; stop = max((i['end'] for i in s.e['ins'] if i.get('pay') and i['end'] < Y), default=0); return stop or min(30, Y)
def when(s, y): return f'{s.c["age"]+y} 歲' if s.c.get('age') else f'第 {y} 年底'
def aged(s, text):
    """第 10 年 -> 第 10 年（42 歲）, and the names of the client's own sums."""
    text = re.sub(r'第 (\d+) 到 (\d+) 年', lambda m: f'{s.c["age"]+int(m[1])-1} 到 {s.c["age"]+int(m[2])} 歲', text) if s.c.get('age') else text
    text = re.sub(r'第 (\d+) 年底?', lambda m: f'第 {m[1]} 年（{s.c["age"]+int(m[1])} 歲）', text) if s.c.get('age') else text; return re.sub(r'\{(\d+)\}', lambda m: s.c['names'][int(m[1])] if int(m[1]) < len(s.c.get('names') or []) else '那筆錢', text)
def real(s, v, y): return float(v)/(1+s.c.get('grow', 0.))**y
def nums(s, left, f):
    """The numbers of one portfolio. left: rows bad luck, usual (, good luck), one column a year from the end of year 1. f: its row of the table. fall and pay: of the usual money in that year."""
    y = look(s); low, mid = (real(s, left[k][y-1], y) for k in (0, 1)); bad = float(max(-f[9], 0)); return dict(end=mid, bad=low, fall=mid*bad, pay=mid*float(f[4]), part=bad, share=float(f[4]), then=[float(left[1][y-1]), float(left[0][y-1])])
def fan(s, left):
    """The three lines of the picture, today first, in today's money."""
    m = s.e['money']; return [[round(m)]+[round(real(s, v, i+1)) for i, v in enumerate(l)] for l in left]
def lines(s, row): t = s.story(int(row)); return [t['left'][0], t['left'][1], t['high']]
def words(s, n):
    """One portfolio in three layers."""
    L = s.c['living']; w = when(s, look(s)); lost = life(n['fall'], L); got = life(n['pay'], L); return dict(feel=feel(n['part']), end=big(n['end']), low=big(n['bad']), when=w, fall=big(n['fall']), fall_life=lost, pay=big(n['pay']), pay_life=got,
        small=f'{w}一般 {big(n["end"])}，運氣差 {big(n["bad"])}。壞年跌 {big(n["fall"])}，一年配息和利息 {big(n["pay"])}。', then=f'{w}那年，帳戶上實際看到的數字：一般 {big(n["then"][0])}，運氣差 {big(n["then"][1])}。')
def base(s):
    L = s.c['living']; return f'都是今天的錢，看 {when(s, look(s))}的時候。'+(f'1 個月生活費算 {L:,.0f} 元，不含房租和大事。' if L >= 100 else '')
def pair(s, x, y):
    """Two rows next to each other: one good thing and one cost each, the same number in the same words on both sides. What differs by less than half a step is never told as a difference."""
    A, B = (nums(s, lines(s, r), s.F[int(r)]) for r in (x, y)); L = s.c['living']; w = when(s, look(s)); d = {k: A[k]-B[k] for k in STEP}; top = {k: max(A[k], B[k], 1.) for k in STEP}
    u = dict(end=d['end']/top['end']/STEP['end'], bad=d['bad']/top['bad']/STEP['bad'], fall=(B['part']-A['part'])/STEP['fall'], pay=(A['share']-B['share'])/STEP['pay'])      # above 0: x is better
    if u['fall']*d['fall'] > 0: u['fall'] = 0.                    # the part and the money point different ways: not a clear difference
    if u['pay']*d['pay'] < 0: u['pay'] = 0.
    say = dict(end=(f'{w}多', f'{w}少'), bad=(f'運氣差，{w}多', f'運氣差，{w}少'), fall=('壞的一年少跌', '壞的一年多跌'), pay=('每年多領', '每年少領')); amount = lambda k: life(d[k], L) or '約 '+big(abs(d[k]))
    up, down = max(u, key=u.get), min(u, key=u.get); up = up if u[up] >= CLEAR else None; down = down if u[down] <= -CLEAR else None; rest = '其他的，兩邊差不多'
    if up and down:
        t = TITLE.get((up, down)) or TITLE[down, up][::-1]
    else: t = ('這兩個很接近',)*2 if not up and not down else (T1 := {'end': '長得比較多', 'bad': '運氣差時，剩得多', 'fall': '壞的一年，跌得少', 'pay': '每年多領一點錢'}[up or down], '其他的差不多')[::1 if up else -1]
    plus = lambda k, i: say[k][i]+amount(k) if k else rest; out = []
    for r, n, title, good, cost, kind in ((x, A, t[0], plus(up, 0), plus(down, 1), up), (y, B, t[1], plus(down, 0), plus(up, 1), down)): out.append(dict(title=title, good=good, cost=cost, kind=kind, fan=fan(s, lines(s, r)), **{k: v for k, v in words(s, n).items() if k in ('small', 'then', 'feel')}))
    got = lambda k: big(abs(d[k])) if k else None
    return dict(sides=out, same=not up and not down, kinds=[up, down], amounts=[got(up), got(down)], raw=[abs(d[up]) if up else None, abs(d[down]) if down else None], base=base(s), look=look(s))
def own(s, row): n = nums(s, lines(s, row), s.F[int(row)]); return dict(words(s, n), fan=fan(s, lines(s, row)))
def board(s, b):
    """The picture to pick on, in words. b: what film.board worked out."""
    return dict(size=b['size'], at=b['at'], look=look(s), base=base(s), rows=[dict(w=r['w'], fan=fan(s, [l[1:] for l in r['lines']]), **words(s, nums(s, [l[1:] for l in r['lines']], f))) for r, f in zip(b['rows'], s.F[s.ok[np.unique(s.board())]])])
def dots(ok):
    """66 groups, as many full ones as the share that suits: the groups with the most of them. At least one when any suits."""
    p = np.array([g.mean() for g in np.array_split(ok, 66)]); n = max(int(round(ok.mean()*66)), int(ok.any())); full = set(np.argsort(-p, kind='stable')[:n]); return [int(i in full) for i in range(66)]
def fit(s):
    """How many portfolios suit. dots: all of them from calm to bold, 66 groups, 1 = most of the group suits."""
    may = np.flatnonzero(E.allowed(s.MX, s.e)); order = may[np.argsort(s.F[may, 8], kind='stable')]; ok = np.isin(order, s.ok); best = float(np.floor(E.surest(s.F[may]).max()*100+1e-6))
    must = bool(E._items(s.e)[0]['line'].any()); wish = sorted({s.c['names'][j] for j, n in enumerate(s.c['needs']) if not n['must'] and j < len(s.c['names'])}); return dict(count=int(ok.sum()), total=len(may), dots=dots(ok), best=int(best), sure=round(s.e['sure']*100), must=must, wish=wish, fixes=[aged(s, f['text']) for f in s.fixes()][:3] if s.zone > 1 and s.gap is not None else [])
def told(s):
    """The real choices of the comparisons: (kind taken, kind given up, the words on the card). A tie is left out."""
    out = []
    for q in s.log:
        if q['y'] == 5: continue
        p = pair(s, q['a'], q['b']); k = 0 if q['y'] in (0, 1, 4) else 1
        if not p['same']: a, b = p['sides'][k], p['sides'][1-k]; out.append(dict(took=a['kind'], gave=b['kind'], good=a['good'], cost=a['cost'], got=p['amounts'][k], lost=p['amounts'][1-k], a=p['raw'][k], b=p['raw'][1-k], n=q['n'], turned=bool(q.get('turned'))))
    return out
def why(s):
    """Card 1. Only what was really chosen."""
    c = told(s); road = [t for t in c if {t['took'], t['gave']} & {'fall', 'bad'} and 'end' in (t['took'], t['gave'])]; n = len(road); flat = sum(t['took'] != 'end' for t in road); last = (road or c or [None])[-1]
    last = last if last and last['took'] and last['gave'] else None; swap = last and dict(gave=last['cost'], gave_money=last['lost'], got=last['good'], got_money=last['got'])
    if s.stay or s.took is not None:      # what this change itself costs and gives, against the one the answers led to
        t = '這是你自己換的組合。'; p = pair(s, s.ok[s.shown()], s.ok[s.t.recommend()]); a = p['sides'][0]; k = p['kinds']; swap = dict(gave=a['cost'], gave_money=p['amounts'][1], got=a['good'], got_money=p['amounts'][0]) if all(k) else None
    elif not c: t = '兩邊對你來說都差不多。' if s.log else '你沒有比，所以照你的情況選。'
    elif not n: t = '比較的時候，你在意的是領錢。' if sum(q['took'] == 'pay' for q in c)*2 > len(c) else '你有時選這邊，有時選那邊。'
    elif n == 1: t = f'你選了比較{"平" if flat else "快"}的路。'
    elif flat in (0, n): t = f'{n} 次，你每次都選比較{"平" if flat else "快"}的路。'
    else: t = f'{n} 次裡有 {flat} 次，你選了比較平的路。' if flat*2 > n else f'{n} 次裡有 {n-flat} 次，你選了比較快的路。' if flat*2 < n else '你有時要穩，有時要快。'
    return dict(title=t, swap=swap, text='所以照你一開始挑的位置，不替你猜。' if s.mine is not None else '所以照你的情況，選整體比較好的那個。')
def parts(s, row, mine):
    """What is in the portfolio, and what happens when one part is taken away and shared among the others."""
    w = s.MX[row]; have = [int(k) for k in np.argsort(-w, kind='stable') if w[k] > 1e-9]; gone = {}
    if len(have) > 1:
        W = np.array([np.where(np.arange(6) == k, 0, w)/(1-w[k]) for k in have]); R = S.futures(s.e['years']); y = when(s, look(s))
        for k, v, f in zip(have, W, E.simulate(R, W, s.e)):
            n = nums(s, E.story(R, v, s.e)['left'], f); d, q = n['end']-mine['end'], n['fall']-mine['fall']; gone[k] = '拿掉它，分給其他幾樣：'+(f'{y}一般{"多" if d > 0 else "少"} {big(abs(d))}' if abs(d) > .02*max(mine['end'], 1) else f'{y}一般差不多')+'，'+(f'壞年{"多" if q > 0 else "少"}跌 {big(abs(q))}' if abs(n['part']-mine['part']) > .005 else '壞年差不多')+'。'
    return [dict(k=k, name=NAMES[k], share=round(float(w[k])*100), job=JOB[k], gone=gone.get(k)) for k in have]
def dip(s, row):
    """The last question: one real stretch of the simulated futures, from the old top down to the lowest point and back. Every number on the picture is that stretch's own. None = this portfolio hardly falls."""
    v = float(s.F[row, 7]); m = float(s.e['money'])
    if v < .03: return None
    R = S.futures(35); back = E.recovery(R, s.MX[row], .98*v); path = E.rehearsal(R, s.MX[row], v, back)
    if path is None: return None
    low = int(np.argmin(path)); part = 1-path[low]; lost = m*part; years = lambda n: f'{n/12:.0f} 年' if n >= 114 else f'{n/12:.1f} 年' if n >= 12 else f'{max(n, 1)} 個月'
    return dict(path=[round(p, 4) for p in path], low=low, top=big(m), left=big(m*path[low]), part=round(part*100), lost=big(lost), life=life(lost, s.c['living']), whole=years(len(path)-1), up=years(len(path)-1-low), usual=None if back is None else f'{back:.1f}',
                often='20 次有 1 次會跌這麼深，哪一年都可能。' if abs(part-v) < .02 else f'20 次有 1 次會跌 {v*100:.0f}% 左右，哪一年都可能。')
def hundred(chance, base):
    """A chance as so many of 100, next to the number on top of the same card. One or two futures of 2,000 are no difference, so then both say the same."""
    k = int(chance*100+1e-6); k = base if 0 <= k-base <= 1 else k; return '100 種裡全部都夠' if k == 100 else f'100 種裡有 {k} 種' if k else '100 種裡不到 1 種'
def ending(s, made):
    """The seven cards. made: what cards.make worked out."""
    j = s.shown(); row = int(s.ok[j]); me = own(s, row); R = S.futures(s.e['years']); W = np.array([b['weights'] for b in made['others']['bars']]); F = E.simulate(R, W, s.e); y = look(s); mine = nums(s, lines(s, row), s.F[row]); bars = []
    for b, w, f in zip(made['others']['bars'], W, F):
        n = nums(s, E.story(R, w, s.e)['left'], f); q = words(s, n); you = b['name'] == '你的'; off = lambda k, step: (n[k]-mine[k])/max(mine[k], n[k], 1) if step == 0 else n[k]
        text = f'{q["feel"]}。' if you else ('一般會多一些' if off('end', 0) > .05 else '一般會少一些' if off('end', 0) < -.05 else '一般差不多')+'，'+('壞年也跌得多' if n['part']-mine['part'] > .01 else '壞年跌得少' if n['part']-mine['part'] < -.01 else '壞年也差不多')+'。'
        bars.append(dict(name=b['name'], end=n['end'], text=text, small=q['small'], life='壞年幾乎不跌。' if n['part'] < .003 else f'壞年跌{q["fall_life"]}。' if q['fall_life'] else '', warn=None if b['safe'] else '一定要付的錢，這個不夠穩。', change=b.get('change')))
    soft = K.others(s, j)['calm'] if not s.kept and s.took is None else None; dreams = [dict(name=s.c['names'][d['at']] if d['at'] < len(s.c['names']) else '那筆錢', when=when(s, d['year']), chance=hundred(d['chance'], made['living']['ok']) if made['living']['kind'] == 'pay' else d['both'], note='買了就不用再付房租，所以機會比不買高。' if made['living']['kind'] == 'pay' and int(d['chance']*100+1e-6) > made['living']['ok']+1 and s.c['needs'][d['at']].get('stops') else None, ways=[aged(s, w) for w in d.get('ways') or []][:2]) for d in s.dreams(s.MX[row], True)]
    live = {**made['living'], 'title': aged(s, made['living']['title']), 'lines': [aged(s, t) for t in made['living']['lines']]}
    return dict(why=why(s), mix=parts(s, row, mine), me=me, base=base(s), look=y, bad=made['bad'], dip=dip(s, row), living=live, worst=made['worst'] and aged(s, made['worst']['text']), dreams=dreams, bars=bars, calm=None if soft is None else pair(s, int(s.ok[soft]), row), mine=bool(s.mine is not None and not s.stay and s.took is None and not s.alike(s.mine, s.t.recommend())), stay=bool(s.stay), kept=bool(s.kept), calmer=bool(s.shaky))
