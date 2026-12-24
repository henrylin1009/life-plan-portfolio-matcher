"""One conversation, without printing. The web page (web.py) uses it."""
import functools, math, os, re
import numpy as np
import market as M, engine as E, words as T, blocks as B
ASK = [('money', '帳戶裡有多少錢', 100000), ('years', '看幾年', 10), ('goal', '目標', 0)]
EXTRA = dict(floor=('最後至少要剩多少', 0), sure=('要多少把握', 90), grow=('物價每年漲百分之幾', 2.1), rise=('目標的價錢每年漲百分之幾', 2.1), wage=('薪水每年漲百分之幾', 3.1), follow=('加薪以後跟著多花百分之幾', 100), house=('房子的價錢每年漲百分之幾', 3.1), spare_months=('急用現金留幾個月的花費', 0), spare_near=('一年內要付的，先放現金百分之幾', 0), spare_share=('急用現金另外加資產的百分之幾', 0), other=('別處的現金或存款', 0), cap=('高息產品最多放百分之幾', 30), most=('二選一最多幾題', 8), max_fall_percent=('途中最多能接受跌多少', 100))     # used when the form leaves them out
RANGE = dict(money=(1, 1e9), years=(1, 82), goal=(0, 1e9), floor=(0, 1e9), sure=(50, 99), grow=(0, 10), rise=(0, 10), wage=(0, 10), follow=(0, 100), house=(0, 10), spare_months=(0, 24), spare_near=(0, 100), spare_share=(0, 20), other=(0, 1e9), cap=(0, 100), most=(3, 30), max_fall_percent=(0, 100))
MUST = '沒有這筆錢，生活會出問題嗎？'                                # yes = a need. No, or not said = a goal: it changes nothing but the chance we tell
WHY_HERE = ['退休後錢夠用到老', '每年有固定的錢進來', '讓錢長大', '買房、買車或學費', '留錢給家人', '照顧家人', '不要變成家人的負擔', '生病或沒工作時有錢用', '睡得安心']      # why the client came. Only for telling, never for the sums
NERVE = ['放著不動', '賣掉一部分', '全部賣掉']                      # what the client thinks they would do in a fall
# Canadian projection guidelines 2026: the age that 1 in 4 people reach, by age now. (one person, the higher of man and woman; at least one of a couple, man and woman)
LIVE = {20: (98, 99), 25: (97, 99), 30: (97, 99), 35: (97, 99), 40: (97, 99), 45: (97, 98), 50: (97, 98), 55: (96, 98), 60: (96, 98), 65: (96, 98), 70: (96, 98), 75: (96, 98), 80: (96, 98), 85: (97, 98), 90: (98, 99), 95: (100, 101), 100: (103, 104)}
FINAL = '這是示範，不是投資建議。'

@functools.lru_cache(1)
def past(): return None if os.path.exists(M.READY) else M.history()
@functools.lru_cache(4)
def futures(years): R = M.paths(past(), years=years); E.made_of(R, lambda: M.pieces(past(), years=years)); return R          # the 2,000 possible futures, the same ones everywhere

FIRST = 2.5                                                      # the first comparison: one side swings at least so many times as much
DRILL = ['不動', '賣掉', '加碼']
GOOD = dict(end='最後多剩一點', bad='運氣差時多剩一點', fall='壞年少跌一點', pay='每年多拿配息'); COST = dict(end='最後少剩一點', bad='運氣差時少剩一點', fall='壞年多跌一點', pay='每年少拿配息')
class Bad(ValueError):                                           # a value we cannot use; field says which one
    def __init__(self, field, text): super().__init__(text); self.field = field

def clean(d):
    """Check a filled-in form from outside. Returns the client, or raises Bad."""
    if not isinstance(d, dict): raise Bad('', '資料的格式不對')
    plan = None
    if d.get('plan') is not None:                                # the picture: it becomes lines and sums. What is drawn is taken as drawn, so pay rises no faster than prices
        if not isinstance(d['plan'], dict): raise Bad('plan', '資料的格式不對')
        def no(text): raise Bad('plan', text)
        plan = B.check(d['plan'], no); g = d.get('grow', EXTRA['grow'][1]); number_ok = isinstance(g, (int, float)) and not isinstance(g, bool) and 0 <= g <= 10; d = {**d, **B.rows(**plan, grow=g if number_ok else 0), 'age': plan['age'], 'years': plan['end']-plan['age'], 'wage': g, 'rise': g}
    def number(k, text):
        v = d.get(k); lo, hi = RANGE[k]
        if v is None or v == '': raise Bad(k, f'請填「{text}」')
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or not math.isfinite(v): raise Bad(k, f'「{text}」請填 {lo:,.0f} 到 {hi:,.0f} 的數字')
        return float(v)
    def picks(k, n):
        v = d.get(k) or []
        if not isinstance(v, list) or any(type(i) is not int or not 0 <= i < n for i in v): raise Bad(k, '選項不對，請重新選')
        return sorted(set(v))
    c = {}
    for k, text, _ in ASK:
        if k == 'goal' and d.get(k) in (None, ''): d = {**d, k: 0}
        c[k] = number(k, text)
    e = {k: number(k, text) if d.get(k) not in (None, '') else float(v) for k, (text, v) in EXTRA.items()}
    for k, v in (('years', c['years']), ('most', e['most'])):
        if v != int(v): raise Bad(k, '請填整數')
    Y = c['years'] = int(c['years']); c.update(floor=e['floor'], sure=e['sure']/100, grow=e['grow']/100, rise=e['rise']/100, wage=e['wage']/100, spend_raise=e['follow']/100, house=e['house']/100, ahead=(1+e['wage']/100)/(1+e['grow']/100)-1 if e['wage'] != e['grow'] else 0., spare_months=e['spare_months'], spare_near=e['spare_near']/100, spare_share=e['spare_share']/100, other=e['other'], cap=e['cap']/100, most=int(e['most']), max_fall=e['max_fall_percent']/100)
    for k in ('other_ready', 'other_use'):
        if not isinstance(d.get(k) or False, bool): raise Bad(k, '請選其中一個')
        c[k] = bool(d.get(k)) and c['other'] > 0
    c['other_ready'] |= c['other_use']                            # money that may pay can also be had
    c['avoid'] = picks('avoid', 6)
    why = d.get('why') or []
    if not isinstance(why, list) or len(why) > 3 or len(set(map(str, why))) != len(why) or any(type(i) is not int or not 0 <= i < len(WHY_HERE) for i in why): raise Bad('why', '最多選三個')
    ages = [d.get('age'), d.get('mate')]
    if any(a is not None and (type(a) is not int or not 18 <= a <= 100) for a in ages): raise Bad('age', '年齡請填 18 到 100 的整數')
    if d.get('nerve') is not None and (type(d['nerve']) is not int or not 0 <= d['nerve'] < len(NERVE)): raise Bad('nerve', '請選其中一個')
    c.update(why=why, age=ages[0], mate=ages[1] if ages[0] is not None else None, nerve=d.get('nerve'))
    if len(c['avoid']) == 6 or (c['cap'] < 1 and set(range(6))-set(c['avoid']) <= set(E.HIGH)): raise Bad('avoid', '至少要留一類能放的資產')
    c['against'] = 'own' if d.get('against') == 'own' else 'cash'
    now = d.get('now') or None
    if now is not None and (not isinstance(now, list) or len(now) != 6 or any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= 100 for v in now) or abs(sum(now)-100) > .01): raise Bad('now', '現在的組合加起來要剛好 100%')
    c['now'] = [v/100 for v in now] if now else None
    def rows(kind, most, what):
        v = d.get(kind) or []
        if not isinstance(v, list) or len(v) > most or any(not isinstance(n, dict) for n in v): raise Bad(kind, f'{what}最多 {most} 筆')
        return v
    def part(kind, n, k, lo, hi, text):
        v = n.get(k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi or (k not in ('monthly', 'amount', 'price') and v != int(v)): raise Bad(kind, f'{text}有一格不對，請再看一下')
        return float(v) if k in ('monthly', 'amount', 'price') else int(v)
    for kind, what in (('ins', '收入'), ('outs', '支出')):          # monthly, from the start of year `start`+1 to the end of year `end`
        c[kind] = [dict(monthly=part(kind, n, 'monthly', 0, 1e9, what), start=(a := part(kind, n, 'start', 0, Y-1, what)), end=part(kind, n, 'end', a+1, Y, what)) for n in rows(kind, 40, what)]
    for n, o in zip(c['outs'], d.get('outs') or []):                # less: how much of it can be cut
        if o.get('less') not in (None, 0):
            v = o['less']
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= n['monthly']: raise Bad('outs', '可以少的不能比那筆支出多')
            n['less'] = float(v)
    for kind in ('ins', 'outs'):                                 # shape: how the amount changes over the years, in today's prices
        for n, o in zip(c[kind], d.get(kind) or []):
            s = o.get('shape')
            if s is None: continue
            real = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)
            if not isinstance(s, list) or not 2 <= len(s) <= 80 or any(not isinstance(p, list) or len(p) != 2 or type(p[0]) is not int or not real(p[1]) or not 0 <= p[1] <= 1000 for p in s) or s[0] != [n['start']+1, 1] or any(a[0] >= b[0] for a, b in zip(s, s[1:])) or s[-1][0] > n['end']: raise Bad(kind, '花費的線有一個點不對，請再看一下')
            if any(p[1] != 1 for p in s): n['shape'] = [[p[0], float(p[1])] for p in s]
    for kind, flag in (('ins', 'pay'), ('outs', 'follow'), ('outs', 'extra'), ('ins', 'once'), ('outs', 'once'), ('ins', 'flat'), ('outs', 'flat')):       # which lines are a salary, and which spending may grow with it
        for n, o in zip(c[kind], d.get(kind) or []):
            if not isinstance(o.get(flag) or False, bool): raise Bad(kind, '資料的格式不對')
            if o.get(flag): n[flag] = True
    c['guess'] = [k for k in d.get('guess') or [] if k in ('inc10', 'rin', 'rout', 'ret', 'out')] if isinstance(d.get('guess') or [], list) else []      # what was only a guess in the picture
    c['needs'] = [dict(year=part('needs', n, 'year', 1, Y, '大筆要用的錢'), amount=part('needs', n, 'amount', 1, 1e9, '大筆要用的錢'), must=False if n.get('must') is None else n['must']) for n in rows('needs', 40, '大筆要用的錢')]
    if any(not isinstance(n['must'], bool) for n in c['needs']): raise Bad('needs', '請選「需求」或「目標」')
    for n, o in zip(c['needs'], d.get('needs') or []):
        if not isinstance(o.get('house') or False, bool): raise Bad('needs', '資料的格式不對')
        if o.get('house') and not n['must']: n['rise'] = c['house']
        if not n['must'] and (o.get('then') or o.get('stops')):  # what follows a goal of the picture
            n['rise'] = E.Up(c['rise']); n['rise'].tail = t = dict(year=n['year'], amount=n['amount'], **{k: [dict(q) for q in o.get(k) or []] for k in ('then', 'stops')}); n.update(then=t['then'], stops=t['stops'])
            if not all(isinstance(q.get('monthly'), (int, float)) and type(q.get('start')) is int and type(q.get('end')) is int and 0 <= q['start'] < q['end'] <= Y for k in ('then', 'stops') for q in t[k]): raise Bad('needs', '資料的格式不對')
        if o.get('price') is not None:                          # a house with a mortgage. amount = the down payment
            price = part('needs', o, 'price', 1, 1e9, '房價'); term = part('needs', o, 'term', 1, 30, '房貸幾年'); rent = o.get('rent') or 0; rate = o.get('rate', E.RATE*100)
            if any(isinstance(v, bool) or not isinstance(v, (int, float)) or not 0 <= v <= hi for v, hi in ((rent, 1e6), (rate, 20))): raise Bad('needs', '房子有一格不對，請再看一下')
            if n['amount'] < E.least_down(price)-1: raise Bad('needs', f'這個房價，頭期款最少要 {E.least_down(price):,.0f} 元')
            if n['amount'] < price: n['rise'] = E.Up(c['house']); n['rise'].home = dict(loan=price/n['amount']-1, term=term, rent=float(rent), rate=rate/100); n.update(price=float(price), term=term, rent=float(rent), rate=float(rate))
    c['keep'] = sorted((dict(year=part('keep', n, 'year', 1, Y, '想保有的錢'), amount=part('keep', n, 'amount', 1, 1e9, '想保有的錢'), must=n.get('must')) for n in rows('keep', 3, '想保有的錢')), key=lambda n: n['year'])      # money that should be there at the end of a year, without being spent
    if any(not isinstance(n['must'], bool) for n in c['keep']): raise Bad('keep', '請選「一定要」或「最好有」')
    if len({n['year'] for n in c['keep']}) < len(c['keep']): raise Bad('keep', '想保有的錢，每一年只能填一筆')
    c['living'] = float(plan['living'][0][1]) if plan else sum(n['monthly'] for n in c['outs'] if n['start'] == 0 and not n.get('extra'))      # what living costs today, a month: the yardstick for the words
    c['names'] = [re.sub('[<>&"]', '', str(o.get('kind') or '其他'))[:8] for o in d.get('needs') or []]
    return c

# ---------- what if ----------
ONE = dict(needs='need', ins='in', outs='out', keep='keep'); ROWS = {v: k for k, v in ONE.items()}      # how a line is called in the key of a change
KNOB = dict(less='其中可以少的', monthly='每月多少', start='從第幾年', end='到第幾年', amount='多少錢', year='幾年後')
def knobs(c):
    """Everything a client can change in "what if": key, name, value as shown on the page, and which slider fits."""
    out = [dict(key='money', name='帳戶裡有多少錢', value=c['money'], kind='money'), dict(key='years', name='看幾年', value=c['years'], kind='years'), dict(key='goal', name='目標', value=c['goal'], kind='goal'), dict(key='grow', name='物價每年漲多少', value=round(c['grow']*100, 2), kind='grow')]
    for kind, what, keys in (('outs', '支出', ('monthly', 'start', 'end')), ('ins', '收入', ('monthly', 'start', 'end')), ('needs', '大筆要用的錢', ('amount', 'year')), ('keep', '想保有的錢', ('amount', 'year'))):
        for j, n in enumerate(c[kind]): out += [dict(key=f'{ONE[kind]}{j}_{k}', name=f'{what}{j+1 if len(c[kind]) > 1 else ""}：{"開始時每月多少" if k == "monthly" and n.get("shape") else KNOB[k]}', value=n[k]+(k == 'start'), kind={'start': 'from', 'end': 'to', 'less': 'monthly'}.get(k, k)) for k in keys+(('less',) if n.get('less') else ())]
    return out+[dict(key='other', name='別處的現金', value=c.get('other', 0.), kind='other'), dict(key='sure', name='要付的錢，要多少把握', value=round(c['sure']*100, 2), kind='sure')]
def say_change(c, key, v, year=None):
    if key == 'sudden': return f'第 {year} 年突然要花 {T.short(v)}'
    k = next(k for k in knobs(c) if k['key'] == key); show = lambda v: {'money': T.short, 'other': T.short, 'goal': T.short, 'amount': T.short, 'monthly': lambda v: f'{v:,.0f} 元', 'grow': lambda v: f'{v:g}%', 'sure': lambda v: f'{v:g}%', 'from': lambda v: f'第 {v:.0f} 年', 'to': lambda v: f'第 {v:.0f} 年'}.get(k['kind'], lambda v: f'{v:.0f} 年')(v)
    return f'{k["name"]}，從 {show(k["value"])}改成 {show(v)}'
def refit(n, old):
    """After the years of a line changed: a last point that stood on the last year moves with it, points outside are cut off where the line crosses the edge."""
    if 'shape' not in n: return
    s = [list(p) for p in n['shape']]; a, b = n['start']+1, n['end']; at = lambda y: float(np.interp(y, *zip(*s)))
    if s[-1][0] == old[1] and b > s[-1][0]: s[-1][0] = b
    first = at(a); keep = [[a, first]]+[p for p in s if a < p[0] < b]+([[b, at(b)]] if b > a else [])
    if first <= 0 or len(keep) < 2: n['monthly'] *= first; del n['shape']; return
    if 'less' in n: n['less'] *= first
    n['monthly'] *= first; n['shape'] = [[y, v/first] for y, v in keep]
SAME = .04                                                       # two numbers this close count as the same on the page
# what clients often leave out when they tell their story. The program decides what is missing, never the AI. The sentence is the one used without AI.
MISSING = dict(out='每個月大概要花多少？', end='這份收入，會做到第幾年？', later='收入停了以後，每個月要花多少？', need='這幾年有沒有一大筆要用的錢，例如買房、買車、學費？', other='別處還有沒有現金或存款？', less='真的緊的時候，每個月的花費可以少多少？')
def missing(got, said=()):
    """At most 3 of them, the ones that change most first. got: what was heard. said: the topics the client did talk about, also when the answer was "none"."""
    ins, outs, Y = got.get('ins') or [], got.get('outs') or [], int(got.get('years') or 0); open_ = any(n.get('end') is None for n in ins); stops = any(n.get('end') is not None and (not Y or n['end'] < Y) for n in ins)
    need = dict(out=not outs, end=open_, later=bool(outs) and (open_ or stops) and len(outs) < 2, need=not got.get('needs'), other=True, less=bool(outs))
    return [k for k in need if need[k] and (k not in said or k == 'out')][:3]      # spending is needed for everything: asked again when it was said but not understood
ASKS = dict(stop='收入停一陣子', sudden='突然要一筆錢', longer='多活幾年', price='物價漲得快', look='某一年還有多少')
def check_ask(v, lo, hi, name):
    whole = name != '百分之幾' and name != '多少錢'
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi or whole and v != int(v): raise Bad('ask', f'{name}：請填 {lo:,.0f} 到 {hi:,.0f}')
    return int(v) if whole else float(v)
def turn(c, changes):
    """A copy of the client with the changes made. Raises Bad if one does not make sense. The client itself is never touched."""
    if not isinstance(changes, list) or not 1 <= len(changes) <= 4: raise Bad('changes', '先選要改什麼')
    c = {**{k: v for k, v in c.items() if k != 'spare_off'}, **{k: [dict(n) for n in c.get(k) or []] for k in ('ins', 'outs', 'needs', 'keep')}}; edges = [(n['start']+1, n['end']) for k in ('ins', 'outs') for n in c[k]]; names = {k['key'] for k in knobs(c)}; Y = c['years']; whole = ('years', 'start', 'end', 'year')
    for d in sorted(changes, key=lambda d: d.get('key') != 'years' if isinstance(d, dict) else 0):          # years first, the other years depend on it
        key, v = (d.get('key'), d.get('value')) if isinstance(d, dict) else (None, None)
        if key == 'sudden':
            y = d.get('year')
            if len(c['needs']) >= 5: raise Bad('changes', '大筆要用的錢最多五筆，請先拿掉一筆')
            if type(y) is not int or not 1 <= y <= c['years'] or isinstance(v, bool) or not isinstance(v, (int, float)) or not 1 <= v <= 1e9: raise Bad('changes', '這筆錢的年份或金額不對')
            c['needs'].append(dict(year=y, amount=float(v), must=True)); continue
        if key not in names or isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v): raise Bad('changes', '這個改法看不懂，請再選一次')
        m = re.fullmatch(r'(need|in|out|keep)(\d+)_(\w+)', key); k = m[3] if m else key; lo, hi = RANGE[k] if k in RANGE else (1, c['years']) if k in whole else (0, 1e9)
        if not lo <= v <= hi or (k in whole and v != int(v)): raise Bad('changes', f'這裡請填 {lo:,.0f} 到 {hi:,.0f}')
        v = int(v) if k in whole else float(v)
        if k == 'years':
            for n in c['ins']+c['outs']: n['end'] = v if n['end'] == Y or n['end'] > v else n['end']; n['start'] = min(n['start'], n['end']-1)
            for n in c['needs']+c['keep']: n['year'] = min(n['year'], v)
        if m: c[ROWS[m[1]]][int(m[2])][k] = v-1 if k == 'start' else v
        else: c[k] = v/100 if k in ('grow', 'sure') else v
    for n, was in zip(c['ins']+c['outs'], edges):
        if n['start'] < n['end'] and (n['start']+1, n['end']) != was: refit(n, was)
    for n in c['outs']:
        if 'less' in n: n['less'] = min(n['less'], n['monthly'])
    if any(n['start'] >= n['end'] for n in c['ins']+c['outs']): raise Bad('changes', '開始的年份要在結束之前')
    if not c.get('other'): c['other_ready'] = c['other_use'] = False
    c['needs'] = [n for n in c['needs'] if n['amount'] > 0]; same = {}
    for n in c['keep']:                                          # after a change two points can meet in one year: the higher one stays
        if n['amount'] > 0 and n['amount'] > same.get(n['year'], n)['amount']-1e-9: same[n['year']] = n
    c['keep'] = [same[y] for y in sorted(same)]
    for n in c['needs']:
        if E._home(n): n['price'] = n['amount']*(1+n['rise'].home['loan'])      # another down payment is another house, in the same proportion
    return c
def as_form(c):
    """The client the way the page keeps it."""
    return {**{k: c[k] for k in ('money', 'years', 'goal', 'floor', 'other', 'other_ready', 'other_use', 'avoid', 'ins', 'outs', 'needs', 'keep', 'why', 'age', 'mate', 'nerve', 'guess') if k in c}, **{k: round(c[k]*100, 2) for k in ('sure', 'cap', 'grow', 'rise', 'wage', 'house', 'spare_near', 'spare_share') if k in c}, 'follow': round(c.get('spend_raise', 1.)*100, 2), 'spare_months': c.get('spare_months', 0), 'max_fall_percent': round(c['max_fall']*100, 2)}

class Session:
    """like: another talk with the same answers, whose tastes are kept (used by "what if")."""
    def __init__(self, client, seed=1, R=None, like=None): self.c = client; self.seed = seed; self.R = R; self.like = like; self.log = []; self.now = None; self.gap = None; self.ok = []; self.known = {}; self.pinch = {}; self.idle = None; self.before = []; self.done = self.extra = False; self.crash = None; self.doubts = []; self.fine = self.told = self.who = False; self.rounds = self.more = 0; self.cap = self.no = None
    def run(self, tick=None, table=None, stage=lambda text: None):
        """The slow part. True = something is reachable, False = see gap. table: the big table if it was already worked out. stage: told what is being done now."""
        self.MX = E.build_mixes()
        if self.R is None: self.R = futures(self.c['years'])
        self.goals = {}; self.wants = sorted(((j, n) for j, n in enumerate(self.c['needs']) if not n['must']), key=lambda t: t[1]['year']); self.wants = [next(t for t in self.wants if t[0] == j) for j in self.like.turns()] if self.like and sorted(self.like.turns()) == sorted(j for j, _ in self.wants) else self.wants; self.asked_goal = None; self.took = None; self.offers = {}; self.f = E.facts(E.without_goals(self.c), self.R, self.MX, tick, table); self.F, self.e = self.f['table'], self.f['client']; self.f['slow'] = lambda rows: E.simulate(futures(self.e['years']), self.MX[rows], self.e, slow=True)[:, 15]; self.ok = E.safety(self.f, self.MX); stage('stress'); self.light, self.weak, self.calm = E.light(self.R, futures(self.c['years']+5), self.F, self.e, self.MX); self.zone = E.zone(self.light, self.calm); self.final = self.guessed = self.picked = self.first = self.fell = None; self.back = False
        stage('talk' if len(self.ok) else 'gap')
        self.cash = float(E.surest(self.F[(self.MX[:, 3] > .999).argmax()])); may = E.allowed(self.MX, self.e) & (-self.F[:, 3] <= self.e.get('max_fall', 1.)); v = float(np.floor(np.where(may, E.surest(self.F), 0).max()*100+1e-6)/100); self.best = v if v >= .5 else None
        if len(self.ok):
            self.V = E.seen(self.F).copy(); self.t = E.Talk(self.f, self.ok, self.seed); self.V[:, 2] *= E.has_need(self.e); self.G = None; self.mine = self.at = self.wish = None; self.stay = False; self.kept = self.shaky = False; self.t.way = E.three; self.x = E.steps(self.V, self.c['money'])
            if self.like: self.t.lp = self.like.t.lp.copy(); self.log = self.like.log; self.crash = self.like.crash; self.done = True      # the same possible people in the same order, so what was learned still fits
        if self.zone > 1: at = [j for j, n in enumerate(self.c['needs']) if n['must']]; self.gap = {re.sub(r'^need(\d+)', lambda m: f'need{at[int(m[1])]}', k): v for k, v in self.fix_card().items()}      # the card counts only the needs, the page counts the goals too
        self.total = int(may.sum()); self.R = None; return len(self.ok) > 0
    def fix_card(self):
        """Every line of the card leads to a plan that all cash can pay. Only when cash already can, and what the client refuses is in the way, it is the card of the portfolios."""
        self.months = self.most = None
        if self.calm or self.cash >= self.e['sure']-1e-9: return E.gap_card(self.R, self.MX, self.F, self.e)
        out, self.months, self.most = E.cash_card(self.R, self.MX, self.F, self.e); return out
    def cash_says(self):
        """How far all cash goes with the plan as it is."""
        if self.months is None: return []
        y, m = divmod(self.months, 12); sure = f'{self.e["sure"]*100:.0f}%'; long = ' '.join(t for t in (f'{y} 年' if y else '', f'{m} 個月' if m else '') if t); out = [f'全部放現金，有 {sure} 把握可以付 {long}。' if long else '全部放現金，一開始就付不出來。']; outs = self.c['outs']
        if self.most is not None and outs:
            if len(outs) == 1: q = 100 if outs[0]['monthly'] >= 1000 else 10; v = np.floor(outs[0]['monthly']*self.most/q+1e-6)*q; out.append(f'要付滿 {self.e["years"]} 年，每月最多花 {v:,.0f} 元{"，後面照同樣比例" if outs[0].get("shape") else ""}（現在 {outs[0]["monthly"]:,.0f}）。')
            else: out.append(f'要付滿 {self.e["years"]} 年，每筆支出最多花現在的 {np.floor(self.most*100+1e-6):.0f}%。')
        return out
    def held_first(self, w):
        """The cash that is kept first, in words, next to the cash of the portfolio on the page. None = nothing was asked for."""
        c = self.c; off = bool(c.get('spare_off')); r = E.reserve({**c, 'spare_off': False})
        if not r: return None
        say = lambda v: T.about(v); m = c['spare_months']; parts = [t for t in (r['near'] and f'一年內要付的，扣掉收入，{say(r["near"])}', r['sudden'] and f'急用，{m:g} 個月花費，{say(r["sudden"])}', r['share'] and f'急用，再加帳戶的 {c["spare_share"]*100:g}%，{say(r["share"])}') if t]
        if c.get('other_ready') and m: parts = [t.replace(' 個月花費，', ' 個月花費，扣掉別處的現金，還要 ') for t in parts]
        return dict(off=off, cut=r['cut'], want=say(r['want']), keep=say(r['part']*c['money']), part=f'{r["part"]*100:.1f}%', parts=parts, own=bool(w[3]*c['money'] >= r['want']-1e-6), cash=say(w[3]*c['money']), later=f'{w[3]*100:.0f}%', now=[float(v) for v in E.today(w, 0. if off else r['part'])])
    def elsewhere(self, row):
        """The cash elsewhere next to one portfolio: numbers of the account alone and of everything together, and what that money does and does not do. None = there is none."""
        c = self.e
        if not c.get('other'): return None
        f = self.F[row]; w = E.whole(f, c); say = T.chance; pay = spare = None; now = E._musts(c); now = sum(n['monthly'] for n in now if n['start'] == 0)*c.get('spare_months', 0)
        if E._items(c)[0]['line'].any():
            if c['other_use']:
                own = self.F.copy(); own[:, 11] = own[:, -1]; less = len(E.safety({**self.f, 'table': own}, self.MX)); more = len(self.ok); pay = f'帳戶不夠時，會用別處的錢付。要付的錢，只靠這個帳戶付得完的機會是 {say(w[7])}，加上別處的錢是 {say(f[11])}。'
                pay += ('如果鎖住，沒有一種組合夠穩' if not less else f'如果鎖住，守得住的只有 {less:,} 種組合')+f'，現在有 {more:,} 種，所以推薦可能跟鎖住時不一樣。' if less < more else ''
            else: pay = '別處的錢鎖住，不會拿來付支出。付不付得出來，只看這個帳戶。'
        if c['other_ready'] and now: spare = f'急用的 {c["spare_months"]:g} 個月花費，'+('用別處的現金就夠了，這個帳戶不用另外留。' if c['other'] >= now else '別處的現金先抵掉一部分。')
        return dict(money=T.short(c['other']), account=T.short(c['money']), pay=pay, spare=spare, use=c['other_use'], rows=[['壞的一年（10 年約 1 次）', T.year(f[9]), T.year(w[4])], [self.label(0), T.money(np.exp(f[0])), T.money(np.exp(w[5]))], [self.label(1), T.money(np.exp(f[1])), T.money(np.exp(w[6]))]])
    def bad_years(self, f):
        """The bad year, saying whose it is when there is cash elsewhere."""
        return [['壞的一年（10 年約 1 次）', T.year(f[9]), self.drop(f)]] if not self.e.get('other') else [['壞的一年，這個帳戶（10 年約 1 次）', T.year(f[9]), self.drop(f)], ['壞的一年，連別處的錢（10 年約 1 次）', T.year(E.whole(f, self.e)[4]), None]]
    def secure(self, row):
        """All cash next to one portfolio: how likely everything that must be paid is. None = nothing must be paid."""
        if not (E._items(self.e)[0]['line'].any() or E.points(self.e, True) or self.e['floor']): return None
        mine = float(E.surest(self.F[row])); return dict(cash=T.chance(self.cash), mine=T.chance(mine), less=round((self.cash-mine)*100), surer=next((v for v in (95, 99) if mine < v/100-1e-9 and v/100 <= (self.best or 0)+1e-9), None))      # surer: the next step that really changes something
    def fixes(self):
        """The gap card in words: each single change that is enough."""
        c, g = self.c, self.gap; say = {}; when = lambda n: f'第 {n["start"]+1} 到 {n["end"]} 年'
        for j, n in enumerate(c['outs']): say[f'out{j}_monthly'] = lambda v, n=n: f'{when(n)}每月支出降到 {v:,.0f} 元（現在 {n["monthly"]:,.0f}）'+('，後面照同樣比例' if n.get('shape') else '')
        for j, n in enumerate(c['ins']): say[f'in{j}_monthly'] = lambda v, n=n: f'{when(n)}每月收入增加到 {v:,.0f} 元（現在 {n["monthly"]:,.0f}）'; say[f'in{j}_end'] = lambda v, n=n: f'每月 {n["monthly"]:,.0f} 元的收入多領到第 {v:.0f} 年（現在到第 {n["end"]} 年）'
        for j, n in enumerate(c['needs']):
            what = f'{n["year"]} 年後那筆 {T.short(n["amount"])}'
            say[f'need{j}_amount'] = lambda v, w=what: f'{w}，改成 {T.short(v)}' if v else f'不拿 {w}'
            say[f'need{j}_year'] = lambda v, w=what: f'{w}，改到 {v} 年後再拿'
        for j, n in enumerate(c.get('keep') or []):
            what = f'第 {n["year"]} 年要有的 {T.short(n["amount"])}'; say[f'keep{j}_amount'] = lambda v, w=what: f'{w}，改成 {T.short(v)}' if v else f'不要求{w}'; say[f'keep{j}_year'] = lambda v, w=what: f'{w}，改到第 {v} 年'
        say['floor'] = lambda v: f'最後至少要剩的，降到 {T.money(v)}（現在 {T.money(c["floor"])}）' if v else f'不設最後至少要剩多少（現在 {T.money(c["floor"])}）'
        say['max_fall'] = lambda v: f'接受最多跌 {v*100:.0f}%（現在 {c["max_fall"]*100:.0f}%）'
        say['cap'] = lambda v: f'高息產品的上限提高到 {v*100:.0f}%（現在 {c["cap"]*100:.0f}%）'
        say['sure'] = lambda v: f'把握降到 {v*100:.0f}%（現在 {c["sure"]*100:.0f}%）'
        return [dict(key=k, value=g[k], text=f(g[k])) for k, f in say.items() if g.get(k) is not None]
    def fixed(self, key):
        """The client after applying one line of the gap card."""
        v = self.gap[key]; self_c = {k: v for k, v in self.c.items() if k != 'spare_off'}
        m = re.fullmatch(r'(need|in|out|keep)(\d+)_(\w+)', key)
        if not m: return {**self_c, key: v}
        rows = [dict(n) for n in self.c[ROWS[m[1]]]]; n = rows[int(m[2])]; was = (n.get('start', 0)+1, n.get('end')); n[m[3]] = int(v) if m[3] in ('end', 'year') else v
        if m[3] == 'end': refit(n, was)
        if 'less' in n: n['less'] = min(n['less'], n['monthly'])
        return {**self_c, ROWS[m[1]]: [n for n in rows if n.get('amount', n.get('monthly')) > 0]}
    def next(self):
        """The question waiting for an answer, or None when it is time for the result."""
        if self.now: return self.now
        if self.done and not self.extra: return None
        t, F, x = self.t, self.V, self.x
        if self.at is None and not self.log and (pair := t.yield_pair()):            # without a first pick, start with yield: more cash every year, less money at the end
            a, b = (int(self.ok[k]) for k in pair); s = T.yield_question((F[a, 3]-F[b, 3])*self.e['money'], np.exp(F[b, 0])-np.exp(F[a, 0]), self.e['years']); d = np.zeros(4); d[[0, 3]] = (x[a]-x[b])[[0, 3]]
            self.now = dict(n=1, pair=pair, a=a, b=b, here=False, up=[3], down=[0], d=d, text=s, part=True); return self.now
        first = 1.25 if self.log else FIRST; pair, gain = t.next_question('短期跌' if self.extra else self.log[-1]['why'] if self.log else None, self.mine if not self.log else None, apart=first)
        if first == FIRST and self.mine is not None and pair is not None and not self.wide(pair): pair, gain = t.next_question(apart=first)      # nothing is far enough from the client's own pick: two others
        if pair is None and not self.log and self.mine is not None: pair, gain = t.next_question(apart=first)
        if pair is None or (t.should_stop(gain, self.c['most']) and not self.extra): self.done = True; self.extra = False; return None
        a, b = self.ok[pair[0]], self.ok[pair[1]]; here = pair[1] == t.recommend(); up, down = T.differences(F[a], F[b], x[a], x[b])
        if not up+down: self.done = True; self.extra = False; return None         # nothing the client could see
        self.now = dict(n=len(self.log)+1, pair=pair, a=int(a), b=int(b), here=bool(here), up=up, down=down, d=x[a]-x[b], text='你要換嗎？', part=False); return self.now
    def wide(self, pair): v = self.F[self.ok[list(pair)], 8]; return bool(v.max() >= FIRST*max(v.min(), 1e-4)-1e-9)
    def facts(self, row):
        """Everything the program lets anyone say about one portfolio: short sentences, each with its own number."""
        c = self.e; s = self.story(row); f = self.F[row]; Y = c['years']; out = {}
        for n, y in self.years(): lo, mid = s['left'][:, y-1]; out[n[0]+'一般'] = f'{y} 年後一般有 {T.money(mid)}'; out[n[0]+'差'] = f'{y} 年後運氣差時剩 {T.money(lo)}'
        if E.has_need(c): out['gap'] = f'運氣差時，最緊那刻（大約第 {self.tight(row)} 年）的錢'+('剛好夠' if (g := T.show(2, self.V[row])) == '剛好' else '比需要的'+g)
        return {**out, '配息': f'每年配息 {f[4]*100:.1f}%，照現在的錢約 {f[4]*c["money"]:,.0f} 元', '跌兩成': f'途中跌超過兩成的機會是 {s["fifth"]*100:.0f}%', '回本': f'跌下去以後，最久一般要 {s["under"]:.1f} 年才回到原來的高點'}
    def save(self): self.before.append(dict(kept=self.kept, shaky=self.shaky, mine=self.mine, at=self.at, wish=self.wish, stay=self.stay, heard=self.t.picked, final=self.final, guessed=self.guessed, picked=self.picked, first=self.first, fell=self.fell, back=self.back, lp=self.t.lp.copy(), asked=list(self.t.asked), log=list(self.log), now=self.now, done=self.done, extra=self.extra, crash=self.crash, asked_goal=self.asked_goal, took=self.took, fine=self.fine, told=self.told, who=self.who, rounds=self.rounds, more=self.more, cap=self.cap, no=self.no))
    def board(self):
        """The picture to pick on, place by place: row numbers in ok."""
        if self.G is None: self.G = E.board(self.F[self.ok], self.MX[self.ok])
        return self.G
    def pick(self, at):
        """The client's first pick on the picture, made over every mix that is allowed, whatever the plan can carry. It counts as one answer about taste. wish: its row. mine: its place among the safe ones, None when it is not one of them."""
        import plan; G = plan.board(self)
        if not (isinstance(at, list) and len(at) == 2 and all(type(v) is int and 0 <= v < n for v, n in zip(at, G.shape))): raise Bad('at', '請在圖上點一個位置')
        if self.log or self.now: raise Bad('at', '已經開始比了')
        self.save(); plan.hear(self, at); self.at = at; self.wish = int(G[tuple(at)]); k = np.flatnonzero(self.ok == self.wish); self.mine = int(k[0]) if len(k) else None
    def place(self, j):
        """Where a portfolio is on the picture: the place that looks most like it."""
        G = self.board(); F = self.F[self.ok]; d = lambda k: (F[G, k]-F[j, k])/max(np.ptp(F[:, k]), 1e-9); return [int(v) for v in np.unravel_index((d(8)**2+d(4)**2+.05*(G != j)).argmin(), G.shape)]
    def alike(self, a, b):
        """Close enough to be one point on the picture: the swings and the yield differ by less than a tenth of what there is."""
        F = self.F[self.ok]; return a == b or all(abs(F[a, k]-F[b, k]) <= .1*np.ptp(F[:, k]) for k in (8, 4))
    def undo(self):
        """Back to just before the last answer. The same question is shown again. False = nothing to go back to."""
        if not self.before: return False
        b = self.before.pop(); self.t.lp = b.pop('lp'); self.t.asked = b.pop('asked'); self.t.picked = b.pop('heard'); self.__dict__.update(b); return True
    def answer(self, y, why=None):
        """why: only decides what the next question is about."""
        self.save(); q = {**self.now, 'why': why}; self.now = None; self.fell = dict(took=T.mix(self.MX[q['a' if y in (0, 1, 4) else 'b']]), left=T.mix(self.MX[q['b' if y in (0, 1, 4) else 'a']]), sure=y in (0, 3, 4, 6)) if self.extra else self.fell; self.extra = False; self.t.update(q['pair'], y, q['part']); self.log.append({**q, 'y': y, 'answer': E.ANSWERS[y], 'new': T.mix(self.MX[q['a']]), 'old': T.mix(self.MX[q['b']])}); self.agree()
        if q.get('kind'): self.settle(y)
    # ---------- after the comparisons: a bad year (fine), the weakest spot (told), and one more comparison when the client wants it
    ROUNDS = 2; MORE = 2                                         # how often "too bumpy" and "one more" can be asked for
    def put(self, new, now, kind):
        """One more comparison between two places in ok, although the questions were over. kind: calm = too bumpy, more = the client wants one more."""
        a, b = int(self.ok[new]), int(self.ok[now]); up, down = T.differences(self.V[a], self.V[b], self.x[a], self.x[b]); self.save(); self.done = True
        self.now = dict(n=len(self.log)+1, pair=(int(new), int(now)), a=a, b=b, here=True, up=up, down=down, d=self.x[a]-self.x[b], text='你要換嗎？', part=False, kind=kind, was=self.shown())
    def one_more(self):
        """The pair for one more comparison, or None when there is nothing left that would tell anything."""
        if self.more >= self.MORE: return None
        way = self.t.rng.bit_generator.state; pair, _ = self.t.next_question(apart=1.25); self.t.rng.bit_generator.state = way; return pair
    def settle(self, y):
        """After a comparison that was asked for: the portfolio is worked out again. Somebody who found it too bumpy never gets a bumpier one than the one just taken; after the last round it is the one taken."""
        q = self.log[-1]; kind = q.get('kind'); F = self.F[self.ok, 8]; new, now = q['pair']; got = new if y == 4 else now
        if kind == 'calm':
            self.rounds += 1; self.took = None; self.fine = False; self.cap = got; k = self.t.recommend()
            if self.rounds >= self.ROUNDS or F[k] > 1.05*F[got]: self.took = got
        elif kind == 'more':
            self.more += 1; self.told = False; was = self.log[-1]['was']
            if self.cap is not None and y != 5 and F[got] > 1.05*F[self.cap]: self.cap = None      # took the bolder side after all
            self.took = None; k = self.t.recommend()
            if self.cap is not None and F[k] > 1.05*F[self.cap]: self.took = self.cap
            self.fine = self.fine and self.shown() == was
    def skip(self):
        """No more questions."""
        self.save(); self.now = None; self.done = True; self.extra = False
    def last_check(self):
        """The last question: the recommendation next to the runner-up, in a random order, without saying which is which. None = there is no second one, or it was answered."""
        top = E.top3(self.t, self.MX)
        if self.mine is not None: top = [self.mine] if self.alike(self.mine, self.t.recommend()) else [self.mine, self.t.recommend()]      # the client's own pick next to what the answers say
        if self.guessed is not None or len(top) < 2: return None
        if not self.final: self.final = [int(j) for j in top] if self.mine is not None else [int(j) for j in np.random.default_rng(self.seed+len(self.log)).permutation(top[:2])]
        return [self.card(self.MX[self.ok[j]], self.F[self.ok[j]]) for j in self.final]
    def confirm(self, pick): self.skip(); self.picked = self.final[pick]; self.agree(); self.stay = self.mine is not None and self.picked == self.mine and not self.alike(self.mine, self.t.recommend())
    def agree(self):
        """Is the one picked in the last check the recommendation? Looked at again when the fall question after it changed the recommendation."""
        if self.picked is not None: self.guessed = self.picked == self.t.recommend()
    def moved(self):
        """Did the fall question change the recommendation the client was about to get?"""
        return self.first is not None and self.fell is not None and self.first != self.t.recommend()
    def shown(self):
        """The place in ok of the portfolio on the page. Going back to the first one changes only this, nothing that was learned."""
        return self.took if self.took is not None else self.mine if self.stay else self.first if self.back and self.moved() else self.t.recommend()
    def changed(self):
        if not self.moved() or self.took is not None or self.stay: return None
        a, b = (self.MX[self.ok[j]] for j in (self.first, self.t.recommend())); return dict(old=T.mix(a), new=T.mix(b), back=self.back, because=f'預演大跌時你說會「{DRILL[self.crash]}」，後來多問的那題你選了「{self.fell["took"]}」，沒有選「{self.fell["left"]}」（{"很確定" if self.fell["sure"] else "只差一點"}）')
    def part(self, share): return f'跌 {T.short(round(share*self.e["money"], -2))}，是帳戶的 {100*share:.0f}%'
    def cut(self, row):
        """What happens to the spending that can be cut, for one portfolio. None = there is none."""
        got = self.story(row)['cut'] if row is not None else None
        if not got: return None
        p = [f'{v*100:.0f}%' for v in got]; now = E.need_line(self.e)[0]*E.SPARE > self.e['money']
        return dict(chance=p[0], usual=p[1], low=p[2], now=bool(now), text=f'可以少的花費，有 {p[0]} 的機會某個時候要先減。整段時間加起來，一般付得出 {p[1]}，運氣差時 {p[2]}。'+('照現在的錢，一開始就要先減。' if now else ''))
    def turns(self): return [j for j, _ in self.wants]              # the goals in the order in which they are bought for: by year, until the client changes it
    def order(self, at):
        """This goal comes first now."""
        self.wants = sorted(self.wants, key=lambda t: t[0] != at)
    def offer(self):
        """After the tastes: is there a bolder portfolio that makes the first goal that is not sure much more likely? None = no, or it was answered. It only changes what is shown."""
        if self.asked_goal is not None or not self.wants or self.like: return None
        rec = self.t.recommend(); k = (rec, tuple(self.turns()))
        if k not in self.offers:
            self.offers[k] = None; R = futures(self.e['years'])
            for i, (j, n) in enumerate(self.wants):
                if got := E.bolder_for(R, self.MX, self.t, self.e, [(m['year'], m['amount'], m.get('rise')) for _, m in self.wants[:i+1]]): self.offers[k] = (j, rec, *got); break
        if self.offers[k] is None: return None
        at, a, b, p, q = self.offers[k]; n = self.c['needs'][at]; f = self.F[self.ok]; before = self.turns()[:self.turns().index(at)]; pct = T.chance
        one = lambda j, c: dict(weights=[float(v) for v in self.MX[self.ok[j]]], numbers=[['買得到，後面也付得出來' if self.secure(int(self.ok[j])) else '買得到', pct(c)], *self.bad_years(f[j]), [self.label(1), T.show(1, self.V[self.ok[j]])], [self.label(0), T.show(0, self.V[self.ok[j]])]])
        return dict(at=at, year=n['year'], text=T.short(n['amount']), before=before, two=[one(a, p), one(b, q)], needs=self.secure(int(self.ok[a])) and [self.secure(int(self.ok[j]))['mine'] for j in (a, b)])
    def accept(self, what, calm=None):
        """The last card. keep: this one. calm: change to the steadier one that was shown beside it. Only the portfolio changes, nothing that was learned; one step back undoes it."""
        self.save(); self.kept = True
        if what == 'calm': self.took = calm; self.shaky = True
        if what in ('mine', 'answers'): self.kept = False; self.took = None; self.stay = what == 'mine'      # the first pick, or back to what the answers say
    def reach(self, pick):
        """pick 1: show the bolder one. The tastes stay as they were learned."""
        got = self.offers[(self.t.recommend(), tuple(self.turns()))]; self.save(); self.asked_goal = pick; self.took = got[2] if pick else None
    def lines(self, bought=False):
        """The portfolio on the page next to the need, today and at the end of each year. thin: where the gap is smallest, with usual and with bad luck.
        kind: need = there is a need line; income = what must be paid is covered by later income, the line is 0; none = nothing to pay or to hold, so no line and no gap."""
        c = self.e; row = int(self.ok[self.shown()]); s = self.story(row) if not bought else self.after(row); need = E.need_years(c); low, mid = ([c['money'], *map(float, v)] for v in s['left']); out = []
        for v in (mid, low): g = np.subtract(v, need); y = int(g.argmin()); out.append(dict(year=y, gap=float(g[y]), text=T.money(abs(g[y]))))
        return dict(asset=[low, mid], high=[c['money'], *map(float, s['high'])], need=need, thin=out, kind='need' if max(need) > 0 else 'income' if E._items(c)[0]['line'].any() else 'none', flags=[{k: d[k] for k in ('at', 'year', 'amount', 'both')} for d in self.dreams(self.MX[self.ok[self.shown()]])], ends=[T.money(v[-1]) for v in (mid, low, s['high'])], hope=[[n['year'], n['amount']] for n in c.get('keep') or [] if not n['must']])
    def dreams(self, w, ways=False):
        """What the client would like to buy, with one portfolio: the chance that the money is there, and that everything needed is still paid afterwards. ways: also what would make it sure enough."""
        if not self.wants: return []
        k = (tuple(w), tuple(self.turns())); buys = lambda i: [(m['year'], m['amount'], m.get('rise')) for _, m in self.wants[:i]]; g, out = self.goals.setdefault(k, (E.Goals(futures(self.e['years']), np.array(w), self.e), {})); say = T.chance
        for i, (j, n) in enumerate(self.wants):
            if j not in out: b = g.chance(buys(i+1)); out[j] = dict(at=j, year=n['year'], amount=g.price(n['year'], n['amount'], n.get('rise')), text=T.short(n['amount']), then=T.short(round(g.price(n['year'], n['amount'], n.get('rise')), -3 if n['amount'] >= 20000 else -2)), before=self.turns()[:i], buy=say(b[0]), both=say(b[1]), chance=b[1], apart=b[0]-b[1] >= .05, needs=bool(len(g.must) or g.hold))
            if ways and 'ways' not in out[j]:
                f = g.ways(n['year'], n['amount'], self.e['sure'], buys(i), n.get('rise')); out[j]['ways'] = None if f is None else [t for t in (f['save'] and f'每月多存 {f["save"]:,.0f} 元，存到第 {n["year"]} 年', f['later'] and f'晚一點，第 {f["later"]} 年才買', f['cheaper'] and f'買便宜一點，{T.short(f["cheaper"])}以內（今天的價錢）') if t]
        return [out[j] for j, _ in self.wants]
    def all_dreams(self, w):
        """The chance of buying all of them and still paying everything. None = there is only one."""
        if len(self.wants) < 2: return None
        return self.dreams(w)[-1]['both']
    def years(self): Y = self.e['years']; return [(n, y) for n, y in (('短期', 1), ('中期', (Y+1)//2), ('長期', Y)) if n == '長期' or (n == '短期' and Y > 1) or 1 < y < Y]
    def story(self, row):
        if row not in self.known: self.known[row] = E.story(futures(self.e['years']), self.MX[row], self.e)
        return self.known[row]
    def after(self, row):
        """The same story once everything the client would like is bought. Only for the picture, the recommendation never looks at it."""
        k = ('bought', row, tuple(self.turns()))
        if k not in self.known: self.known[k] = E.story(futures(self.e['years']), self.MX[row], self.e, [(n['year'], n['amount'], n.get('rise')) for _, n in self.wants])
        return self.known[k]
    def terms(self, *rows):
        """The same portfolios in the short, middle and long run: after 1 year, halfway and at the end."""
        return [dict(name=n, year=y, cells=[[T.money(v) for v in self.story(r)['left'][::-1, y-1]] for r in rows]) for n, y in self.years()]
    def poor(self, v): return '運氣差時，那年幾乎用完' if v < 500 else '運氣差剩 '+T.money(v)
    def label(self, k):
        """The four numbers a client chooses between, each with its year."""
        Y = self.e['years']; return (f'第 {Y} 年底，一般剩', f'第 {Y} 年底，運氣差剩', '運氣差時，最緊那刻，比要付的', '每年配息')[k]
    def tight(self, row):
        """The usual year in which the money is tightest with bad luck."""
        if row not in self.pinch: self.pinch[row] = E.tightest(futures(self.e['years']), self.MX[row], self.e)
        return self.pinch[row]
    def middle(self):
        """The year on the way that every question shows, always the same one: the client's own year nearest the middle, or about halfway. (year, what happens then), None = the plan is too short."""
        e = self.e; Y = e['years']; way = {}
        for j, n in enumerate(self.c['needs']): way.setdefault(n['year'], f'付完{{{j}}}的錢，' if n['must'] else f'還沒付{{{j}}}的錢，')
        if stop := max((n for n in e['ins'] if n['end'] < Y), key=lambda n: n['monthly'], default=None): way.setdefault(stop['end'], '收入停的時候，')
        for n in e.get('keep') or []: way.setdefault(n['year'], '')
        way = {y: t for y, t in way.items() if 1 < y < Y}; half = (Y+1)//2
        return min(way.items(), key=lambda t: abs(t[0]-half)) if way else (half, '') if Y > 2 else None
    def compare(self, b, a, first=False):
        """Two portfolios next to each other. Always the same rows in the same order for both: short = a bad year, middle = a year on the way, long = the last year. Then the tightest moment and the yield, only when they clearly differ. Returns (the rows to show, the rest). {0} = the name of that sum of money, put in by the page."""
        e = self.e; s = [self.story(r) for r in (b, a)]; F = [self.F[r] for r in (b, a)]; Y = e['years']; m = e['money']; wanted = {n['year']: f'，想要 {T.short(n["amount"])}' for n in e.get('keep') or []}
        row = lambda key, name, value, note=None, term=None: dict(key=key, term=term, name=name, cells=[[value(k), note(k) if note else None] for k in (0, 1)])
        at = lambda key, y, what, term: row(key, f'第 {y} 年底，{what}一般剩', lambda k: T.money(s[k]['left'][1, y-1]), lambda k: self.poor(s[k]['left'][0, y-1])+wanted.get(y, ''), term)
        fall = lambda v: ('幾乎沒少' if v < 0 else '幾乎沒變') if abs(v)*m < 500 else f'{"少" if v < 0 else "多"} {T.money(abs(v)*m)}'; way = lambda v: f'{"跌" if v < 0 else "漲"} {abs(v)*100:.1f}%'
        show = [row('bad', '壞的一年（10 年約 1 次），照今天的帳戶', lambda k: fall(F[k][9]), lambda k: way(F[k][9])+(f'，連別處的錢{way(E.whole(F[k], e)[4])}' if e.get('other') else ''), '短期')]
        if mid := self.middle(): show.append(at('mid', *mid, '中期'))
        show.append(at('end', Y, '', '長期')); rest = []
        if E.has_need(e): (show if abs(F[0][16]-F[1][16]) >= .05*m else rest).append(row('gap', self.label(2), lambda k: T.show(2, self.V[(b, a)[k]]), lambda k: f'大約第 {self.tight((b, a)[k])} 年'))
        (show if first or abs(F[0][4]-F[1][4]) >= E.STEP[3] else rest).append(row('yield', '每年配息，照今天的帳戶', lambda k: f'{F[k][4]*m:,.0f} 元', lambda k: f'{F[k][4]*100:.1f}%'))
        rest.append(row('back', '跌了以後，最久多久回到高點', lambda k: f'約 {s[k]["under"]:.1f} 年')); return show, rest
    def talk(self, x, y, first=False):
        """The difference between A (row x) and B (row y) in at most three sentences: on the way, at the end, and so what is being chosen. Every fact and number is a block made here; the AI may only write the few words around the blocks. why: where the difference comes from."""
        e = self.e; m = e['money']; Y = e['years']; F = [self.F[x], self.F[y]]; s = [self.story(r)['left'] for r in (x, y)]; mid = self.middle(); own = mid and mid[1]
        fall = lambda v: '幾乎沒少' if v > -500/m else f'少 {T.money(-v*m)}'; two = lambda f: f'A {f(0)}，B {f(1)}'; end = lambda k, i, n: T.money(s[k][i, n-1])
        blocks = dict(息='每年配息，照今天的帳戶，'+two(lambda k: f'{F[k][4]*m:,.0f} 元')) if first else dict(跌='壞的一年（10 年約 1 次），照今天的帳戶，'+two(lambda k: fall(F[k][9])))
        blocks['到時'] = (f'第 {mid[0]} 年底{own[:-1]}，一般剩 '+two(lambda k: end(k, 1, mid[0]))+f'；第 {Y} 年底，一般剩 '+two(lambda k: end(k, 1, Y))) if own else f'第 {Y} 年底，一般剩 '+two(lambda k: end(k, 1, Y))+'；運氣差剩 '+two(lambda k: end(k, 0, Y))
        u = E.clear(self.F, m, x, y); words = (('一般剩得多', '一般剩得少'), ('運氣差時剩得多', '運氣差時剩得少'), ('跌得少', '跌得多'), ('配息多', '配息少')); told = np.array([1, 0, 0, 1] if first else [1, not own, 1, 0]); v = u*told; u = v if v.max() >= 1 and v.min() <= -1 else u; good, bad = int(u.argmax()), int(u.argmin())       # first what the two sentences before it told
        blocks['選'] = f'A {words[good][0]}，但{words[bad][1]}；B 反過來' if u[good] > 0 > u[bad] else f'主要差在{words[int(abs(u).argmax())][0][:-2]}'
        w = self.MX[[x, y]]; st = w[:, [0, 1, 4, 5]].sum(1); k = int(abs(w[0]-w[1]).argmax()); pc = lambda v: f'{v*100:.0f}%'
        why = f'A 有 {pc(st[0])} 放股票類，B 有 {pc(st[1])}。股票類一般長得快，壞的一年也跌得多。{f"放 {Y} 年，每年差一點，最後就差很多。" if Y > 1 else ""}' if abs(st[0]-st[1]) >= .15 else f'股票類 A 有 {pc(st[0])}，B 有 {pc(st[1])}，差得不多。差別主要來自{M.ASSETS[k]}：A {pc(w[0][k])}，B {pc(w[1][k])}。'+('它把一部分上漲的機會換成配息。' if k == 4 else '')
        return dict(blocks=blocks, text='。'.join(t for t in (*list(blocks.values())[:2], '所以是在選：'+blocks['選']))+'。', why=why)
    def ranges(self, b, a):
        """The money of both at the end of every year: bad luck, usual, good luck. Only for looking."""
        return [[[round(float(v)) for v in line] for line in (*self.story(r)['left'], self.story(r)['high'])] for r in (b, a)]
    def taken(self):
        """The real choices, one by one: (what was taken, what was given up for it), in kinds. A tie is left out."""
        out = []
        for q in self.log:
            t = self.sides(q['a'], q['b'], q['n']) if q['y'] != 5 else None
            if t: k = 0 if q['y'] in (0, 1, 4) else 1; out.append((t[k]['kind'], t[1-k]['kind']))
        return out
    def pattern(self):
        """What was chosen every time it was offered, at least twice: (kind, how often, out of how many choices, what was accepted most often for it). None = no such thing, then no pattern is claimed."""
        got = self.taken(); won = [a for a, _ in got]; lost = [b for _, b in got]; k = max(GOOD, key=lambda k: won.count(k) if k not in lost else 0)
        if won.count(k) < 2 or k in lost: return None
        c = [b for a, b in got if a == k]; return k, won.count(k), len(got), max(sorted(set(c)), key=c.count)
    def because(self):
        """Why the answers point to another portfolio than the first pick, in one sentence. Only what was really chosen."""
        p = self.pattern(); got = self.taken()
        if p: return f'因為你選了 {p[2]} 次，{"每次都" if p[1] == p[2] else f"有 {p[1]} 次"}選{GOOD[p[0]]}的那邊。'
        if got: a, b = got[-1]; return f'因為你選了 {len(got)} 次，兩種都有選。最近一次選了{GOOD[a]}，接受{COST[b]}。'
        return '因為你比的時候，說兩邊差不多，沒有特別偏向一開始挑的。'
    def apart(self):
        """How far the first pick and the answers' portfolio are from each other, seen from the answers' one."""
        m = self.e['money']; a, b = (self.F[self.ok[j]] for j in (self.t.recommend(), self.mine)); near = lambda v: T.short(float(f'{abs(v):.2g}')); end = np.exp(a[0])-np.exp(b[0]); fall = (a[9]-b[9])*m; Y = self.e['years']
        return '跟你一開始挑的比：'+(f'第 {Y} 年底一般{"多" if end > 0 else "少"}剩 {near(end)}' if abs(end) >= .005*np.exp(b[0]) else f'第 {Y} 年底一般差不多')+'，'+(f'壞的一年{"少" if fall > 0 else "多"}跌 {near(fall)}' if abs(fall) >= .002*m else '壞的一年差不多')+'。'
    def event(self, n):
        """The year of the client's own that comparison n is about, in turn: what they want to buy or pay, when the pay stops, the last year. (year, words), {0} = the name of a sum, put in by the page."""
        e = self.e; Y = e['years']; way = {n['year']: f'{{{j}}}那年' for j, n in enumerate(self.c['needs'])}; stop = max((i['end'] for i in e['ins'] if i['end'] < Y), default=0)
        if stop: way.setdefault(stop, '收入停的那年')
        for p in e.get('keep') or []: way.setdefault(p['year'], '你想留一筆錢的那年')
        way.setdefault(Y, '最後那年'); rows = [t for t in sorted(way.items()) if t[0] > 1 or Y == 1]; return rows[(n-1) % len(rows)]
    def sides(self, x, y, n=1):
        """What each of the two is better and worse in, in the same words and the same length: one good thing and one cost each. x, y: rows. The program picks them by the real gaps."""
        e = self.e; m = e['money']; F = self.F[[x, y]]; Y = self.event(n)[0]; near = lambda v: T.short(float(f'{abs(v):.2g}')); end = np.array([self.story(r)['left'][::-1, Y-1] for r in (x, y)]); u = E.clear(self.F, m, x, y); d = lambda v: float(v[0]-v[1])
        g = lambda k: d(end[:, k])/max(end[:, k].max(), 1)/E.STEP[0]; say = [(g(0), f'第 {Y} 年底一般{{}} {near(d(end[:, 0]))}', '多剩', '少剩', f'第 {Y} 年多一點'), (g(1), f'第 {Y} 年底運氣差時{{}} {near(d(end[:, 1]))}', '多剩', '少剩', '運氣差時多一點'), (u[2], f'壞的一年{{}} {near(d(F[:, 9])*m)}', '少跌', '多跌', '壞年少跌一點'), (u[3], f'每年配息{{}} {near(d(F[:, 4])*m)}', '多拿', '少拿', '每年多拿一點')]
        k = [t[0] for t in say]; up, down = int(np.argmax(k)), int(np.argmin(k)); one = lambda t, i: t[1].format(t[i])
        if not k[up] > 0 > k[down]: return None
        a, b = say[up], say[down]; kind = ('end', 'bad', 'fall', 'pay'); return [dict(title=a[4], good=one(a, 2), cost=one(b, 3), kind=kind[up]), dict(title=b[4], good=one(b, 2), cost=one(a, 3), kind=kind[down])]
    def echo(self):
        """One line on the choice just made: what was taken and what it costs. Only what was on the page, no praise."""
        if not self.log: return None
        q = self.log[-1]; s = self.sides(q['a'], q['b'], q['n'])
        if not s: return None
        if q['y'] == 5: return '你說兩個差不多。這也算一個答案。'
        k = s[0 if q['y'] in (0, 1, 4) else 1]; return f'你剛才選了{k["good"]}，也接受{k["cost"]}。'
    def about(self, b, a, first=False):
        """What this question is about: the biggest thing each side has more of, in one short sentence each. None = that side has nothing more."""
        e = self.e; m = e['money']; F = self.F[[b, a]]; Y = e['years']; near = lambda v: T.short(float(f'{v:.2g}')); end = np.exp(F[:, :2]); d = lambda v: float(v[1]-v[0])
        say = [(d(end[:, 0])/end[:, 0].max(), f'第 {Y} 年底一般多剩約 {near(abs(d(end[:, 0])))}'), (d(F[:, 4])/.03, f'每年多拿約 {near(abs(d(F[:, 4]))*m)}配息')]
        if not first: say += [(d(end[:, 1])/end[:, 1].max(), f'第 {Y} 年底運氣差時多剩約 {near(abs(d(end[:, 1])))}'), (d(F[:, 9])/max(abs(F[:, 9]).max(), .06), f'壞的一年少跌約 {near(abs(d(F[:, 9]))*m)}')]
        best = lambda w: max(((v*w, t) for v, t in say if v*w > SAME), default=(0, None))[1]; return [best(-1), best(1)]
    def suppose(self, d):
        """The client asks "what if" before choosing. Both portfolios of this question are worked out again on a copy, nothing else changes. d: see ASKS. Returns what was worked out and a table with both sides."""
        kind = d.get('kind'); e = self.e; Y = e['years']; num = lambda k, lo, hi, w: check_ask(d.get(k), lo, hi, w)
        if kind not in ASKS: raise Bad('ask', '這個還不會算')
        c = {**e, 'ins': [dict(n) for n in e['ins']], 'outs': [dict(n) for n in e['outs']], 'needs': [dict(n) for n in e['needs']]}; look = Y; note = None
        if kind == 'look': look = num('year', 1, Y, '第幾年'); said = f'第 {look} 年還有多少'
        elif kind == 'stop':
            y = num('year', 1, Y, '第幾年'); n = min(num('years', 1, RANGE['years'][1], '停幾年'), Y-y+1); a, b = y-1, y-1+n; look = b; cut = []
            if not any(i['start'] < b and i['end'] > a for i in e['ins']): raise Bad('ask', f'你填的資料裡，第 {y} 年沒有收入，所以沒有東西會停')
            for i in c['ins']: cut += [{**i, 'start': p, 'end': q} for p, q in ((i['start'], min(i['end'], a)), (max(i['start'], b), i['end'])) if p < q]
            c['ins'] = cut; said = f'第 {y} 年起，收入'+('一直停到最後' if b == Y else f'停 {n} 年')
        elif kind == 'sudden': look = num('year', 1, Y, '第幾年'); v = num('amount', 1, 1e9, '多少錢'); c['needs'].append(dict(year=look, amount=float(v), must=True)); said = f'第 {look} 年突然要付 {T.short(v)}'
        elif kind == 'longer':
            n = num('years', 1, 20, '多幾年')
            if Y+n > RANGE['years'][1]: raise Bad('ask', f'最多算到第 {RANGE["years"][1]} 年，所以最多再加 {RANGE["years"][1]-Y} 年')
            for i in c['ins']+c['outs']: i['end'] = Y+n if i['end'] == Y else i['end']
            c['years'] = look = Y+n; said = f'多用 {n} 年，看到第 {Y+n} 年'; note = '一直到最後的收入和花費，都照舊多算這幾年。'
        else:
            v = num('percent', 0, 10, '百分之幾'); c['grow'] = v/100; said = f'物價每年漲 {v:g}%'
            if not c['ins']+c['outs']: note = '你沒有填每月的收入和支出，所以帳戶的數字不變，只是同樣的錢能買的東西變少。'
        W = np.array([self.MX[r] for r in (self.now['b'], self.now['a'])]); R = futures(c['years']); F = E.simulate(R, W, c); then = [E.story(R, w, c)['left'] for w in W]; was = [self.story(r)['left'] for r in (self.now['b'], self.now['a'])]; old = self.F[[self.now['b'], self.now['a']]]
        pct = T.chance; pair = lambda left, y: [[T.money(l[1, y-1]), '運氣差剩 '+T.money(l[0, y-1])] for l in left]; rows = []; same = kind == 'look'
        def add(name, before, after): rows.append(dict(name=name, before=None if same else before, after=after))
        if E.has_need(c) and not same: add('要付的錢，付得完的機會', [[pct(v), None] for v in E.surest(old)] if E.has_need(e) else None, [[pct(v), None] for v in E.surest(F)])
        for y in sorted({look, c['years']} if not same else {look}): add(f'第 {y} 年底，一般剩', pair(was, y) if y <= Y else None, pair(then, y))
        return dict(said=said, note=note, rows=rows, kind=kind)
    def beside(self, f, k):
        """Next to all cash in the same futures, at the end of the last year. k: 12 = usual, 13 = bad luck."""
        if self.e.get('against') == 'own': return None
        if self.idle is None: self.idle = E.story(futures(self.e['years']), np.eye(6)[3], self.e)['left'][::-1, -1]
        v = float(np.exp(f[k-12])-self.idle[k-12]); return '跟全放現金差不多' if abs(v) < 500 else f'比全放現金{"多" if v > 0 else "少"} {T.money(abs(v))}'
    def drop(self, f): v = -f[9]; return self.part(v) if v >= .005 else None
    def note(self, k, f, w):
        """The small print under one of the four numbers."""
        Y = self.e['years']; want = next((f'想要 {T.short(n["amount"])}' for n in self.e.get('keep') or [] if n['year'] == Y), None)
        if k < 2: return '，'.join(t for t in (self.beside(f, 12+k), want if k else None) if t) or None
        if k == 3: return f'照現在的錢約 {f[4]*self.e["money"]:,.0f} 元'
        row = next((i for i in range(len(self.MX)) if np.array_equal(self.MX[i], w)), None); return None if row is None else f'大約第 {self.tight(row)} 年'
    def held(self, f):
        """For each point where money should be there: name, the money then with bad luck, what was wanted, the chance."""
        at = E.FIX+len(E.wishes(self.e)); return [(f'第 {n["year"]} 年，運氣差時有', T.money(max(f[at+2*j+1], 0.)), f'想要 {T.money(n["amount"])}', float(f[at+2*j]), n) for j, n in enumerate(self.e.get('keep') or [])]
    def card(self, w, f, cut=None):
        """One portfolio in words."""
        c = self.e; D = E.seen(f[None])[0]; x = E.steps(D[None], c['money'])[0]; ok = self.ok; best = self.x[ok]; pct = lambda v: f'{v*100:.0f}%'; fee = float(w @ M.MER)
        lose = max(range(4), key=lambda k: best[:, k].max()-x[k] if self.V[ok, k].any() else -9); top, mine = T.show(lose, self.V[ok[best[:, lose].argmax()]]), T.show(lose, D)
        numbers = [[self.label(k), T.show(k, D), self.note(k, f, w)] for k in range(4) if k != 2 or E.has_need(c)]+[list(h[:3]) for h in self.held(f) if h[4]['year'] < c['years']]+([[f'第 {c["years"]} 年底，達到目標的機會', pct(f[2]), None]] if c['goal'] else [])+self.bad_years(f)+[['一路上可能的大跌', pct(-f[3]), self.part(-f[3])] if c.get('against') == 'own' else ['途中最慘的時候，比全放現金', f'{"少" if f[14] < 0 else "多"} {abs(f[14])*100:.0f}%', '20 次有 1 次更差']]+([['可以少的花費，一般付得出', cut['usual'], f'有 {cut["chance"]} 的機會要先減']] if cut else [])
        return dict(weights=[float(v) for v in w], mix=T.mix(w), funds=T.funds(w), numbers=numbers, needs=([dict(text='一定要付的錢'+('和要保有的錢，全部都夠' if E.points(c, True) else '，全部付得出來')+'的機會'+('（算上別處的錢）' if c.get('other_use') else ''), must=True, chance=T.chance(f[11]))] if E._items(c)[0]['line'].any() else [])+[dict(text=f'第 {n["year"]} 年有 {T.short(n["amount"])}的機會', must=n['must'], chance=T.chance(p), keep=True) for *_, p, n in self.held(f)]+[dict(text=T.need({**d, 'amount': float(f'{d["amount"]:.3g}')}), must=False, chance=d['both']) for d in self.dreams(w)],
                    fee=f'{fee*100:.2f}%', fee_money=f'{c["money"]*fee:,.0f} 元', gave_up=f'{self.label(lose)}：最好的組合是 {top}，這個是 {mine}' if top != mine else None)
    def result(self):
        ok, c = self.ok, self.e; rec = self.t.recommend(); calm, bold = E.calmer_bolder(self.t); mine = self.shown(); rows = [('你選的', mine), ('照喜好推薦的', rec), *((n, j) for n, j in (('穩一點', calm),) if j is not None)] if self.took is not None or self.stay else [('推薦', rec), ('穩一點', calm), ('衝一點', bold)] if mine == rec else [('選回的', mine), ('現在推薦的', rec), *((n, j) for n, j in (('穩一點', calm), ('衝一點', bold)) if j != mine)]; cards = [dict(role=n, row=int(ok[j]), cut=self.cut(int(ok[j])), **self.card(self.MX[ok[j]], self.F[ok[j]], self.cut(int(ok[j])))) for n, j in rows if j is not None]
        if c['now']: w = np.array(c['now']); f = E.simulate(futures(c['years']), w[None], c)[0]; cards.append(dict(role='現在的組合', row=None, safe=bool(len(E.filter_feasible(f[None], c, w[None]))), **self.card(w, f)))
        calmer = self.shaky and self.took is not None
        return dict(own=self.stay or calmer, calmer=calmer, two_minds=c.get('nerve') is not None and self.crash is not None and (c['nerve'] == 0) != (self.crash != 1), crash=None if self.crash is None else DRILL[self.crash], recap=T.recap(self.c), reachable=len(ok), cares=T.from_taps(self.log), top=cards, questions=self.log, guessed=self.guessed, sure=f'{c["sure"]*100:.0f}%', tastes=[[n, float(v), float(z)] for n, v, z in zip(E.TERMS, self.t.p() @ self.t.tastes, self.t.p() @ (self.t.tastes > 0)) if v and n in E.LEARNED], lines=self.lines(), lines_after=self.lines(True) if self.wants else None, secure=self.secure(int(ok[mine])), reserve=self.held_first(self.MX[ok[mine]]), elsewhere=self.elsewhere(int(ok[mine])), took=None if self.took is None else next((v[0] for v in self.offers.values() if v and v[2] == self.took), None), changed=self.changed(), dreams=self.dreams(self.MX[ok[mine]], True), all_dreams=self.all_dreams(self.MX[ok[mine]]))
