"""The page "this is you": the direction of the trade, the price at which the client changes sides, and the one choice that shows it best. The model says all of it, no AI."""
import learn, say
NEAR = 1.5                                                       # two prices this close are told as one, also when the answers cross a little
KIND = {learn.SWING: 'fall', learn.PAY: 'pay'}
TITLE = {'calm': '你願意少賺，換少跌。', 'bold': '你願意多跌，換多賺。', 'pay': '你願意以後少一點，換每年多領一點。', None: '還看不出你偏哪邊。'}
def sides(s):
    n = len(s.log); same = sum(q['y'] == 5 for q in s.log); return {k: learn.side(*learn.belief(s.t, s.t.lp, k)) if n > same and learn.asked(s, k) else None for k in KIND}
def lean(s):
    """The one judgement of the taste, for the pages and both reports: calm, bold, pay (only the yield is clear), None = not clear. In between counts as not clear."""
    L = sides(s); return {1: 'calm', 0: 'bold'}.get(L[learn.SWING]) or ('pay' if L[learn.PAY] == 1 else None)
def price(t, kind): return t['b']/t['a'] if t['took'] == kind else t['a']/t['b']
def line(s, k):
    """From the comparisons that showed money at the end against this. A price: how much less at the end for 1 dollar less lost in a bad year, or for 1 dollar more a year. The highest one that was paid, the lowest one that was turned down."""
    kind = KIND[k]; T = [t for t in say.told(s) if {t['took'], t['gave']} == {kind, 'end'} and t['a'] and t['b']]; m = lambda v: f'{v:.0f}' if v >= 10 else f'{v:.1f}'.replace('.0', '')
    paid = [price(t, kind) for t in T if t['took'] == kind]; no = [price(t, kind) for t in T if t['gave'] == kind]; fall = k == learn.SWING; one = '壞的一年少虧 1 元' if fall else '每年多領 1 元'
    if not T: return None
    if paid and no and max(paid) >= min(no): return f'{one}值得少賺多少，你的選擇還看不清楚。'
    if paid and no and m(max(paid)) == m(min(no)): return f'{one}，少賺大約 {m(max(paid))} 元，就是你的界線。'
    if paid and no: return f'{one}，少賺 {m(max(paid))} 元你還願意，到 {m(min(no))} 元你就選多賺。'
    if paid: return f'{one}，你願意少賺大約 {m(max(paid))} 元。'
    return f'{one}，就算只要少賺 {m(min(no))} 元，你也不願意。'
def worth(s):
    """One sentence that the client never said, read from all comparisons between a fall and money at the end: what one dollar less lost in a bad year is worth. Between the highest price that was paid and the lowest that was turned down. None = the answers do not show it."""
    T = [t for t in say.told(s) if {t['took'], t['gave']} == {'fall', 'end'} and t['a'] and t['b']]; paid = max((price(t, 'fall') for t in T if t['took'] == 'fall'), default=None); no = min((price(t, 'fall') for t in T if t['gave'] == 'fall'), default=None)
    w = say.when(s, say.look(s)); w += '時' if w.endswith('歲') else ''; m = lambda v: f'{v:.0f}' if v >= 3 else f'{v:.1f}'.replace('.0', ''); one = '為了壞的一年少跌 1 元，'
    if paid is None and no is None or min(v for v in (paid, no) if v is not None) < .1: return None
    if no is None: return f'{one}你願意 {w}少 {m(paid)} 元。'
    if paid is None: return f'壞的一年少跌 1 元，就算 {w}只少 {m(no)} 元，你也不願意。'
    if max(paid, no) <= NEAR*min(paid, no): return f'{one}你大約願意 {w}少 {m((paid*no)**.5)} 元。'
    return None if paid > no else f'{one}你願意 {w}少 {m(paid)} 元，但是少 {m(no)} 元就不願意。'
def best(s, k, side):
    """The choice on the learned side with the most given up for what came back, and how many of the comparisons about this went that way."""
    kind = KIND[k]; T = [t for t in say.told(s) if t['took'] and t['gave'] and kind in (t['took'], t['gave'])]; mine = [t for t in T if (t['took'] == kind) == (side == 1)]; plain = [t for t in mine if 'end' in (t['took'], t['gave']) and t['a'] and t['b']]
    t = max(plain, key=lambda t: t['b']/t['a'], default=mine[0] if mine else None); return t, len(mine), len(T)
def page(s):
    L = sides(s); up, pay = L[learn.SWING], L[learn.PAY]; n = len(s.log); w = say.when(s, say.look(s)); lines = [line(s, learn.SWING)] if n else []
    title = '你沒有比，所以照你的情況選。' if not n else TITLE[lean(s)]
    if pay is not None and pay != 2: lines.append(line(s, learn.PAY))
    if n and sum(q['y'] == 5 for q in s.log) == n: lines = ['每一題你都說差不多。']
    k, side = (learn.SWING, up) if up in (0, 1) else (learn.PAY, pay) if pay in (0, 1) else (None, None); card = None
    if k is not None:
        t, got, of = best(s, k, side)
        if t: card = dict(gave=learn.said(t['gave'], t['lost'], w), got=learn.said(t['took'], t['got'], w), n=t['n'], count=f'{of} 題都這樣選。' if got == of > 1 else '這種題只有 1 題。' if of == 1 else f'{of} 題裡 {got} 題這樣選。')
    elif n:
        t, a, of = best(s, learn.SWING, 1)
        if of: lines.append(f'{of} 題裡，{a} 題選少跌，{of-a} 題選多賺。')
    return dict(title=title, lines=[v for v in lines if v], card=card, side=up)
def ask(s, no):
    """What the adviser should ask. no: the conclusion the client said was not like them, None = never said."""
    return [dict(t='結論像不像客戶自己？', w='客戶說不像，再比一題以後，結果還是一樣。', key=None, clash=True)] if no and no['side'] == sides(s)[learn.SWING] else []
