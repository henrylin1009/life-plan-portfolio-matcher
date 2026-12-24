"""The two reports from the last page: one for the client, one for the adviser. Only facts and sentences are put together here, the page draws them.
Every number comes from the model or from what the client put in. No AI."""
import facts, re
import numpy as np
import cards, ending, engine as E, learn, record, say, session as S, spans, words as T, you
CASH = np.eye(6)[3]; STOCKS = [0, 1, 4, 5]
TURN = dict(rout=('rout',), rin=('pen',), ret=('ret',), inc10=('cl', 'inc'), out=('out',))      # which of the client's answers stand behind each stress test
ASK = dict(rout='退休以後每月要花多少', rin='退休後每月會有多少收入', ret='幾歲退休', inc10='10 年後的收入', out='現在每月花多少')

def facts(d):
    """What the page knows about each answer: name, value, was it only a first guess. Only short plain texts are let in."""
    out = []
    for f in d if isinstance(d, list) else []:
        if isinstance(f, dict) and all(isinstance(f.get(k), str) and 0 < len(f[k]) <= 60 for k in ('k', 'n', 't')): out.append(dict(k=f['k'], n=f['n'], t=f['t'], g=bool(f.get('g'))))
    return out[:60]

def months(s):
    """What is left over or missing in a month, year by year, in today's money. Only what must be paid."""
    e = s.e; f = E._flows(e)/spans.prices(s, e['years']*12); return [round(float(f[12*y:12*y+12].mean())) for y in range(e['years'])]

def paid_when(b):
    """The one rule for what the client only wants. False: a sum at once, and the loan after it, is not in the amounts at all. True: a monthly cost is in them, paid while there is money and stopped when there is not."""
    import blocks; return not any(p['once'] for p in blocks.pieces(b))

def life(s, form):
    """The things on the way, oldest first."""
    p = (form or {}).get('plan'); out = []
    if not p: return out
    now = p['age']; stop = S_stop(p)
    for b in p.get('blocks') or []:
        if b.get('off') or b['name'] == '房租': continue
        l = b['points']; a, z = l[0][0], l[-1][0]; one = z <= a+1; big = len(l) > 2 and l[1][0] == a+1 and l[2][0] == a+1
        text = f'先付 {say.big(l[0][1]*12)}，之後每月 {l[2][1]:,.0f} 元' if big else f'一次 {say.big(l[0][1]*12)}' if one else f'每月 {l[0][1]:,.0f} 元，到 {z:.0f} 歲'
        out.append(dict(age=a, name=b['name'], text=text, must=bool(b.get('must')), inc=b['dir'] == 'in', soft=not b.get('must') and paid_when(b)))
    if stop and stop > now: out.append(dict(age=stop, name='退休', text='薪水停了', must=True, inc=False, soft=False))
    return sorted(out, key=lambda o: o['age'])
def S_stop(p):
    import askai
    return askai.stop_of(p)

def wanted(s, form):
    """What the client would like, and how the amounts treat it. rent: it goes on and on because the home it waits for is not in them."""
    B = ((form or {}).get('plan') or {}).get('blocks') or []; ids = {b['id'] for b in B if not b.get('must') and not b.get('off')}
    L = [o for o in life(s, form) if not o['must'] and not o['inc']]; out, soft = ('、'.join(o['name'] for o in L if o['soft'] == v) for v in (False, True))
    return dict(wants=[o['name'] for o in L], words=(f'這些數字不含{out}（錢不夠時可以不做）。' if out else '')+(f'{soft}（錢不夠時可以不做），這些數字裡錢夠時才付，不夠就先停。' if soft else ''), rent=any(b['name'] == '房租' and b.get('until') in ids for b in B if b.get('until') is not None))

def apart(page):
    """Each wish on its own, only when it says more than the line about all of them: more than one, and no chance below the one for all, which happens when rent stops only with the home."""
    t = page['together']; D = page['dreams']; n = lambda c: 100 if '全部' in c else 0 if '不到' in c else int(re.findall(r'\d+', c)[-1])
    return D if t is None or len(D) > 1 and min(n(d['chance']) for d in D) >= t['n'] else []

def together(s, form, row):
    """The same portfolio in the same futures when everything the client would like must be paid too, and rent stops at the home. None = nothing is only wanted."""
    import askai, copy
    W = wanted(s, form); names = W['wants']
    if not names: return None
    f = copy.deepcopy(form)
    for b in f['plan']['blocks']: b['must'] = True
    try: c = S.clean(f)
    except S.Bad: return None
    L = min(say.look(s), c['years']); got, bad, _ = askai.numbers(s, c, s.MX[row], L, c['years']); n = 100-ending.missed(bad); was = 100-ending.missed(float((E.fates(S.futures(s.e['years']), s.MX[row], s.e)[1] > 0).mean())); when = say.when(s, L)
    return dict(n=n, text=W['words'], all=f'{"連它" if len(names) == 1 else "連它們"}一起算，100 次裡'+('每一次都' if n == 100 else f'有 {n} 次' if n else '不到 1 次')+f'付得出來，{when}一般剩 {got[when+"一般有"]}。', low=('買了就不用再付房租，所以沒有比較緊。' if W['rent'] and n > was else '') if n >= 100*s.e['sure'] else f'還沒到 {s.e["sure"]*100:.0f} 次，不夠穩。')

def gap(s, net):
    """A month in retirement: how much has to come out of the savings. None = nobody retires in this plan."""
    e = s.e; stop = max((i['end'] for i in e['ins'] if i.get('pay') and i['end'] < e['years']), default=None)
    y = stop if stop is not None else 0 if (s.c.get('age') or 0) >= 60 else None
    if y is None or y >= len(net): return None
    v = net[y]; when = say.when(s, y) if y else '現在'
    return dict(at=y, v=v, text=f'{when}起，每月要從存款拿 {say.big(-v)}。' if v < -5 else f'{when}起，每月的收入夠付一定要付的錢。')

def first(s, F, worst, form):
    """Three things to ask first. The number that is both guessed and heavy goes first."""
    guess = [f for f in F if f['g']]; keys = set(TURN.get(worst['key'], ())) if worst else set(); hit = next((f for f in guess if f['k'] in keys), None); out = []
    if hit: out.append(dict(t=f'{ASK[worst["key"]]}？', w=f'現在是先猜的：{hit["t"]}。{tail(worst["text"])}', key=worst['key']))
    elif worst and worst['key'] in (s.c.get('guess') or []): out.append(dict(t=f'{ASK[worst["key"]]}？', w=f'現在是先猜的。{tail(worst["text"])}', key=worst['key']))
    elif worst: out.append(dict(t=f'{ASK[worst["key"]]}，這個數字準嗎？', w=tail(worst['text']), key=worst['key']))
    elif guess: out.append(dict(t=f'{guess[0]["n"]}，這個數字準嗎？', w=f'現在是先猜的：{guess[0]["t"]}。', key=None))
    elif life(s, form): o = next((o for o in life(s, form) if o['name'] != '退休'), life(s, form)[0]); out.append(dict(t=f'{o["name"]}的時間和價錢，還是一樣嗎？', w=f'現在是 {o["age"]:.0f} 歲，{o["text"]}。', key=None))
    else: out.append(dict(t='每月的收入和花費，還是一樣嗎？', w='沒有一個數字特別影響結果，但是差很多就要重算。', key=None))
    return out+[dict(t='有沒有別的存款、貸款，或公司的退休金？', w='這三樣沒有問過，也沒有算進去。', key=None), dict(t='現在用的是哪一種帳戶？', w='TFSA、RRSP 還是一般帳戶。稅沒有算進去。', key=None)]
def they(t): return t.replace('你', '客戶') if isinstance(t, str) else t      # the adviser reads about the client, not about themself
def tail(t): return t.split('：', 1)[1] if '：' in t else t

def stand(s, row, page, ok, cash):
    """Why this portfolio: what the client would like, what the plan needs, what it can carry. The share of stocks, over everything that is safe enough."""
    W = s.MX[s.ok]; k = W[:, STOCKS].sum(1); lo, hi, me = (int(round(100*float(v))) for v in (k.min(), k.max(), s.MX[row][STOCKS].sum()))
    must = page['living']['kind'] == 'pay'
    need = '沒有一定要付的錢，所以不投資也可以。' if not must else '全部放現金也夠用，不一定要投資。' if lo == 0 else f'股票至少要 {lo}%，才夠用。'
    bear = '沒有一定要付的錢，所以沒有上限。' if not must else f'股票到 {hi}% 都還夠用。' if hi < 100 else '全部放股票也還夠用。'
    return dict(rows=[dict(n='願意', t=they(page['who']['title'])), dict(n='需要', t=need), dict(n='撐得住', t=bear)], stocks=me)

def head(s, page, ok, cash, ask):
    """The one sentence an adviser reads before the meeting."""
    must = page['living']['kind'] == 'pay'; t = they(page['who']['title'])
    if not must: t += '計畫裡沒有一定要付的錢，所以照喜好選就可以。'
    elif cash >= 100*s.e['sure']: t += f'全部放現金，100 種未來裡有 {cash} 種夠用，所以投資多少是喜好，不是需要。'
    else: t += f'但是全部放現金，100 種未來裡{"不到 1 種" if cash < 1 else f"只有 {cash} 種"}夠用，所以需要投資。'
    return dict(title=t, first=ask[0]['t'])

def talked(r):
    """Every question to Ask AI: what was typed, what was understood, what came out."""
    out = []
    for q in r.questions:
        done = q['kind'] == 'change'; out.append(dict(text=q['text'], typed=bool(q.get('typed')), ok=done, said=q.get('said') if done else None, rows=[[x['name'], x['before'], x['after']] for x in q.get('rows') or []] if done else [], say=None if done else q.get('say'), own=bool(q.get('own')), unsafe=bool(q.get('unsafe'))))
    return out

def make(r, page, made, F):
    """page: the last pages, made: what cards.make worked out, F: the client's answers from facts(). Kept on the page side until something changes."""
    s = r.s; row = int(s.ok[s.shown()]); w = s.MX[row]; net = months(s); must = page['living']['kind'] == 'pay'; ok = page['living']['ok']; worst = made['worst']; ask = first(s, F, worst, r.form); person = r.person()
    cash = int((E.fates(S.futures(s.e['years']), CASH, s.e)[1] == 0).mean()*100+1e-9) if must else None; ways, base = cards.ways(s, row) or ([], 0); note = page['weak']
    tests = [dict(t=f'{t}', v=f'{T.chance(base)} → {T.chance(base-g)}') for g, k, t in ways]; every = person.get('每一題') or []; seen = {q['n']: q for q in s.log}; back = {q['n']: q for q in s.doubts}; side = lambda x: x['內容'] if x else ''
    asked = [dict(n=q['題'], a=q['左邊'], b=q['右邊'], got=q['答案'], seen=q['打開看過的頁'], doubt=back[q['題']]['text'] if q['題'] in back else None, reply=back[q['題']].get('reply') if q['題'] in back else None) for q in every]
    who = page['who']; them = dict(who, title=they(who['title']), lines=[they(t) for t in who['lines']], all=[dict(x, note=they(x['note'])) for x in who['all']]); learned = page['why']['learned']; learned = learned and dict(learned, title=they(learned['title']), parts=[dict(p, text=they(p['text'])) for p in learned['parts']]); page = dict(page, who=dict(who, them=them), why=dict(page['why'], learned=learned))
    return dict(must=must, ok=ok, cash=cash, okt=page['living']['title'], who=page['who'], learned=page['why']['learned'], mix=[dict(k=m['k'], name=m['name'], share=m['share'], job=m['job']) for m in page['mix']], me=page['me'], bad=page['bad'], best=page['best'], trouble=page['trouble'], life=life(s, r.form), net=net, age=s.c.get('age') or 0, gap=gap(s, net), dreams=apart(page), together=page['together'], **wanted(s, r.form),
                facts=F, ask=ask[:1]+you.ask(s, r.reason, s.no)+ask[1:], reason=r.reason, head=head(s, page, ok, cash, ask), worst=worst, saving=page['living']['lines'][1:], asked=asked, guess=r.guess[-1] if r.guess else None, talk=talked(r), why=stand(s, row, page, ok, cash), fee=made['mix']['fee'], money=say.big(s.e['money']), lives=dict(end=page['lives']['end'], last=page['lives']['last'], three=page['lives']['three'], when=page['lives']['when']), tests=tests, bars=[dict(name=b['name'], text=b['text'], small=b['small'], warn=b['warn']) for b in page['bars']],
                weak=note, more=page['weak'].get('others') or [], back=page['back_for'], changed=r.changed, sure=round(s.e['sure']*100), mix_all=[[m['name'], m['share']] for m in page['mix']], situation=person['客戶的情況（今天的錢）'])

def told(form):
    """The plan in the client's words, only to see what was changed between two tries."""
    import facts as sheet                                        # facts in this file is another thing
    p = (form or {}).get('plan'); o = {}
    if not p: return o
    stop = S_stop(p); at = lambda k, i: p[k][i][1]; o['可以投資的錢'] = say.big(form['money']); o['現在每月的收入'] = f'{at("income", 0):,.0f} 元'; o['現在每月的生活費'] = f'{at("living", 0):,.0f} 元'
    if stop and (last := sheet.path(p['income'], stop).get('退休前最後一年')): o['退休前最後一年每月的收入'] = last.replace('每月 ', '')+' 元'
    if stop: o['退休'] = f'{stop:.0f} 歲'; o['退休後每月的收入'] = f'{at("income", -1):,.0f} 元'; o['退休後每月的生活費'] = f'{at("living", -1):,.0f} 元'
    for b in p.get('blocks') or []:
        l = b['points']; v = b.get('price') or (l[0][1]*12 if l[1][0] <= l[0][0]+1 else l[0][1]); o[b['name']] = '不算進去' if b.get('off') else f'{l[0][0]:.0f} 歲，{say.big(v)}'+('' if b.get('must') else '，錢不夠時可以不做')
    return o
def diff(old, new):
    a, b = told(old), told(new); return [dict(n=k, a=a.get(k) or '沒有', b=b.get(k) or '沒有') for k in dict.fromkeys([*a, *b]) if a.get(k) != b.get(k)]
