"""The part after the comparisons: the weakest spot of the portfolio, when things go wrong, and which one change helps most. All numbers come from the same 2,000 futures. No AI."""
import numpy as np
import engine as E, session as S, say, spans
HOME = .60; TIGHT = .93; CALM = .30; WIDE = .99; PAYS = .03; LOST = .05      # this much in US stocks is a lot (about their share of the world's stock market); only just safe; hardly any stocks; very safe; a high yield; growth given up for it
SPEND = 200; LATER = 2; HELPS = 1.                               # the changes that are tried, and the points of chance that count as a real help
def trouble(s, row):
    """When what must be paid first can not be paid. part: of all futures. None = nothing must be paid."""
    if not E._items(s.e)[0]['line'].any(): return None
    y = E.fates(S.futures(s.e['years']), s.MX[row], s.e)[1]; bad = y[y > 0]; age = s.c.get('age') or 0; n = len(y); out = dict(part=len(bad)/n, count=len(bad), all=n, start=age)
    if len(bad): out.update(first=int(bad.min())+age, **window(bad, age))
    return out
def window(bad, age):
    """The ten years in which it goes wrong most often, and how much of all the bad futures that is."""
    y = np.arange(1, bad.max()+1); n = np.array([((bad >= v) & (bad < v+10)).sum() for v in y]); a = int(y[n.argmax()]); some = bad[(bad >= a) & (bad < a+10)]; return dict(low=int(some.min())+age, high=int(some.max())+age, share=float(n.max()/len(bad)), usual=int(np.median(some))+age)
def aged(s, y): return f'{y} 歲' if s.c.get('age') else f'第 {y} 年'
def event(s, y):
    """The big thing that must be paid at that age, if it is one."""
    c = s.c; names = c.get('names') or []; return next((names[j] for j, n in enumerate(c['needs']) if n['must'] and n['year']+(c.get('age') or 0) == y and j < len(names)), None)
def missed(part): return int(np.ceil(part*100-1e-9))              # 100 minus the times that are enough, which are rounded down: the two always add up
def times(part): k = missed(part); return f'約 {k} 種' if k else '0 種'
def changes(s):
    """One thing changed at a time, the same portfolio: [(words, client)]. Only what this client has."""
    c = s.c; Y = c['years']; out = []; stop = next((i['end'] for i in c['ins'] if i.get('pay') and i['end'] < Y), None)
    def turn(ch):
        try: return E.without_goals(S.turn(c, ch))
        except S.Bad: return None
    j = next((j for j, o in enumerate(c['outs']) if o['start'] == 0 and not o.get('extra') and o['monthly'] > 2*SPEND), None)
    if j is not None:
        d = E.without_goals(c); d = {**d, 'outs': [{**o, 'monthly': o['monthly']-SPEND} if o['start'] < Y and not o.get('extra') and o['monthly'] > SPEND else o for o in d['outs']]}; out.append((f'從現在到 {aged(s, Y+(c.get("age") or 0))}，每月少花 {SPEND} 元', d))
    if stop and stop+LATER < Y:
        ch = [dict(key=f'{S.ONE[k]}{j}_{w}', value=n[w]+LATER+(w == 'start')) for k in ('ins', 'outs') for j, n in enumerate(c[k]) for w in ('end', 'start') if n[w] == stop and not n.get('extra')]
        d = many(c, ch); out.append((f'晚 {LATER} 年退休', d)) if d else None
    for j, n in enumerate(c['needs']):
        if not n['must'] or n['year']+LATER >= Y: continue
        name = c['names'][j] if j < len(c.get('names') or []) else '大筆支出'; ch = [dict(key=f'need{j}_year', value=n['year']+LATER)]
        for i, o in enumerate(c['outs']):                         # the loan starts later too, and what stops then goes on until it
            if o.get('extra') and o.get('kind') == name: ch += [dict(key=f'out{i}_end', value=min(o['end']+LATER, Y)), dict(key=f'out{i}_start', value=o['start']+LATER+1)]
            elif o.get('extra') and o['end'] == n['year']: ch.append(dict(key=f'out{i}_end', value=o['end']+LATER))
        d = many(c, ch); out.append((f'{name}晚 {LATER} 年', d)) if d else None
    return out
def many(c, ch):
    """More than four changes at once are not taken by turn, so in turns; ends before starts, or a line would be empty for a moment."""
    try:
        for d in sorted(ch, key=lambda d: d['key'].endswith('start')): c = S.turn(c, [d])
        return E.without_goals(c)
    except S.Bad: return None
def best(s, row, was):
    """The one change that helps most."""
    if was is None: return None
    R = S.futures(s.e['years']); got = []
    for t, c in changes(s): y = E.fates(R, s.MX[row], c)[1]; got.append(dict(text=t, part=float((y > 0).mean())))
    tried = sorted(got, key=lambda g: g['part'])
    if not tried: return None
    top = tried[0]; help_ = 100*(was['part']-top['part']); a, b = times(was['part']), times(top['part'])
    if help_ < HELPS: t = '你已經很夠，改這些差別不大。' if was['part'] < .02 else '這幾件事，單獨改一件幫助都不大。'; more = f'試過{"、".join(g["text"] for g in got)}。'+('最多的一件也只差不到 1 種。' if was['part'] else '')
    else: t = f'最有用的一件：{top["text"]}。'; more = f'100 種市場裡付不出來的，會從{a}變成{b}。'+(f'也試過{"、".join(g["text"] for g in got if g is not top)}，沒有這麼有用。' if len(got) > 1 else '')
    return dict(title=t, more=more, tried=[dict(g, says=times(g['part'])) for g in got], helps=help_ >= HELPS)
def weakest(s, row, tr):
    """The most serious of a few fixed kinds, each measured against its own limit (1 = just there). facts: all the AI gets to say about it."""
    F = s.F; f = F[row]; w = s.MX[row]; L = say.look(s); when = say.when(s, L); sure = float(E.surest(f)); got = []; stocks = float(w[[0, 1, 4, 5]].sum()); good = s.ok; end = lambda r: say.nums(s, say.lines(s, r), F[r])
    for name, p in (('美國', float(w[0]+.5*w[4])),):               # half of the high-dividend stocks are American
        if p >= HOME-1e-9:
            m = say.big(p*s.e['money']); note = '，高股息股算一半' if w[4] > 1e-9 else ''; got.append((p/HOME, dict(kind='place', title=f'有 {p*100:.0f}% 放在{name}的股票{note}。', text=f'現在大約是 {m}。{name}的股市不好的時候，這一塊會一起跌。', facts={'弱點': '太集中在一個地方', '放在'+name+'股票的比例': f'{p*100:.0f}%', '現在大約是': m, '意思': f'{name}的股市不好時，這一塊會一起跌'})))
    must = tr is not None; e = end(row)
    if must and sure < TIGHT and f[9] < -.08:
        got.append((1+(TIGHT-sure)/(TIGHT-s.e['sure']+1e-9), dict(kind='tight', title='路比較顛，錢也只是剛好夠。', text=f'一定要付的錢，100 種市場裡有 {int(sure*100+1e-6)} 種付得出來，標準是 {s.e["sure"]*100:.0f} 種。壞的一年，{say.big(s.e["money"])}會剩 {say.big(s.e["money"]*(1+f[9]))}。', facts={'弱點': '選的配置起伏大，但是錢只是剛好夠', '一定要付的錢，100 種市場裡付得出來': f'{int(sure*100+1e-6)} 種', '標準': f'{s.e["sure"]*100:.0f} 種', '壞的一年，10 萬會剩': f'{10*(1+f[9]):.1f} 萬'})))
    if (not must or sure >= WIDE) and stocks <= CALM+1e-9:
        j = [r for r in good if F[r, 8] >= 1.25*f[8] and (not must or E.surest(F[r]) >= WIDE-.01)]
        if j:
            r = int(max(j, key=lambda r: F[r, 0]*(F[r, 8] <= .10)-9*(F[r, 8] > .10))); o = end(r); more = o['end']/max(e['end'], 1.)
            if more >= 1.3: got.append((more/1.3, dict(kind='slow', title='錢很夠，但是走得很慢。', text=f'{when}一般會有 {say.big(e["end"])}。同樣夠安全、起伏大一點的配置，一般會有 {say.big(o["end"])}。', facts={'弱點': '錢很充裕，但是選得很穩，長得慢', f'{when}一般會有': say.big(e['end']), '同樣夠安全、起伏大一點的配置，一般會有': say.big(o['end'])})))
    if f[4] >= PAYS:
        j = [r for r in good if F[r, 8] <= 1.05*f[8] and F[r, 4] <= f[4]-.01]
        if j:
            r = int(max(j, key=lambda r: F[r, 0])); o = end(r); lost = 1-e['end']/max(o['end'], 1.)
            if lost >= LOST: got.append((min(lost/LOST/2, 2.), dict(kind='pay', title='多領的配息，是用以後的成長換的。', text=f'配息和利息一年 {f[4]*100:.1f}%。{when}一般會有 {say.big(e["end"])}，起伏差不多但配息少一點的，會有 {say.big(o["end"])}。', facts={'弱點': '配息多，但長得比較少', '每年配息和利息': f'{f[4]*100:.1f}%', f'{when}一般會有': say.big(e['end']), '起伏差不多、配息少一點的配置會有': say.big(o['end'])})))
    if must and tr['count']:
        got.append((max(tr['part']/.05, 9.*(tr['part'] >= .01)), dict(kind='age', title=f'如果會不夠，多半是 {aged(s, tr["usual"])}{event(s, tr["usual"])+"的時候" if event(s, tr["usual"]) else "前後"}。' if tr['share'] > .5 else '有些未來裡，錢會不夠。', text=f'100 種市場裡{times(tr["part"])}，一定要付的錢會付不出來，最早是 {aged(s, tr["first"])}。', facts={'弱點': '老了以後錢可能不夠', '100 種市場裡付不出一定要付的錢': times(tr['part']), '最早的年紀': aged(s, tr['first']), '最常見的年紀': aged(s, tr['usual'])})))
    b = 10*(1+min(float(f[9]), 0)); got.append((.0, dict(kind='fall', title='最大的弱點，是壞的那一年。' if b < 9.95 else '沒有明顯的弱點，但是長得慢。', text=f'10 年裡大約 1 次，{say.big(s.e["money"])}會剩 {say.big(s.e["money"]*b/10)}。' if b < 9.95 else f'{when}一般會有 {say.big(e["end"])}。', facts={'弱點': '壞的一年會跌' if b < 9.95 else '幾乎不跌，但長得慢', '10 年裡大約 1 次，10 萬會剩': f'{b:.1f} 萬', f'{when}一般會有': say.big(e['end'])})))
    got.sort(key=lambda g: -g[0]); return dict(got[0][1], all=[(g['kind'], round(v, 2)) for v, g in got], others=[dict(title=g['title'], text=g['text']) for v, g in got[1:] if v >= .4])
def lives(s, row, whole):
    """The 2,000 futures for the picture at the end: every shade, the goals counted too, and the stretch to open on. three and end: the amounts at the key age and at the end with only what must be paid, as in the reports."""
    c = s.c; L = say.look(s); line = say.fan(s, say.lines(s, row)); v, = spans.views(s, (row,), whole); full = spans.Side(s, row, E.without_goals(whole)) if whole else spans.Side(s, row)
    return dict(at=v['at'], fan=spans.fan(v, True), low=spans.bottom(s, np.percentile(full.v, 10, axis=0)), when=say.when(s, L), three=[say.big(l[L]) for l in line], end=[say.big(l[-1]) for l in line], last=say.when(s, c['years']), **spans.marks(s))
def tightest(s, whole, tr):
    """The years the picture opens on: where it goes wrong most often, else around the big sum after which the least is left, else to retirement."""
    Y = s.e['years']; age = s.c.get('age') or 0; y, name, _ = spans.middle(s, whole)
    if tr and tr['count'] and tr['part'] >= .01: a, b = tr['low']-age-4, tr['high']-age+4
    elif name: a, b = y-4, y+8
    else: a, b = 0, spans.stop(s) or Y
    a, b = max(a, 0), min(b, Y); return [a, b] if b-a >= 5 else [max(b-5, 0), min(max(b-5, 0)+5, Y)]
def make(s, row, whole=None): tr = trouble(s, row); return dict(trouble=tr and dict(tr, k=missed(tr['part']), says=times(tr['part']), **({'usual_says': aged(s, tr['usual']), 'first_says': aged(s, tr['first']), 'span': aged(s, tr['low'])+(event(s, tr['low']) or '') if tr['low'] == tr['high'] else f'{tr["low"]} 到 {tr["high"]} 歲' if s.c.get('age') else f'第 {tr["low"]} 到 {tr["high"]} 年'} if tr['count'] else {})), best=best(s, row, tr), weak=weakest(s, row, tr), lives=dict(lives(s, row, whole), open=tightest(s, whole, tr)))
def back_for(s):
    """What should bring the client back, in their own things."""
    c = s.c; names = [n for n in dict.fromkeys(c.get('names') or [])][:2]; out = ['收入或每月花費變了很多']+[f'{n}的時間或價錢變了' for n in names]
    if any(i.get('pay') and i['end'] < c['years'] for i in c['ins']): out.append('想早一點或晚一點退休')
    return out+['家裡多了人，或少了人', '跌的時候，發現自己睡不著']
