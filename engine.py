"""One model, four steps. Only the client's taps change what the engine believes.
facts   what the client has, earns and must pay -> need line N, and what the money line W does with each portfolio
safety  every must is paid with at least the chance the client asks for (90% to start with)
tastes  two things, learned from the taps: how much the client minds swings (a) and likes yield (c). The chance of the goal counts only if the client gave a goal
solve   among the safe portfolios, the highest: growth - a x swings + c x yield + 1/3 x what is left with bad luck, all in percent a year and never stretched to one client's range. One formula for everyone
The gap above the need line is shown to the client but not scored: safety already looks after what must be paid.
There is one account. All income goes in, all payments come out, and it never goes below 0.
The client may say how much cash there is elsewhere (`other`). It only earns what cash earns and is never invested. Feelings (all four terms of the score) are then about everything the client has. Safety is about the account alone, unless the client lets the other money pay when the account runs short (`other_use`). `other_ready`: it can be had at any time, so it takes the place of the emergency cash. Without it every number is as before."""
import ctypes as C, functools, hashlib, itertools, os, weakref
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool
CORES = int(os.environ.get('IGM_CORES') or min(8, os.cpu_count() or 1))
import numpy as np
import market as M, fast

FIX = 18                                                         # columns of the table before the wishes
TERMS = ['成長', '起伏', '每年配息', '最好有的錢', '運氣差時剩多少', '達到目標的機會']      # the last one only when the client gave a goal
LEARNED = ('成長', '起伏', '每年配息', '達到目標的機會')                  # growth is always 1, the others come from the taps. The rest is the same for everyone
GOAL = .05                                                       # 10 points more chance of the goal is worth half a percent a year, before its weight (our choice)
SOFT = .5                                                        # room above the need line (counted in what is still needed): each .5 more cuts its cost to about a third
WIDTH = np.array([np.log(1.2), np.log(1.2), .10, .02])         # in a question, this much is one full step: 20% money in the end (usual or bad luck), a gap bigger by 10% of the account, 2 points yield
CALM, CALM_TOP = 3, .9                                           # at the start most people are taken to mind the swings of single years only a little, a few very much: weights 0 to .9, a quarter of .9 on average. A lower top would be wrong: then the answers of a fearful client could never be learned
BAD_END = 1/3                                                    # growth that counts = 3/4 the usual one + 1/4 the one with bad luck. Written as usual + 1/3 bad luck, which is the same mix, so the weights on swings and yield keep their meaning. The same for everyone and never asked. Our own choice from made-up people, no outside source: .2 hardly shows the years, much more made the advice worse
OTHER = 8                                                        # columns added at the very end of the table when there is cash elsewhere: growth, swings, yield, bad luck at the end and a bad year of everything together, all the money at the end (log: middle, bad luck), and the chance that the account pays every must without help
NICE = 1.                                                        # how much a sum that would be nice to have counts, also the same for everyone
NO_YIELD, NO_EXTRA = .5, .4                                      # at the start, this share of the possible people do not care about yield, or about the goal, at all
SPARE = 1.1                                                      # spending that can be cut is paid only while there is a tenth more than the need line. Without it the money ends up right on the line, and more spending that can be cut made the musts less safe
CASH = M.GUIDE['cash']-M.MER[3]                                  # what cash earns a year, for the need line
NOISE, CUT = .08, 1.5
STAY = .8                                                        # ask from the current recommendation if that is at least 80% as useful as the best question
FOCUS = {'短期跌': 8, '中途要用錢': 15, '長期多賺': 6, '達到目標': 2, '配息': 4}      # why the client chose -> the column of the table the next question should tell more about
NERVE = [-.35, .35, .7]                                            # the first guess about minding swings, from what the client says they would do in a fall. Weak on purpose, so the questions can overturn it
ANSWERS = ['一定要', '有點想', '不太想', '一定不要', '選了這個', '差不多', '沒有選這個']      # the last three: the page with two pictures and three buttons

@functools.lru_cache(1)
def build_mixes(): v = np.array([c for c in itertools.product(range(11), repeat=6) if sum(c) == 10])/10; v.flags.writeable = False; return v
@functools.lru_cache(1)
def _places(): return {w.tobytes(): i for i, w in enumerate(build_mixes())}
def reserve(client):
    """The least cash to hold today, in money. near: what must be paid in the first year, less the income of that year. sudden: some months of what must be spent. share: a part of everything there is today, only next to `sudden`.
    part = that money as a part of the account, at most all of it. None = nothing is asked for, or cash is refused."""
    a = _cash_parts(client)
    if a is None or not a.sum(0).any(): return None
    near, sudden, share = map(float, a[:, 0]); want = near+sudden+share; return dict(near=near, sudden=sudden, share=share, want=want, part=min(want/client['money'], 1.), cut=want > client['money'])
def _cash_parts(client):
    """The three parts for every year (columns), in the prices of that year. An amount of money, not a part of the account."""
    if client.get('spare_off') or 3 in (client.get('avoid') or []) or not any(client.get(k) for k in ('spare_months', 'spare_near', 'spare_share')): return None
    now = _stretch(client, _musts(client))[::12]; Y = client['years']; due = np.zeros(Y)
    for n in client['needs']:
        if n['must']: due[n['year']-1] += _once(client, n)[n['year']*12-1]
        if n['must'] and _home(n): now = np.maximum(now+home_line(client, n['year'], n['amount'], n['rise'])[::12], 0)
    sudden = client.get('spare_months', 0)*now; left = np.maximum(sudden-client.get('other', 0.)*(1+CASH)**np.arange(Y), 0) if client.get('other_ready') else sudden; return np.array([np.maximum(12*(now-_stretch(client, client['ins'])[::12])+due, 0)*client.get('spare_near', 0.), left, client.get('spare_share', 0.)*client['money']*(1+client.get('grow', 0.))**np.arange(Y)*(left > 0)])
def _first(client):
    """The least cash for every month, or None."""
    a = _cash_parts(client); return None if a is None or not a.any() else np.repeat(a.sum(0), 12)
def today(w, part):
    """How the account is split today: at least this part in cash, the rest keeps its proportions."""
    return w if w[3] >= part-1e-9 else np.r_[w[:3], 0, w[4:]]*(1-part)/(1-w[3])+np.eye(6)[3]*part

# ---------- facts: what each portfolio can do for this client ----------
def _load(*a):
    global _R, _MX, _c, _flow, _what, _base
    _R, _MX, _c, _flow, _what, _base = a

def _grow(R, w, money, flow):
    """Month by month for one mix: G growth of 1, V the money inside, raw the money before the month's unpaid part is dropped (below 0 = that much could not be paid). V itself never goes below 0:
    V = max(0, V*(1+r) + flow). Written without a loop: Z would be the money (counted in today's growth) if it could go below 0, L is how much had to be dropped so far."""
    G = np.cumprod(1+(R @ w.astype('f4')).astype('f8'), 1); Z = money+np.cumsum(flow/G, 1); L = np.maximum(np.maximum.accumulate(-Z, 1), 0.); before = np.c_[np.zeros(len(G)), L[:, :-1]]
    return G, G*(Z+L), G*(Z+before)
def _walk(R, w, money, flow, soft=None, first=None):
    """The fast loops when there are some, see _slow_walk."""
    return fast.walk(np.ascontiguousarray(R, 'f4'), w, money, flow, soft, first) if fast.LIB else _slow_walk(R, w, money, flow, soft, first)
def _slow_walk(R, w, money, flow, soft=None, first=None):
    """_grow, and the money really asked for. soft: the spending that can be cut, what must be left after each month, and the wishes. Each month the musts are paid first, then as much of the soft spending as leaves a tenth more than the need line, then the wishes.
    Without soft spending this is exactly _grow.
    first: the least money in cash, month by month. What the portfolio holds in cash counts towards it. The rest is invested in the same proportions, and when there is less than that, all of it is cash. G is then the growth of everything together, so it differs from one amount of money to another."""
    if first is not None and w[3] < .999:
        cash = R[:, :, 3].astype('f8'); more = (((R @ w.astype('f4')).astype('f8')-cash)/(1-w[3])).T.copy(); base = (1+cash).T.copy(); g = np.empty_like(base); V, raw = np.empty_like(g), np.empty_like(g); out = None if soft is None else np.empty_like(g); v = np.full(len(R), float(money))
        for t in range(len(g)):
            n = v-first[t]; np.minimum(n, (1-w[3])*v, out=n); np.maximum(n, 0, out=n); n /= np.maximum(v, 1e-9); n *= more[t]; n += base[t]; g[t] = n; x = np.multiply(n, v, out=raw[t]); x += flow[t]
            if soft is not None: p = np.minimum(np.maximum(x+soft[2][t]-soft[1][t], 0), soft[0][t]); x -= p; out[t] = flow[t]-p
            v = np.maximum(x, 0, out=V[t])
        return np.cumprod(g.T, 1), V.T, raw.T, flow if soft is None else out.T
    if soft is None: return (*_grow(R, w, money, flow), flow)
    want, keep, wish = soft; up = 1+(R @ w.astype('f4')).astype('f8'); G = np.cumprod(up, 1); g = up.T.copy(); V, raw, out = (np.empty_like(g) for _ in range(3)); v = np.full(len(G), float(money)); room = wish-keep          # month by month, one row a month: quicker
    for t in range(len(g)):
        x = g[t]; x *= v; x += flow[t]; p = x+room[t]; np.maximum(p, 0, out=p); np.minimum(p, want[t], out=p); np.subtract(x, p, out=raw[t]); np.subtract(flow[t], p, out=out[t]); v = np.maximum(raw[t], 0, out=V[t])
    return G, V.T, raw.T, out.T
def _beside(cash, raw, client):
    """The cash elsewhere after each month, and raw with what that money paid. cash: what cash earned each month. Only with `other_use` does it pay, and only what the account could not."""
    g = 1+cash.astype('f8'); o = float(client['other'])
    if not client.get('other_use'): return o*np.cumprod(g, 1), raw
    O, back = np.empty_like(g), raw.copy(); o = np.full(len(g), o)
    for t in range(g.shape[1]): o = o*g[:, t]; pay = np.minimum(np.maximum(-raw[:, t], 0), o); back[:, t] += pay; o = o-pay; O[:, t] = o
    return O, back
def _helped(R, raw, client): return _beside(R[:, :, 3], raw, client)[1] if client.get('other') and client.get('other_use') else raw
def must_part(n): return n['monthly']-min(n.get('less', 0.), n['monthly'])      # less: the part of a spending line that can be cut
def _musts(client): return [{**n, 'monthly': must_part(n)} for n in client['outs']]
def _soft(client):
    if not any(n.get('less') for n in client['outs']): return None
    return _stretch(client, [{**n, 'monthly': min(n.get('less', 0.), n['monthly'])} for n in client['outs']]), _need(client)[1]*SPARE, sum((_once(client, n) for n in wishes(client)), np.zeros(client['years']*12))
def wishes(client): return [n for n in client['needs'] if not n['must']]
def lift(client, n):
    """How much faster than prices one line rises, for every year of the plan (1 = just with prices). pay: a salary, it rises with wages. follow: spending that grows with the raises, up to the last year of salary; from then on only with prices.
    A line that the client drew (shape) is taken as drawn, nothing is added. None = nothing rises faster."""
    up = client.get('ahead', 0.)
    if not up or not (n.get('pay') or n.get('follow')) or n.get('shape'): return None
    y = np.arange(client['years'])
    if n.get('pay'): return (1+up)**y
    last = max((m['end'] for m in client['ins'] if m.get('pay')), default=0); part = client.get('spend_raise', 0.)
    return None if n['start'] >= last or not part else (1+up*part)**np.minimum(y, last-1)
def _stretch(client, lines):
    """Money every month from the start of one year to the end of another, given in today's prices and rising with prices once a year.
    shape: [[year, times the first year], ...], a straight line between the points and level after the last. Without it the amount stays the same.
    flat: a loan, borrowed at the prices of the year it starts, then the same amount every month. once: the whole year in one go, on the day the year starts (a line in the first year: at the end of it, like every other sum)."""
    f = np.zeros(client['years']*12); fixed = np.zeros(len(f)); up = 1+client.get('grow', 0.)          # fixed: money of that year, not of today
    for n in lines:
        a, b = n['start'], min(n['end'], client['years']); y = max(a, 1)
        if a >= client['years']: continue
        if n.get('flat'): n = {**n, 'monthly': n['monthly']*up**a}; to = fixed
        else: to = f
        if n.get('once'): fixed[y*12-1] += 12*n['monthly']*(1. if n.get('flat') else up**y)
        elif n.get('shape'): to[a*12:b*12] += np.repeat(n['monthly']*np.interp(np.arange(a, b)+1, *zip(*n['shape'])), 12)
        elif (r := lift(client, n)) is not None: to[a*12:b*12] += np.repeat(n['monthly']*r[a:b], 12)
        else: to[a*12:b*12] += n['monthly']
    return f*up**(np.arange(len(f))//12)+fixed

# ---------- a house ----------
RATE = .045                                                      # fixed mortgage rate, an assumption that can be changed
class Up(float):
    """How fast the price of a goal rises. home: the mortgage that comes with it, None = just a sum.
    tail: what follows when the goal is a block of the picture. year, amount: when it starts and its first sum; then: the lines paid after it; stops: the lines that end because of it (rent)."""
    home = tail = None
def mortgage(loan, rate, years):
    """Monthly payment of a loan with a fixed rate. The same amount until it is paid off."""
    i = rate/12; return loan/(years*12) if i == 0 else loan*i/(1-(1+i)**(-12*years))
def home_line(client, y, down, up):
    """What a house costs month by month after the down payment at the end of year y: the mortgage, less the rent that is no longer paid. The mortgage never changes, the rent would have risen with prices.
    The price rises with house prices until the day it is bought. A smaller down payment is a smaller house."""
    if up.tail:
        t = up.tail; k = down/t['amount']; d = y-t['year']; move = lambda n, k=1, end=0: {**n, 'monthly': n['monthly']*k, 'start': n['start']+d, 'end': n['end']+end, **({'shape': [[a+d, v] for a, v in n['shape']]} if n.get('shape') else {})}
        return _stretch(client, [move(n, k, d) for n in t['then']])-_stretch(client, [move(n) for n in t['stops'] if n['end'] > n['start']+d])
    h = up.home; f = np.zeros(client['years']*12); f[y*12:(y+h['term'])*12] = mortgage(down*h['loan']*(1+up)**y, h['rate'], h['term'])
    if h['rent']: f[y*12:] -= h['rent']*(1+client.get('grow', 0.))**(np.arange(y*12, len(f))//12)
    return f
def _home(n): return getattr(n.get('rise'), 'home', None)
def _buy(client, f, buys):
    """Take what is bought out of the money line. Returns the months in which a mortgage is due."""
    due = np.zeros(len(f), bool)
    for y, a, up in buys:
        f[y*12-1] -= a*(1+(client.get('rise', 0.) if up is None else up))**y
        if getattr(up, 'tail', None): f -= (more := home_line(client, y, a, up)); due |= more > 0
        elif getattr(up, 'home', None): f -= home_line(client, y, a, up); due[y*12:(y+up.home['term'])*12] = True
    return due
def _once(client, n):
    """One sum at the end of a year. A house that must be bought: at the price of that day, and its mortgage after it."""
    f = np.zeros(client['years']*12); f[n['year']*12-1] = n['amount']
    if n['must'] and _home(n): f[n['year']*12-1] = n['amount']*(1+n['rise'])**n['year']; f += home_line(client, n['year'], n['amount'], n['rise'])
    return f
def _items(client):
    """What is taken out: first everything that must be paid, as one line (all spending and the sums that must be paid), then each wish."""
    return [dict(line=np.maximum(sum((_once(client, n) for n in client['needs'] if n['must']), _stretch(client, _musts(client))), 0), must=True)]+[dict(line=_once(client, n), must=False) for n in wishes(client)]
def _flows(client):
    """The one line of money in (+) and out (-) of the account, month by month: income - spending - sums. Spending that can be cut is not in here, see _soft."""
    f = _stretch(client, client['ins'])
    for i in _items(client): f -= i['line']
    return f
def points(client, must=None):
    """Money the client wants to have at the end of a year, without spending it: [(month, amount)]. must: only the ones that must be there (True), or that would be nice (False)."""
    return [(n['year']*12-1, n['amount']) for n in client.get('keep') or [] if must is None or n['must'] == must]
def _there(V, held): return np.all([V[:, t] >= a-1e-6 for t, a in held], 0)      # in which futures the money is there at every point
def _need(client):
    """The need line just before and just after each month's payments: what it takes, in cash, to pay everything still to come. Worked out backwards and never below 0. The least wanted at the end counts too.
    A point where money must be there lifts the line to at least that amount. It is not a payment: the money is still in the account the day after. A point that would only be nice to have is in the score instead, see terms."""
    held = {}
    for t, a in points(client, True): held[t] = max(a, held.get(t, 0.))
    pay = _items(client)[0]['line']-_stretch(client, client['ins']); before = np.zeros(len(pay)); after = np.zeros(len(pay)); rest = client['floor']; g = (1+CASH)**(1/12)
    for t in range(len(pay)-1, -1, -1): after[t] = rest = max(rest, held.get(t, 0.)); before[t] = max(0., rest+pay[t]); rest = before[t]/g
    return before, after
def need_line(client): return _need(client)[0]
def need_years(client):
    """The need line for the pictures: today, then the end of each year after that year's payments, like the money it is drawn next to."""
    before, after = _need(client); return [float(before[0]), *map(float, after[11::12])]
def _year_cost(client): return np.repeat(_stretch(client, _musts(client)).reshape(-1, 12).sum(1), 12)             # all the usual spending of that year that must be paid
def _later(items):
    """For each item: what is taken out the same day after it. Musts go first, then in the order given."""
    return [sum((k['line'] for k in items[j+1:]), np.zeros(len(items[0]['line']))) for j in range(len(items))]
def _paid(raw, items):
    """Share of futures in which there is enough money for the item every month it is due."""
    out = []
    for i, more in zip(items, _later(items)): m = np.nonzero(i['line'])[0]; out.append((raw[:, m]+more[m] >= -1e-6).all(1).mean())
    return out

def _taken(V, raw, flow): return np.cumsum(np.maximum(-flow, 0)+np.minimum(raw, 0), 1)                     # what was really taken out of the account so far
def scale_of(client, need): return np.maximum(need, _year_cost(client))      # the gap is counted in this: what is still needed, at least that year's spending
def has_need(client): return bool((scale_of(client, _need(client)[1]) > 1e-9).any())
def _gap(V, c):
    """The gap is the money above the need line. g = gap / what is needed, between -1 and 9. Each month costs exp(-g/SOFT): 1 on the line, 7.4 with nothing left, almost 0 far above it.
    Returns the cost averaged over all months and futures (swings cost more than a steady gap of the same size), and the smallest gap in money on the way, 1 future in 10 is worse. Nothing to pay = 0."""
    need = _need(c)[1]; big = scale_of(c, need); m = np.nonzero(big > 1e-9)[0]
    if not len(m): return 0., 0.
    gap = V[:, m]-need[m]; return float(np.exp(np.clip(gap/big[m], -1, 9)/-SOFT).sum()/V.size), np.percentile(gap.min(1), 10)
def _still(R, c, flow):
    """Everything in cash, in the same futures: the money plus what was taken out so far."""
    _, V, raw, flow = _walk(R, np.eye(6)[3], c['money'], flow, _soft(c)); return np.maximum(V+_taken(V, raw, flow), 1.)
SOFT_BLOCK = 4                                                   # with spending that can be cut, this many times more: fewer turns of the loop
BLOCK = 250                                                      # futures worked on at a time, so the numbers stay in the fast memory of the chip. Changes the speed, not the result
def _slow_row(R, w, c, flow, items, still, keep=False):
    """The same as _row, in Python only. Used without a compiler, and by the tests to check the fast one."""
    m = np.arange(11, len(flow), 12); parts = []; need = _need(c)[1]; big = scale_of(c, need); hold = points(c, True); marks = points(c); due = np.nonzero(big > 1e-9)[0]; first = _first(c); full = []; both = []; later = _later(items); when = [np.nonzero(i['line'])[0] for i in items]; soft = _soft(c)
    size = BLOCK*(SOFT_BLOCK if soft is not None else 1 if first is None else 2)
    for a in range(0, len(R), size):
        cut = slice(a, a+size); G, V, raw, out = _slow_walk(R[cut], w, c['money'], flow, soft, first)
        if first is not None and w[3] < .999: v = np.c_[np.full(len(V), float(c['money'])), V[:, :-1]]; full.append(np.clip((1-first/np.maximum(v, 1e-9))/(1-w[3]), 0, 1).mean(1))      # how much of what the portfolio would invest is invested
        fall = (1-G/np.maximum(np.maximum.accumulate(G, 1), 1)).max(1)      # how far the investments fall; money put in or taken out does not count
        year = G[:, m]/np.c_[np.ones(len(G)), G[:, m[:-1]]]-1; worth = np.maximum(V+_taken(V, raw, out), 1.); ratio = worth/still[cut]; gap = V[:, due]-need[due] if len(due) else None
        if c.get('other'):                                        # everything together: the account, and the cash elsewhere
            alone = (raw[:, when[0]]+later[0][when[0]] >= -1e-6).all(1); cash = R[cut][:, :, 3]; O, helped = _beside(cash, raw, c); out = out if soft is not None else np.broadcast_to(out, raw.shape); had = np.c_[np.full(len(V), float(c['money'])), V[:, :-1]]; o = np.c_[np.full(len(V), float(c['other'])), O[:, :-1]]
            up = np.where(had+o > 1, (had*G/np.c_[np.ones(len(G)), G[:, :-1]]+o*(1+cash))/np.maximum(had+o, 1), 1+cash); A = np.cumprod(up, 1); raw = helped
            both.append((A[:, -1], A[:, m]/np.c_[np.ones(len(A)), A[:, m[:-1]]]-1, had.sum(1), (had+o).sum(1), (V+O)[:, -1]+_taken(V, raw, out)[:, -1], (V+O)[:, -1], alone))
        parts.append((np.maximum(V[:, -1], 1.), fall, year, G[:, -1], ratio[:, -1], ratio.min(1), *((np.exp(np.clip(gap/big[due], -1, 9)/-SOFT).sum(1), gap.min(1)) if len(due) else (np.zeros(len(G)),)*2), worth[:, -1], *((raw[:, k]+more[k] >= -1e-6).all(1) for k, more in zip(when, later)), *(V[:, t] for t, _ in marks)))
        if hold: parts[-1] = (*parts[-1][:9], parts[-1][9] & _there(V, hold), *parts[-1][10:])
    names = ('end', 'fall', 'year', 'grown', 'last', 'worst', 'cost', 'least', 'total'); cols = [np.concatenate(v) for v in zip(*parts)]; got = dict(zip(names, cols)); got.update(paid=cols[9:9+len(items)], mark=cols[9+len(items):], full=np.concatenate(full) if full else None)
    if both: got.update(zip(('A', 'Ay', 'had', 'all', 'kept', 'rest', 'alone'), (np.concatenate(v) for v in zip(*both))))
    return _sum_up(got, w, c, flow, keep)
def _sum_up(g, w, c, flow, keep):
    """From one number for each future to one row of the table."""
    end, fall, year, last, least = (g[k] for k in ('end', 'fall', 'year', 'last', 'least')); marks = points(c); due = has_need(c); pays = [v.mean() for v in g['paid']]; put = c['money']+np.maximum(flow, 0).sum()
    share = float(g['full'].mean()) if g['full'] is not None else 1.
    row = [np.log(np.median(end)), np.log(np.percentile(end, 10)), (end >= c['goal']).mean(), -np.percentile(fall, 80), w @ M.YIELD if share == 1 else share*(w @ M.YIELD)+(1-share)*M.YIELD[3], (end < c['floor']).mean(),
            np.log(g['grown']).mean()/c['years'], np.percentile(fall, 95), year.std(), np.percentile(year, 10), (year < 0).mean(), pays[0], np.log(np.median(last)), np.log(np.percentile(last, 10)), np.percentile(g['worst'], 5)-1, float(g['cost'].sum()/(len(end)*len(flow))), np.percentile(least, 10) if due else 0., np.log(np.percentile(g['total'], 10)/put)/c['years']-np.log(1+c.get('grow', 0.)), *pays[1:], *(v for (_, a), h in zip(marks, g['mark']) for v in ((h >= a-1e-6).mean(), np.percentile(h, 10)))]
    if c.get('other'):
        A, y, had, all_, kept, rest, alone = (g[k] for k in ('A', 'Ay', 'had', 'all', 'kept', 'rest', 'alone')); part = had.sum()/all_.sum(); rest = np.maximum(rest, 1.)
        row += [np.log(A).mean()/c['years'], y.std(), part*row[4]+(1-part)*M.YIELD[3], np.log(max(np.percentile(kept, 10), 1.)/(put+c['other']))/c['years']-np.log(1+c.get('grow', 0.)), np.percentile(y, 10), np.log(np.median(rest)), np.log(np.percentile(rest, 10)), alone.mean()]
    return (row, end.astype('f4')) if keep else row
def _plan(R, c, flow, items, still, slim=0):
    """Everything about the client that the fast loops need. The same for every portfolio."""
    need = _need(c)[1]; big = scale_of(c, need); return fast.plan(R, c['money'], flow, _soft(c), _first(c), still=still, need=need, big=big, due=(big > 1e-9).astype('u1'), steep=SOFT, items=len(items), when=np.array([i['line'] != 0 for i in items], 'u1'), later=np.array(_later(items), 'f8'), marks=len(points(c)), mark=np.array([t for t, _ in points(c)], np.int_), other=int(bool(c.get('other'))), use=int(bool(c.get('other_use'))), elsewhere=float(c.get('other', 0.)), slim=slim)
def _paths(p, R, w, c):
    g = fast.paths(p, w, R @ w.astype('f4')); g['paid'] = [v.astype(bool) for v in g['paid']]
    for (t, a), v in zip(points(c), g['mark']):
        if (t, a) in points(c, True): g['paid'][0] = g['paid'][0] & (v >= a-1e-6)
    if p.first is None or w[3] >= .999: g['full'] = None
    g['year'], g['Ay'] = np.asfortranarray(g['year']), np.asfortranarray(g['Ay'])      # numpy adds in the order of memory: keep the old order, so the last digit is the same
    return g
def _row(R, w, c, flow, items, still, keep=False, plan=None):
    if fast.LIB is None: return _slow_row(R, w, c, flow, items, still, keep)
    if plan is None: R, still = np.ascontiguousarray(R), np.ascontiguousarray(still); plan = _plan(R, c, flow, items, still)
    return _sum_up(_paths(plan, R, w, c), w, c, flow, keep)
def _one(i): return _row(_R, _MX[i], _c, _flow, _what, _base)
def _both(i): return _row(_R, _MX[i], _c, _flow, _what, _base, True)
def _basic(R, w, client, f, k, more, soft, hold):
    """Only what the safety check looks at (columns 3, 5 and 11 of simulate, the rest is 0). Same formulas. Stops as soon as too many futures have failed for it to pass: the chances given back then are too good, but the answer (does not pass) is certain."""
    got = []; most = (1-client.get('sure', .9)+1e-9)*len(R); bad = np.zeros(2)
    for a in range(0, len(R), BLOCK):
        G, V, raw, _ = _walk(R[a:a+BLOCK], w, client['money'], f, soft, _first(client)); raw = _helped(R[a:a+BLOCK], raw, client); got.append(((1-G/np.maximum(np.maximum.accumulate(G, 1), 1)).max(1), np.maximum(V[:, -1], 1.) < client['floor'], (raw[:, k]+more[k] >= -1e-6).all(1) & (_there(V, hold) if hold else True))); bad += got[-1][1].sum(), (~got[-1][2]).sum()
        if bad.max() > most: out = np.zeros(FIX); out[[5, 11]] = bad[0]/len(R), 1-bad[1]/len(R); return out
    fall, low, paid = (np.concatenate(v) for v in zip(*got)); out = np.zeros(FIX); out[[3, 5, 11]] = -np.percentile(fall, 80), low.mean(), paid.mean(); return out
def _load_basics(cases, W): global _cases, _W; _cases = [(R[:, :c['years']*12], c, _flows(c), np.nonzero(_items(c)[0]['line'])[0], _later(_items(c))[0], _soft(c), points(c, True)) for R, c in cases]; _W = W
def _do_basic(t): R, *rest = _cases[t[0]]; return _basic(R, _W[t[1]], *rest)
def _fast_basic(p, w, hold, client):
    """_basic with the fast loops, 512 futures at a time."""
    N = p.N; o = {k: np.empty(N) for k in ('end', 'fall')}; o.update(mark=np.empty((max(p.marks, 1), N)), paid=np.empty((p.items, N), 'u1'), alone=np.empty(N, 'u1')); q = fast.copy(p, w[3]); most = (1-client.get('sure', .9)+1e-9)*N; bad = np.zeros(2); out = np.zeros(FIX); w = w.astype('f4')
    if w[3] >= .999: q.first = None
    R = p.hold['R']; paid = np.empty(N, bool); r = np.empty((N, p.T), 'f4')
    for a in range(0, N, 512):
        b = min(a+512, N); r[a:b] = R[a:b] @ w; fast.run(q, r, a, b, o); paid[a:b] = o['paid'][0, a:b]
        for (_, v), h in zip(hold, o['mark']): paid[a:b] &= h[a:b] >= v-1e-6
        bad += (o['end'][a:b] < client['floor']).sum(), (~paid[a:b]).sum()
        if bad.max() > most: out[[5, 11]] = bad[0]/N, 1-bad[1]/N; return out
    out[[3, 5, 11]] = -np.percentile(o['fall'], 80), (o['end'] < client['floor']).mean(), paid.mean(); return out
def _basic_plans(cases):
    """One plan for each (futures, client). Only what must be paid counts."""
    out = []
    for R, c in cases:
        R = np.ascontiguousarray(R[:, :c['years']*12]); hold = points(c, True); out.append((fast.plan(R, c['money'], _flows(c), _soft(c), _first(c), items=1, when=np.array([i['line'] != 0 for i in _items(c)[:1]], 'u1'), later=np.array(_later(_items(c))[:1], 'f8'), marks=len(hold), mark=np.array([t for t, _ in hold], np.int_), other=int(bool(c.get('other'))), use=int(bool(c.get('other_use'))), elsewhere=float(c.get('other', 0.)), slim=1), hold, c))
    return out
def any_basic(R, client, W):
    """Whether at least one of the portfolios W passes. Stops at the first one."""
    if not fast.LIB: return None
    (p, hold, c), = _basic_plans([(R, client)]); one = lambda w: bool(_keeps(_fast_basic(p, w, hold, c)[None], c)[0])
    with ThreadPoolExecutor(CORES) as pool:
        for a in range(0, len(W), 64):
            if any(list(pool.map(one, W[a:a+64]))): return True
    return False
def basics(cases, W):
    """The safety columns of the portfolios W for several (futures, client) at once."""
    if fast.LIB:
        plans = _basic_plans(cases); jobs = [(p, w) for p in plans for w in W]; one = lambda t: _fast_basic(t[0][0], t[1], t[0][1], t[0][2])
        if len(jobs) < 8: out = [one(t) for t in jobs]
        else:
            with ThreadPoolExecutor(CORES) as pool: out = [v for v in pool.map(one, jobs)]
        return np.array(out).reshape(len(cases), len(W), -1)
    jobs = [(n, i) for n in range(len(cases)) for i in range(len(W))]
    if len(jobs) < 500: _load_basics(cases, W); out = [_do_basic(t) for t in jobs]
    else:
        with Pool(initializer=_load_basics, initargs=(cases, W)) as p: out = p.map(_do_basic, jobs, chunksize=20)
    return np.array(out).reshape(len(cases), len(W), -1)

def _simulate(r, MX, c, flow, items, still, tick, ends):
    """The table with the fast loops: threads that share one copy of the futures."""
    r, still = np.ascontiguousarray(r), np.ascontiguousarray(still); p = _plan(r, c, flow, items, still); one = lambda w: _row(r, w, c, flow, items, still, ends, p); out = []
    if len(MX) < 8: out = [one(w) for w in MX]
    else:
        with ThreadPoolExecutor(CORES) as pool:
            jobs = [pool.submit(lambda part: [one(w) for w in part], MX[a:a+16]) for a in range(0, len(MX), 16)]
            try:
                for j in jobs:
                    out += j.result()
                    if tick: tick(len(out)/len(MX))
            except BaseException: pool.shutdown(wait=False, cancel_futures=True); raise      # nobody waits for it any more
    return (np.array([v[0] for v in out]), np.array([v[1] for v in out])) if ends else np.array(out)
def simulate(R, MX, client, tick=None, ends=False, slow=False):
    """client: money, years, ins and outs (monthly, start, end in years, today's prices), needs (year, amount, must), goal, floor.
    Columns: 0 middle end (log), 1 bad end (log), 2 chance of the goal, 3 -deep fall, 4 yield, 5 chance of missing the floor, 6 growth a year (mean log), 7 rare deep fall (1 in 20 is deeper), 8 swings (spread of yearly returns),
    9 a bad year (the worst of ten), 10 chance of a losing year, 11 chance of paying every must, next to all cash in the same future: 12 middle end (log), 13 bad end (log), 14 the worst moment on the way (1 in 20 is worse; -.2 = a fifth less than all cash), 15 the cost of little room above the need line, 16 the smallest gap in money (1 in 10 is worse), 17 the money at the end with bad luck (1 in 10 is worse, what was taken out counted in), next to the money put in, in today's prices, as growth a year (log).
    Then the chance of each wish, and for each point where money should be there: the chance, and the money then with bad luck.
    tick: called with 0 to 1 while it runs. ends: also give back the money at the end in every future, so that another goal needs no new run. slow: month by month even when it could go year by year."""
    if not ends and not slow and (T := quick(R, MX, client, tick)) is not None: return T
    r = R[:, :client['years']*12]; f = _flows(client); a = (r, MX, client, f, _items(client), _still(r, client, f))
    if fast.LIB: return _simulate(*a, tick, ends)
    if len(MX) < 400 and not ends: _load(*a); return np.array([_one(i) for i in range(len(MX))])
    out = []
    with Pool(initializer=_load, initargs=a) as p:
        for v in p.imap(_both if ends else _one, range(len(MX)), chunksize=30):
            out.append(v)
            if tick and len(out) % 30 == 0: tick(len(out)/len(MX))
    return (np.array([v[0] for v in out]), np.array([v[1] for v in out])) if ends else np.array(out)

# ---------- the same table, a year at a time ----------
_made = {}                                                       # futures -> what they are made of: see market.pieces
def made_of(R, get):
    """Tell the engine which pieces of history these futures are made of. Checked before it is used."""
    _made[id(R)] = (weakref.ref(R, lambda _, k=id(R): _made.pop(k, None)), functools.lru_cache(1)(get))
def _cut(R):
    r = _made.get(id(R))
    if not fast.YEARS or r is None or r[0]() is not R: return None
    s, X = r[1](); k = np.arange(0, len(R), 97)
    if s.shape != (len(R), R.shape[1]//12) or not np.array_equal(X[s[k]].reshape(len(k), -1, 6), R[k]): return None
    return np.ascontiguousarray(s.T, 'u2'), X
def _simple(c): return _first(c) is None and not c.get('other') and len(_items(c)) == 1
def _years(at, c, S, slim):
    f = _flows(c); need = _need(c)[1]; big = scale_of(c, need); hold = points(c); want, keep, wish = _soft(c) or (np.zeros(len(f)),)*3; a = dict(at=at, flow=fast.f8(f), need=fast.f8(need), want=fast.f8(want), room=fast.f8(wish-keep), due=(big > 1e-9).astype('u1'), when=(_items(c)[0]['line'] != 0).astype('u1'), mark=np.array([t//12 for t, _ in hold], np.int_))
    p = fast.Years(N=at.shape[1], Y=len(at), S=S, money=float(c['money']), marks=len(hold), slim=slim, **{k: v.ctypes.data for k, v in a.items()}); p.hold = a; return p
def _money(p, back):
    N = p.N; W, took, least = np.empty((3, N)); paid = np.empty(N, 'u1'); mark = np.empty((max(p.marks, 1), N)); fast.YEARS.years(C.byref(p), back.ctypes.data, *(v.ctypes.data for v in (W, took, least, paid, mark))); return W, took, least, paid.astype(bool), mark
def _sorted_at(v, q):
    """The q-th percent of numbers that are in order already, the way numpy works it out."""
    x = (v.shape[-1]-1)*(q/100); i = int(x); t = x-i; a, b = v[..., i], v[..., min(i+1, v.shape[-1]-1)]; d = b-a; return b-d*(1-t) if t >= .5 else a+d*t
def _middle(v): n = v.shape[-1]; return (v[..., (n-1)//2]+v[..., n//2])/2
def _back(X, w): return np.ascontiguousarray(X @ w.astype('f4'))
_own = {}                                                        # what belongs to the futures and the portfolio only: never changes with the client
OWN = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'own.npz')      # worked out beforehand by make_own.py
def own_stamp(): h = os.path.dirname(os.path.abspath(__file__)); return hashlib.sha256(b''.join(open(os.path.join(h, n), 'rb').read() for n in ('years.c', 'market.py'))).hexdigest()
def _falls(at, back, fall, grown, G): fast.YEARS.falls(at.shape[1], len(at), len(G), at.ctypes.data, back.ctypes.data, fall.ctypes.data, grown.ctypes.data, G.ctypes.data)      # the names keep the numbers in memory while the loop runs
def owns(at, X, MX, tick=None):
    """Columns 3, 6, 7, 8, 9 and 10 of simulate for each portfolio."""
    out = np.empty((len(MX), 6)); Y, N = at.shape; count = np.bincount(at.ravel(), minlength=len(X)); fall, grown = np.empty((2, N)); G = np.empty(len(X))
    for i, w in enumerate(MX):
        _falls(at, _back(X, w), fall, grown, G); year = G-1; o = np.argsort(year); v = year[o]; upto = np.cumsum(count[o]); x = (N*Y-1)*.1; k = int(x); t = x-k; a, b = (v[np.searchsorted(upto, j, 'right')] for j in (k, k+1)); d = b-a; m = (count*year).sum()/(N*Y)
        s = np.sort(fall); out[i] = -_sorted_at(s, 80), np.log(grown).mean()/Y, _sorted_at(s, 95), np.sqrt((count*(year-m)**2).sum()/(N*Y)), b-d*(1-t) if t >= .5 else a+d*t, (count*(year < 0)).sum()/(N*Y)
        if tick and i % 64 == 63: tick(i/len(MX))
    return out
def _owned(at, X, MX, tick=None):
    """The same, kept: all portfolios of the list are worked out once for each number of years."""
    all_ = build_mixes(); Y = len(at)
    if Y not in _own:
        if os.path.exists(OWN):
            with np.load(OWN) as z:
                if str(z['stamp']) == own_stamp() and f'y{Y}' in z.files: _own[Y] = z[f'y{Y}']
        if Y not in _own: _own[Y] = owns(at, X, all_, tick)
    if len(MX) == len(all_) and np.array_equal(MX, all_): return _own[Y]
    k = [_places().get(w.tobytes()) for w in MX]; return owns(at, X, MX) if None in k else _own[Y][k]
def quick(R, MX, client, tick=None):
    """The table of simulate(), about ten times as fast, for the clients the page can make. Columns 14 and 15 are left out (nan), nothing on the page looks at them, see slow_part. None = it can not be done this way."""
    cut = _cut(R)
    if cut is None or not _simple(client) or client['goal'] or R.shape[1] != client['years']*12: return None
    at, X = cut; c = client; Y = c['years']; f = _flows(c); hold = points(c); put = c['money']+np.maximum(f, 0).sum(); base = _still(R, c, f)[:, -1]; p = _years(at, c, len(X), 0); own = _owned(at, X, MX, tick and (lambda v: tick(v/2))); need = has_need(c); T = np.full((len(MX), FIX+2*len(hold)), np.nan); up = np.log(1+c.get('grow', 0.))
    def some(a):
        n = min(a+16, len(MX))-a; got = [_money(p, _back(X, w)) for w in MX[a:a+n]]; W, took, least = (np.stack([g[k] for g in got]) for k in range(3)); paid = np.stack([g[3] for g in got])
        for k, (t, v) in enumerate(hold):
            h = np.stack([g[4][k] for g in got]); T[a:a+n, FIX+2*k] = (h >= v-1e-6).mean(1); T[a:a+n, FIX+2*k+1] = _sorted_at(np.sort(h, 1), 10)
            if client['keep'][k]['must']: paid &= h >= v-1e-6
        end = np.maximum(W, 1.); worth = np.maximum(W+took, 1.); T[a:a+n, 5] = (end < c['floor']).mean(1); T[a:a+n, 11] = paid.mean(1); last = np.sort(worth/base, 1); end.sort(1); worth.sort(1)
        for j, v in ((0, np.log(_middle(end))), (1, np.log(_sorted_at(end, 10))), (12, np.log(_middle(last))), (13, np.log(_sorted_at(last, 10))), (17, np.log(_sorted_at(worth, 10)/put)/Y-up)): T[a:a+n, j] = v
        T[a:a+n, 16] = _sorted_at(np.sort(least, 1), 10) if need else 0.
    with ThreadPoolExecutor(CORES) as pool:
        jobs = [pool.submit(some, a) for a in range(0, len(MX), 16)]
        try:
            for i, j in enumerate(jobs):
                j.result()
                if tick and i % 8 == 0: tick(i/len(jobs))
        except BaseException: pool.shutdown(wait=False, cancel_futures=True); raise
    T[:, 2] = 1.; T[:, 4] = MX @ M.YIELD; T[:, [3, 6, 7, 8, 9, 10]] = own; return T
def _quick_basics(at, X, c, W):
    """What _fast_basic gives, a year at a time: the whole chance, also when it is too small."""
    p = _years(at, c, len(X), 1); hold = points(c); N = p.N
    def one(w):
        r, G = _back(X, w), np.empty(len(X)); end, _, _, paid, mark = _money(p, r); fall, grown = np.empty((2, N)); _falls(at, r, fall, grown, G); out = np.zeros(FIX)
        for k, (t, v) in enumerate(hold):
            if c['keep'][k]['must']: paid &= mark[k] >= v-1e-6
        out[[3, 5, 11]] = -_sorted_at(np.sort(fall), 80), (np.maximum(end, 1.) < c['floor']).mean(), paid.mean(); return out
    with ThreadPoolExecutor(CORES) as pool: return np.array(list(pool.map(one, W)))

def ready_mixes(avoid=()):
    """A few ready-made mixes for the yardstick: (share of stocks in tenths, or None for all cash, weights). Refused assets are replaced or left out."""
    ok = [i not in avoid for i in range(6)]; stock = [i for i in (0, 1) if ok[i]] or [i for i in (4, 5) if ok[i]][:1]; safe = [i for i in (2, 3) if ok[i]][:1]; out = []
    for s in range(11):
        if (s and not stock) or (s < 10 and not safe): continue
        w = np.zeros(6)
        if s: w[stock] = s/10/len(stock)
        if s < 10: w[safe] = 1-s/10
        out.append((s, w))
    if ok[3] and safe != [3]: out.append((None, np.eye(6)[3]))
    return out
def story(R, w, client, buys=()):
    """What one portfolio does on the way: the money at the end of each year (rows: 1 in 10 is lower, middle; high: 1 in 10 is higher), the chance of ever falling more than a fifth from the top, and the usual longest time below an old top (years).
    cut: for spending that can be cut, the chance that it ever is, and the share of it that is paid (usual, 1 in 10 is lower). None = there is no such spending.
    Falls are of the investments, money paid out does not count. buys: what is bought on top, as in Goals."""
    r = R[:, :client['years']*12]; f = _flows(client)
    _buy(client, f, buys)
    soft = _soft(client); G, V, _, out = _walk(r, w, client['money'], f, soft, _first(client)); top = np.maximum(np.maximum.accumulate(G, 1), 1); under = G < top*(1-1e-9); run = np.zeros(len(G)); longest = np.zeros(len(G))
    for m in range(G.shape[1]): run = (run+1)*under[:, m]; longest = np.maximum(longest, run)
    cut = None
    if soft: paid = f-out; cut = [float((paid < soft[0]-1e-6).any(1).mean()), *map(float, np.percentile(paid.sum(1)/soft[0].sum(), [50, 10]))]
    return dict(cut=cut, left=np.maximum(np.percentile(V[:, 11::12], [10, 50], axis=0), 1.), high=np.maximum(np.percentile(V[:, 11::12], 90, axis=0), 1.), fifth=float(((1-G/top).max(1) > .2).mean()), under=float(np.median(longest))/12)
def fates(R, w, client, buys=()):
    """Every future walked with one portfolio, for the moving pictures: the money at the end of each year (first column: today), and the year in which something that must be paid, or must still be there, first is not (0 = never). The same test as columns 5 and 11 of simulate. Also the growth of the investments, year by year."""
    c = without_goals(client); r = R[:, :c['years']*12]; f = _flows(c); must = _items(c)[0]['line'] != 0; must |= _buy(c, f, buys); must = np.nonzero(must)[0]
    G, V, raw, _ = _walk(r, w, c['money'], f, _soft(c), _first(c)); raw = _helped(R, raw, c); lost = np.zeros(raw.shape, bool); lost[:, must] = raw[:, must] < -1e-6
    for y, _, _ in buys: lost[:, y*12-1] |= raw[:, y*12-1] < -1e-6
    for t, a in points(c, True): lost[:, t] |= V[:, t] < a-1e-6
    lost[:, -1] |= V[:, -1] < c['floor']-1e-6; year = np.where(lost.any(1), lost.argmax(1)//12+1, 0); g = np.hstack([np.ones((len(G), 1)), G[:, 11::12]])
    return np.hstack([np.full((len(V), 1), float(c['money'])), V[:, 11::12]]), year, g[:, 1:]/g[:, :-1]-1
def tightest(R, w, client):
    """The year in which one portfolio usually has the least above the need line, in the futures around the unlucky tenth."""
    c = client; f = _flows(c); need = _need(c)[1]; due = np.nonzero(scale_of(c, need) > 1e-9)[0]
    if not len(due): return c['years']
    V = _walk(R[:, :c['years']*12], w, c['money'], f, _soft(c), _first(c))[1]; gap = V[:, due]-need[due]; least = gap.min(1); order = np.argsort(least); n = len(order); some = order[n//20:3*n//20]; return int(np.median(due[gap[some].argmin(1)])//12)+1
def without_goals(client):
    """The client the portfolios are chosen for: a goal (a big sum or a monthly cost nobody needs to live on) is not in it, so it never changes the need line, the score or which portfolios are left."""
    outs = [o for o in client['outs'] if not (o.get('extra') and o.get('less'))]+[{**{k: v for k, v in o.items() if k != 'less'}, 'monthly': must_part(o)} for o in client['outs'] if o.get('extra') and o.get('less') and must_part(o) > 0]
    return {**client, 'outs': outs, 'needs': [n for n in client['needs'] if n['must']]}
class Goals:
    """The chances of buying what the client would like, with one portfolio. Two of them for each goal: buy = there is enough money in that year; both = and after buying, everything that must be paid is still paid to the end.
    Amounts are in today's prices and rise by `rise` a year until they are bought. Several goals are bought together, so no money is counted twice."""
    def __init__(self, R, w, client):
        self.c = without_goals(client); self.w = w; self.R = R[:, :client['years']*12]; self.flow = _flows(self.c); self.soft = _soft(self.c); self.first = _first(self.c); self.must = np.nonzero(_items(self.c)[0]['line'])[0]; self.hold = points(self.c, True)
    def price(self, y, a, up=None): return a*(1+(self.c.get('rise', 0.) if up is None else up))**y      # up: its own rise, for a house
    def chance(self, buys, more=0., until=0):
        """buys: [(year, amount) or (year, amount, its own rise)]. more: put in this much more every month up to the end of year `until`."""
        f = self.flow.copy(); f[:until*12] += more
        due = _buy(self.c, f, [(*b, None)[:3] for b in buys]); must = np.union1d(self.must, np.nonzero(due)[0]) if due.any() else self.must
        _, V, raw, _ = _walk(self.R, self.w, self.c['money'], f, self.soft, self.first); raw = _helped(self.R, raw, self.c); buy = (raw[:, [b[0]*12-1 for b in buys]] >= -1e-6).all(1); good = buy & (raw[:, must] >= -1e-6).all(1)
        if self.hold: good &= _there(V, self.hold)
        return float(buy.mean()), float(good.mean())
    def ways(self, y, a, sure, first=(), up=None):
        """The smallest change of one thing that lifts `both` to `sure`: save more a month until then, buy later, or buy something cheaper. first: the goals that come before it and are bought too. None = it is sure enough already."""
        good = lambda buys, *k: self.chance([*first, *buys], *k)[1] >= sure-1e-9; Y = self.c['years']
        if good([(y, a, up)]): return None
        def least(ok, n):                                        # smallest step from 1 to n that works, when more steps never hurt
            if n < 1 or not ok(n): return None
            lo, hi = 0, n
            while hi-lo > 1: m = (lo+hi)//2; lo, hi = (lo, m) if ok(m) else (m, hi)
            return hi
        q = 1000. if a >= 20000 else 100.; save = least(lambda k: good([(y, a, up)], 100.*k, y), int(np.ceil(a/y/12/100))+20); less = least(lambda k: good([(y, a-q*k, up)]), int(np.ceil(a/q))-1)
        return dict(save=None if save is None else 100.*save, later=next((z for z in range(y+1, Y+1) if good([(z, a, up)])), None), cheaper=None if less is None else a-q*less)

MORE = .10                                                       # the question about a goal is asked only when 1 more future in 10 makes it
def bolder_for(R, MX, talk, client, buys):
    """A portfolio with more swings that makes a goal much more likely: (its place in talk.ok, chance now, chance then), or None. Only from the portfolios the need rule left, so what must be paid stays as sure.
    Looks at the best few of each size of swings. Of those that reach most of what can be won, the one that fits the tastes best."""
    F = talk.f['table'][talk.ok]; s = talk.p() @ talk.S; rec = talk.recommend(); up = np.nonzero(F[:, 8] > F[rec, 8]*1.1)[0]
    if not len(up): return None
    chance = lambda j: Goals(R, MX[talk.ok[j]], client).chance(buys)[1]; now = chance(rec)
    if now > 1-MORE: return None
    size = np.minimum(((F[up, 8]-F[up, 8].min())/max(np.ptp(F[up, 8]), 1e-9)*10).astype(int), 9); few = np.concatenate([(g := up[size == k])[np.argsort(-s[g])[:3]] for k in range(10)]); got = np.array([chance(j) for j in few])
    if got.max() < now+MORE: return None
    fit = got >= now+max(MORE, .7*(got.max()-now)); j = few[np.where(fit, s[few], -9).argmax()]; return int(j), now, float(got[list(few).index(j)])
def recovery(R, w, fall):
    """Usual years from the day the investments are down this much until the old top is back. R must be long: only falls in its first half count, so there is time left to see the end. None = usually not within what R shows, or too few falls to say."""
    G = np.cumprod(1+(R @ w.astype('f4')).astype('f8'), 1); top = np.maximum(np.maximum.accumulate(G, 1), 1); hit = (G <= top*(1-fall))[:, :G.shape[1]//2]; out = []
    for i in np.nonzero(hit.any(1))[0]: m = hit[i].argmax(); up = np.nonzero(G[i, m:] >= top[i, m])[0]; out.append(up[0]/12 if len(up) else np.inf)
    return float(np.median(out)) if len(out) >= 20 and np.isfinite(np.median(out)) else None
def rehearsal(R, w, fall, back):
    """One real stretch out of the simulated futures, month by month from the old top (= 1) until the top is back: the one that comes closest to this fall and this many years to recover."""
    G = np.cumprod(1+(R @ w.astype('f4')).astype('f8'), 1); G = np.c_[np.ones(len(G)), G]; top = np.maximum.accumulate(G, 1); best = (9., None)
    for i in np.nonzero((G <= top*(1-.9*fall))[:, :G.shape[1]//2].any(1))[0]:
        m = (G[i] <= top[i]*(1-.9*fall)).argmax(); a = int((G[i] == top[i, m]).argmax()); up = np.nonzero(G[i, m:] >= top[i, m])[0]
        if not len(up): continue
        z = m+up[0]; deep = 1-G[i, a:z+1].min()/top[i, m]; off = abs(deep-fall)/fall*3+(abs((z-m)/12-back)/max(back, 1) if back else 0)
        if off < best[0]: best = off, G[i, a:z+1]/top[i, m]
    return None if best[1] is None else [float(v) for v in best[1]]
def seen(F): return F[:, [0, 1, 16, 4]]                          # the numbers a client chooses between: usual end, bad luck end, smallest gap, yield
def steps(D, money): return D*[1, 1, 1/money, 1]/WIDTH           # the same, in full steps
HIGH = [5]                                                       # emerging markets, held at most `cap`
def allowed(MX, client):
    ok = MX[:, HIGH].sum(1) <= client.get('cap', 1.)+1e-9
    return ok & (MX[:, client['avoid']].sum(1) == 0) if client.get('avoid') else ok
def _keeps(F, client, fall=True):
    miss = 1-client.get('sure', .9)+1e-9; ok = (F[:, 5] <= miss) & (1-F[:, 11] <= miss)
    return ok & (-F[:, 3] <= client.get('max_fall', 1.)) if fall else ok
def filter_feasible(F, client, MX):
    """Row numbers of the portfolios that pay all the musts and keep the least wanted at the end, each with the chance the client asks for, keep the client's limit on falls and the cap on emerging markets, and hold nothing the client refuses."""
    return np.where(_keeps(F, client) & allowed(MX, client))[0]

PRESS = {'low': '報酬每年少 1%', 'long': '錢要多用 5 年', 'price': '物價每年漲 3%'}
def pressed(R, longer, W, client, only=('low', 'long', 'price')):
    """The same check on worse days: 1% a year less return, 5 more years (whatever goes on until the last year goes on), prices up 3% a year. Returns, for each one in `only`, which of the portfolios W still pass. longer: futures 5 years longer."""
    Y = client['years']; on = lambda k: [{**n, 'end': Y+5} if n['end'] == Y else n for n in client[k]]; more = {**client, 'years': Y+5, 'ins': on('ins'), 'outs': on('outs')}; dear = {**client, 'grow': max(client.get('grow', 0.), .03)}
    if _simple(client) and R.shape[1] == Y*12 and (cut := _cut(R)) and (far := _cut(longer) if 'long' in only else True):
        way = dict(low=lambda: (cut[0], cut[1]-np.float32(.01/12), client), long=lambda: (*far, more), price=lambda: (*cut, dear)); return {k: _keeps(_quick_basics(*way[k](), W), way[k]()[2]) for k in only}
    days = dict(low=(R[:, :Y*12]-np.float32(.01/12), client), long=(longer, more), price=(R, dear)); days = {k: days[k] for k in only}; return {k: _keeps(F, c) for (k, (_, c)), F in zip(days.items(), basics(list(days.values()), W))}
def light(R, longer, F, client, MX):
    """green: all cash pays every must, on worse days too. yellow: it does so only on normal days, or only an invested portfolio does. red: none does.
    Also the worse days that break it: for all cash if cash is enough on normal days, otherwise the ones on which no passing portfolio is left."""
    ok = filter_feasible(F, client, MX)
    if not len(ok): return 'red', [], False
    cash = bool(_keeps(F, client, fall=False)[(MX[:, 3] > .999).argmax()])
    if cash: weak = [k for k, v in pressed(R, longer, np.eye(6)[3:4], client).items() if not v.any()]; return 'yellow' if weak else 'green', weak, True
    o = np.argsort(-np.minimum(F[ok, 11], 1-F[ok, 5]), kind='stable'); few = np.unique(np.r_[o[:40], o[::max(1, len(o)//40)]]); out = pressed(R, longer, MX[ok[few]], client)      # the most promising ones first, all of them only if those fail
    left = [k for k, v in out.items() if not v.any()]
    if len(few) < len(ok) and left: out.update(pressed(R, longer, MX[np.delete(ok, few)], client, left))
    return 'yellow', [k for k, v in out.items() if not v.any()], False

def gap_card(R, MX, F, client):
    """Nothing is reachable: the smallest single change that makes at least one portfolio work. None = that change alone is not enough.
    Keys: out0_monthly = spend less, in0_monthly = earn more, in0_end = earn longer, need0_amount and need0_year = a smaller or later sum (amount 0 = do without it)."""
    may = allowed(MX, client); needs = client['needs']; Y = client['years']
    cand = np.where(may & ((MX*5 % 1 < 1e-9).all(1) | np.isin(np.arange(len(MX)), np.argsort(-np.where(may, F[:, 11]+.1*(1-F[:, 5]), -99))[:60])))[0]; cand = cand[-F[cand, 3] <= client.get('max_fall', 1.)]
    # Growth, and the value of 1 a month so far, at the end of each year (column 0 = today). From these every change of money in or out is quick to check.
    gr = np.ones((len(cand), len(R), Y+1), 'f4' if Y > 20 else 'f8'); one = np.zeros_like(gr)
    for m, i in enumerate(cand): G = np.cumprod(1+(R[:, :Y*12] @ MX[i].astype('f4')).astype('f8'), 1); gr[m, :, 1:] = G[:, 11::12]; one[m, :, 1:] = np.cumsum(1/G, 1)[:, 11::12]
    miss = 1-client.get('sure', .9)+1e-9; cg = np.c_[np.ones(len(R)), np.cumprod(1+R[:, :Y*12, 3].astype('f8'), 1)[:, 11::12]] if client.get('other') and client.get('other_use') else None      # growth of cash, for the money elsewhere
    def works(**k):
        c = {**client, **k}; f = _flows(c); items = _items(c); held = {}; [held.update({t: max(a, held.get(t, 0.))}) for t, a in points(c, True)]; must = items[0]['line']; more = _later(items)[0]; rate, lump = f[10::12], f[11::12]-f[10::12]                 # the same amount every month of a year, plus a sum at its end
        stops = [y for y in range(1, Y+1) if y == Y or lump[y-1] or (y*12-1) in held or rate[y] != rate[y-1] or (must[y*12-2] > 0) != (must[y*12] > 0)]; good = np.ones(gr.shape[:2], bool); have = float(c['money']); last = 0; o = None if cg is None else np.full(gr.shape[:2], float(c['other']))
        for y in stops:
            r = rate[y-1]
            if must[last*12] and r > 0: good &= have*gr[:, :, last]+more[last*12] >= -1e-6                # money comes in during this stretch, so its start is the tight spot
            have = have+r*(one[:, :, y]-one[:, :, last])+lump[y-1]/gr[:, :, y]
            if o is not None: pay = np.minimum(np.maximum(-have*gr[:, :, y], 0), o*cg[:, y]); have = have+pay/gr[:, :, y]; o = o-pay/cg[:, y]      # what the account cannot pay comes from elsewhere
            if must[last*12:y*12].any(): good &= have*gr[:, :, y]+more[y*12-1] >= -1e-6
            have = np.maximum(have, 0.)
            if y*12-1 in held: good &= have*gr[:, :, y] >= held[y*12-1]-1e-6
            last = y                # the account never goes below 0
        ok = ((np.maximum(have*gr[:, :, Y], 1.) < c['floor']).mean(1) <= miss) & (1-good.mean(1) <= miss)
        if not ok.any(): return False
        r = R[:, :Y*12]; base = _still(r, c, f); o = np.where(ok)[0]; return any(_keeps(np.array([_row(r, MX[cand[m]], c, f, items, base)]), c)[0] for m in o[np.argsort(-good[o].mean(1))][:8])            # check the answer with the full formula
    def least(change, lo, hi, step):                             # smallest move from lo towards hi that works
        n = int(round((hi-lo)/step))
        if n < 1 or not works(**change(lo+n*step)): return None
        a, b = 0, n
        while b-a > 1: m = (a+b)//2; a, b = (a, m) if works(**change(lo+m*step)) else (m, b)
        return lo+b*step
    swap = lambda kind, j, **k: {kind: [{**n, **k} if i == j else n for i, n in enumerate(client[kind])]}; up = lambda v, q: float(np.ceil(v/q)*q); out = {}
    for j, n in enumerate(client['outs']): out[f'out{j}_monthly'] = least(lambda v: swap('outs', j, monthly=v), up(n['monthly'], 100), 0, -100)
    for j, n in enumerate(client['ins']): out[f'in{j}_monthly'] = least(lambda v: swap('ins', j, monthly=v), n['monthly'], n['monthly']+10000, 100); out[f'in{j}_end'] = least(lambda v: swap('ins', j, end=int(v)), n['end'], Y, 1) if n['end'] < Y else None
    out['floor'] = least(lambda v: dict(floor=v), up(client['floor'], 1000), 0, -1000) if client['floor'] else None
    for j, n in enumerate(needs): out[f'need{j}_amount'] = least(lambda v: swap('needs', j, amount=v), up(n['amount'], 1000 if n['amount'] >= 20000 else 100), 0, -1000 if n['amount'] >= 20000 else -100); out[f'need{j}_year'] = next((y for y in range(n['year']+1, Y+1) if works(**swap('needs', j, year=y))), None)
    for j, n in enumerate(client.get('keep') or []):
        if n['must']: q = 1000 if n['amount'] >= 20000 else 100; out[f'keep{j}_amount'] = least(lambda v: swap('keep', j, amount=v), up(n['amount'], q), 0, -q); out[f'keep{j}_year'] = next((y for y in range(n['year']+1, Y+1) if works(**swap('keep', j, year=y))), None)
    fine = may & _keeps(F, client, fall=False); out['max_fall'] = float(np.ceil(-F[fine, 3].max()*100)/100) if fine.any() and 'max_fall' in client else None
    free = np.where(_keeps(F, client) & allowed(MX, {**client, 'cap': 1.}))[0]; out['cap'] = float(MX[free][:, HIGH].sum(1).min()) if len(free) else None
    # the chance the best portfolio can give, if the client accepts less certainty
    v = float(np.floor(np.where(may & (-F[:, 3] <= client.get('max_fall', 1.)), np.minimum(1-F[:, 5], F[:, 11]), 0).max()*100+1e-6)/100); out['sure'] = v if v >= .5 else None
    return out

# ---------- the model ----------
def facts(client, R, MX, tick=None, table=None):
    """Everything that follows from the client's numbers. Change one number and all of it is worked out again."""
    return dict(client=client, N=need_line(client), table=simulate(R, MX, client, tick) if table is None else table)
NEAR = .02                                                       # first pay what is needed: only portfolios this close to the best chance are left to choose from. 6 to 20 times what two such chances differ by luck in 2,000 futures
OKAY = .70                                                       # below this the plan does not hold. From here to the certainty the client asks for it may go on, with a warning. Our own choice, like the 90
def surest(F): return np.minimum(F[..., 11], 1-F[..., 5])        # the chance that everything that must be paid or held is
TOP = 3                                                          # search() looks around the best three
def search(R, client):
    """The highest surest() of all allowed portfolios without working all of them out: first a wide net (steps of 20%, about 250 of 3,003), then the neighbours of the best three (10% moved from one asset to another) as long as that still finds a better one.
    Portfolios that differ little give nearly the same result, so the good ones lie together. Compared with the whole table in test_model.py."""
    MX = build_mixes(); ok = allowed(MX, client); at = _places(); got = {}; new = np.where(ok & (np.abs(MX*5-np.round(MX*5)) < 1e-6).all(1))[0]; best = -1.
    while len(new):
        got.update(zip(map(int, new), np.nan_to_num(surest(simulate(R, MX[new], client))))); top = sorted(got, key=got.get)[-TOP:]; now = max(got.values())
        if now <= best or now >= 1: break
        best = now; near = set()
        for i in top:
            for a, b in itertools.permutations(range(6), 2):
                if MX[i, a] > .05: w = np.round(MX[i]*10); w[a] -= 1; w[b] += 1; near.add(at[(w/10).tobytes()])
        new = np.array(sorted(j for j in near if ok[j] and j not in got), int)
    return max(got.values(), default=0.)
def safety(f, MX):
    """The portfolios to choose from: safe enough, and hardly less sure than the surest one. With plenty of money that is nearly all of them, near the need line only the steady ones."""
    F, c = f['table'], f['client']; ok = filter_feasible(F, c, MX)
    if not len(ok): ok = np.where(allowed(MX, c) & (-F[:, 3] <= c.get('max_fall', 1.)) & (surest(F) >= OKAY-1e-9))[0]      # none is sure enough: the best ones, if they come near
    if not len(ok): return ok
    p = surest(f['table'][ok]); return ok[p >= p.max()-NEAR-1e-9]
def level(best, sure=.9): return 'green' if best >= sure-1e-9 else 'yellow' if best >= OKAY-1e-9 else 'red'
def zone(light, calm): return 3 if light == 'red' else 1 if calm else 2      # 1: all cash is enough. 2: only an invested portfolio is. 3: nothing is
def cash_card(R, MX, F, client):
    """What to change so that all cash is enough: the smallest single changes. Also how far cash goes with nothing changed (years, sure enough), and the share of the spending that cash can carry."""
    i = int((MX[:, 3] > .999).argmax()); w = MX[i]; c = {**client, 'avoid': [], 'cap': 1., 'max_fall': 1.}; out = {k: v for k, v in gap_card(R, MX[i:i+1], F[i:i+1], c).items() if k not in ('sure', 'cap', 'max_fall')}
    f = _flows(c); items = _items(c); r = R[:, :c['years']*12]; _, V, raw, _ = _walk(r, w, c['money'], f, _soft(c)); raw = _helped(r, raw, c); line, later = items[0]['line'], _later(items)[0]; fine = np.logical_and.accumulate((line == 0) | (raw+later >= -1e-6), 1).mean(0) >= c.get('sure', .9)
    months = len(fine) if fine.all() else int(fine.argmin()); works = lambda q: bool(_keeps(simulate(R, MX[i:i+1], {**c, 'outs': [{**n, 'monthly': n['monthly']*q, **({'less': n['less']*q} if n.get('less') else {})} for n in c['outs']]}), c)[0]); lo, hi = 0., 1.
    if not c['outs'] or not works(0.): lo = None
    else:
        for _ in range(8): m = (lo+hi)/2; lo, hi = (m, hi) if works(m) else (lo, m)
    return out, months, lo
def terms(f, safe):
    """The terms of the score for each safe portfolio, higher = better, as fractions a year (.01 = 1% a year). Nothing is stretched to a client's own range, so what hardly differs hardly counts.
    Growth next to all cash in the same futures would only take the same number off every portfolio, so plain growth is used.
    Bad luck: the money at the end that 1 future in 10 is below, as growth a year. For steady growth it is about growth - 1.28 * swings / sqrt(years), so this is where the number of years comes in: the swings of one year look the same after 5 and after 30."""
    F = f['table'][safe]; c = f['client']; grow, swing, pays, bad = whole(F, c)[:, :4].T if c.get('other') else F[:, [6, 8, 4, 17]].T      # with cash elsewhere the feelings are about everything together
    return np.stack([grow, -swing, pays, _missing(F, c), bad, F[:, 2]*GOAL*(c['goal'] > 0)], 1)
def whole(F, c): return F[..., -OTHER:]                            # everything together, only when there is cash elsewhere
def _missing(F, c):
    """What is missing with bad luck in the years the client would like to have some money, as a share a year. Once it is all there, more does not count."""
    nice = [(n, F[:, FIX+len(wishes(c))+2*j+1]) for j, n in enumerate(c.get('keep') or []) if not n['must']]
    return np.mean([np.log(np.clip(v/n['amount'], .01, 1))/n['year'] for n, v in nice], 0) if nice else np.zeros(len(F))
def total(f, safe, tastes):
    """The total score of each safe portfolio (columns) for each set of weights (rows, in the order of TERMS; growth always counts 1)."""
    return np.atleast_2d(tastes) @ terms(f, safe).T
def solve(f, safe, tastes, belief=None):
    """The place in `safe` of the best portfolio. With several sets of weights: the best on average, each set counted by how much we believe it."""
    U = total(f, safe, tastes); U = U/np.maximum(np.ptp(U, 1), 1e-9)[:, None]; return int((U.mean(0) if belief is None else belief @ U).argmax())

# ---------- tastes: learned from the taps ----------
sig = lambda z: 1/(1+np.exp(-np.clip(z, -30, 30)))
EVEN = .6                                                        # "about the same": the two are closer than this, in NOISE
def three(gap): z = gap/NOISE; a, c = sig(z-EVEN), sig(-z-EVEN); return np.stack([a, 1-a-c, c], -1)     # chance of each of the 3 buttons: the new one, about the same, the old one
def grades(gap):                                                 # chance of each of the 4 buttons, given how much better the new one is
    z = gap/NOISE; a, b, c = sig(z-CUT), sig(z), sig(z+CUT); return np.stack([a, b-a, c-b, 1-c], -1)

STEP = (.05, .05, .01, .005)                                     # what a person can clearly see: 5% more money at the end, with usual and with bad luck, 1 point in a bad year, half a point of yield
def clear(F, money, a, b):
    """How many clear steps a is better than b: usual end, bad luck end, a bad year, yield. The last axis."""
    e = np.maximum(np.exp(F[:, :2]), .01*money); r = lambda k: (e[a, k]-e[b, k])/np.maximum(e[a, k], e[b, k])/STEP[k]
    return np.stack([r(0), r(1), (F[a, 9]-F[b, 9])/STEP[2], (F[a, 4]-F[b, 4])/STEP[3]], -1)
def fair(F, money, a, b):
    """Is this worth asking? Each side is clearly better in something the page shows, and where one side ends with more than twice the money, the other side is better by 3 steps in something else."""
    u = clear(F, money, a, b); twice = 1/2/STEP[0]; other = u[..., 1:]
    return (u.max(-1) >= 1) & (u.min(-1) <= -1) & ((u[..., 0] <= twice) | (other.min(-1) <= -3)) & ((u[..., 0] >= -twice) | (other.max(-1) >= 3))
VIEWS = {'short': (0, 1), 'long': (0, 1), 'pay': (0, 2)}         # each question shows one kind of picture: the first years of the investments, all the money at the end, or what is paid every year. The terms of the formula that such a picture shows
FEAR = .2, .6                                                    # swings on a short picture weigh exp(N(.2, .6)) times as much as they do for this person in the middle, on a long one as much less. Not the same for everyone, so it is learned too. Our own choice: a prior that only allowed "short is scarier" was clearly worse for people for whom it is not
FIRM, LEAST_Q, MOST_Q = 1., 5, 10                                # the questions stop when the recommendation is expected to be this close to the best one (in points of the score's range), after at least and at most so many. From made-up clients: about 8 questions, 1.4 points off on average, against 2.1 with 5 fixed ones
class Talk:
    """What is learned from the taps: the weights of the terms of one formula."""
    def __init__(self, f, ok, seed=0, n=3000):
        self.way = grades; self.rng = r = np.random.default_rng(seed); self.f = f; self.ok = ok; W = self.tastes = np.ones((n, 6)); W[:, 1] = CALM_TOP*r.uniform(0, 1, n)**CALM; W[:, 2] = r.uniform(0, 1, n)*(r.random(n) >= NO_YIELD); W[:, 3] = NICE*bool(points(f['client'], False)); W[:, 4] = BAD_END; W[:, 5] = np.exp(r.normal(0, 1, n))*(r.random(n) >= NO_EXTRA)*(f['client']['goal'] > 0)
        X = terms(f, ok); U = W @ X.T; size = np.maximum(np.ptp(U, 1), 1e-9)[:, None]; self.S = U/size; self.X, self.size = X, size; self.far = np.exp(np.random.default_rng([seed, 7]).normal(*FEAR, n)); self.lp = np.zeros(n) if f['client'].get('nerve') is None else NERVE[f['client']['nerve']]*(W[:, 1]-W[:, 1].mean())/W[:, 1].std(); self.asked = []
        top = np.unique(self.S.argmax(1)); self.pool = np.unique(np.r_[top, self.rng.choice(len(ok), min(250, len(ok)), replace=False)])
    def seen_as(self, view):
        """The weights with which each possible person judges this kind of picture."""
        W = self.tastes[:, VIEWS[view]].copy()
        if view != 'pay': W[:, 1] *= self.far if view == 'short' else 1/self.far
        return W
    def left(self):
        """How far from their best portfolio the recommendation is expected to be, in points."""
        p = self.p(); return 100*float(p @ self.S.max(1)-(p @ self.S).max())
    def views(self):
        """What may be asked next: first one of each kind, then the yield or whichever of short and long came up less often, so that the two can teach each other."""
        n = {v: sum(q[2] == v for q in self.asked if len(q) > 2) for v in VIEWS}; new = [v for v in VIEWS if not n[v]]
        if new: return new[:1]
        return ['pay']+[v for v in ('short', 'long') if n[v] == min(n['short'], n['long'])]
    def tells(self, view, Q, apart=1.25):
        """The pairs with a real price in this kind of picture. short: more growth for clearly more swings. long: more at the end for less with bad luck, because bolder is often better in both and then everybody would pick it. pay: more every year for less at the end."""
        F = self.f['table'][self.ok]; a, b = Q.T; d = F[a]-F[b]; g = self.X[a, 0]-self.X[b, 0]; v = np.maximum(F[:, 8], 1e-4); far = np.maximum(v[a]/v[b], v[b]/v[a])
        if view == 'pay': good = (g*d[:, 4] < 0) & (d[:, 0]*d[:, 4] < 0) & (np.abs(d[:, 4]) >= .007)
        else: good = (g*d[:, 8] > 0) & (far >= apart)
        if view == 'long': good &= (d[:, 0]*d[:, 1] < 0) & (np.abs(d[:, 0]) >= .05) & (np.abs(d[:, 1]) >= .03)
        gone = {q[:2] if q[2:] == (view,) else None for q in self.asked}; return Q[good & np.array([(x, y) not in gone and (y, x) not in gone for x, y in Q.tolist()], bool)]
    def next_picture(self, apart=1.25):
        """(pair, view): the question with one kind of picture that is expected to improve the recommendation most. None = there is nothing left to ask. apart: for the first one, the two swing at least so many times as much, or are the furthest there is."""
        p = self.p(); now = self.recommend(); Sk = self.S[:, self.pool]; Q0 = np.r_[np.c_[self.pool, np.full(len(self.pool), now)], self.rng.choice(self.pool, (200, 2))]; Q0 = Q0[Q0[:, 0] != Q0[:, 1]]; some = self.rng.choice(len(p), 400, p=p)
        def best(views):
            top = (-1., None, None)
            for view in views:
                Q = self.tells(view, Q0, apart)
                if not len(Q) and apart > 1.25 and view == 'short' and len(Q := self.tells(view, Q0)): v = self.f['table'][self.ok, 8]; r = np.abs(np.log(np.maximum(v[Q[:, 0]], 1e-4)/np.maximum(v[Q[:, 1]], 1e-4))); Q = Q[r >= r.max()-1e-9]
                if not len(Q): continue
                W = self.seen_as(view); D = (self.X[Q[:, 0]]-self.X[Q[:, 1]])[:, VIEWS[view]]; pr = np.maximum(three(W[some] @ D.T/self.size[some]), 1e-9); m = pr.mean(0); T = np.argsort((m*np.log(m)).sum(-1)-(pr*np.log(pr)).sum(-1).mean(0))[:24]      # the 24 that tell most, from a sample of the people
                pr = three(W @ D[T].T/self.size); gain = sum(((p[:, None]*pr[:, :, y]).T @ Sk).max(1) for y in range(3)); k = int(gain.argmax())
                if gain[k] > top[0]: top = float(gain[k]), tuple(int(v) for v in Q[T[k]]), view
            return top[1:]
        got = best(self.views()); return got if got[0] else best(VIEWS)
    def firm(self, most=MOST_Q): n = len(self.asked); return n >= most or n >= LEAST_Q and self.left() <= FIRM
    def p(self): p = np.exp(self.lp-self.lp.max()); return p/p.sum()
    def recommend(self): return int((self.p() @ self.S).argmax())            # the same as solve(f, ok, tastes, p())
    def next_question(self, focus=None, own=None, apart=1.25):
        """The pair (new, now) whose answer is expected to improve the recommendation most, and by how much. apart: only pairs that look different, one side swings so many times as much or pays a point more dividend; the first question asks for more. focus: what the client just gave as a reason. Among the questions that are nearly as useful, the one that tells most about it; nothing else changes."""
        p, S, now = self.p(), self.S, self.recommend()
        Q = np.r_[np.c_[self.pool, np.full(len(self.pool), now)], self.rng.choice(self.pool, (200, 2))] if own is None else np.c_[self.pool, np.full(len(self.pool), own)]      # own: everything next to the client's own pick
        Q = Q[[a != b and not any(q[:2] in ((a, b), (b, a)) for q in self.asked) for a, b in map(tuple, Q)]]
        if len(Q): Q = Q[fair(self.f['table'][self.ok], self.f['client']['money'], Q[:, 0], Q[:, 1])]      # nothing is asked where one side wins everything the client can see
        if not len(Q): return None, 0.
        v = np.maximum(self.f['table'][self.ok, 8], 1e-4); d = self.f['table'][self.ok, 4]; far = np.maximum(v[Q[:, 0]]/v[Q[:, 1]], v[Q[:, 1]]/v[Q[:, 0]]); see = far >= apart
        if apart < 2: see |= np.abs(d[Q[:, 0]]-d[Q[:, 1]]) >= .01
        elif not see.any(): see = far >= far.max()-1e-9           # nothing is that far apart: the furthest there is
        Q = Q[see]
        if not len(Q): return None, 0.                            # nothing left that the client could tell apart
        pr = self.way(S[:, Q[:, 0]]-S[:, Q[:, 1]]); m = np.tensordot(p, pr, 1)
        info = -(m*np.log(m+1e-12)).sum(-1)+p @ (pr*np.log(pr+1e-12)).sum(-1); T = np.argsort(-info)[:60]; Sk = S[:, self.pool]
        gain = sum(((p[:, None]*pr[:, T, y]).T @ Sk).max(1) for y in range(pr.shape[-1]))-(p @ Sk).max(); g = gain+1e-6*info[T]
        if focus in FOCUS: v = self.f['table'][self.ok, FOCUS[focus]]; b = int(np.where(g >= STAY*g.max(), np.abs(v[Q[T, 0]]-v[Q[T, 1]]), -1).argmax()); return tuple(int(v) for v in Q[T[b]]), float(gain.max())
        b = int(g.argmax()); here = Q[T, 1] == now
        if here.any() and g[here].max() >= STAY*g[b]: b = int(np.where(here, g, -9).argmax())
        return tuple(int(v) for v in Q[T[b]]), float(gain[b])
    def ahead(self, pair, view=None, X=None):
        """How much more each possible person likes the first of the two. view: only this kind of picture was shown, so nothing else is judged. X: the terms of the two as they were shown, when the page showed them with a changed case."""
        if view: a, b = X if X is not None else self.X[list(pair)]; return self.seen_as(view) @ (a-b)[list(VIEWS[view])]/self.size[:, 0]
        if X is not None: return (self.tastes @ (X[0]-X[1]))/self.size[:, 0]
        return self.S[:, pair[0]]-self.S[:, pair[1]]
    def update(self, pair, y, view=None, X=None):
        d = self.ahead(pair, view, X); self.lp += np.log((grades(d)[:, y] if y < 4 else three(d)[:, y-4])+1e-9); self.asked.append((*pair, view) if view else tuple(pair))

def calmer_bolder(talk):
    """Beside the recommendation: the best one with at least a fifth less swings, and the best one with a fifth more swings and more money in the end. None = there is none."""
    s = talk.p() @ talk.S; F = talk.f['table'][talk.ok]; i = talk.recommend(); best = lambda m: int(np.where(m, s, -9).argmax()) if m.any() else None
    return best(F[:, 8] <= .8*F[i, 8]), best((F[:, 8] >= 1.2*F[i, 8]) & (F[:, 0] > F[i, 0]))
CLOSE = 4.                                                       # our own choice: how far from the client's preference a portfolio may be to be offered
SPREAD = .10; OFFERS = 4                                         # how different the portfolios must be inside, and how many are offered at most
def distance(talk):
    """How far each portfolio is from what the client was heard to want: over the possible people, the average of how much score each would lose against their own best one, times 100. Even the best portfolio has a distance, because the people do not agree."""
    return 100*(talk.p() @ (talk.S.max(1, keepdims=True)-talk.S))
def similar(talk, MX, base=None, most=None):
    """The portfolios closest to the client's preference, as places in ok, the best first and then by distance.
    1 the limit: a distance of CLOSE at most. 2 the spread: the one that is least like those already taken, until OFFERS or until nothing differs by 10 points. The best one is always there.
    base: what to start from, when it is not the one with the highest score. most: the largest swings, after "too bumpy"."""
    d = distance(talk); F = talk.f['table'][talk.ok]; W = MX[talk.ok]; i = talk.recommend() if base is None else int(base); out = [i]
    left = np.flatnonzero((d <= CLOSE+1e-9) & (np.abs(W-W[i]).sum(1)/2 >= SPREAD-1e-9) & (F[:, 8] <= (np.inf if most is None else max(most, F[i, 8]))))
    while len(out) < OFFERS and len(left):
        D = np.abs(W[left][:, None]-W[out][None]).sum(2)/2; k = max(range(len(left)), key=lambda k: (round(float(D[k].min()), 6), round(float(D[k].sum()), 6), -float(d[left[k]])))
        if D[k].min() < SPREAD-1e-9: break
        out.append(int(left[k]))
    return [i]+sorted(out[1:], key=lambda j: d[j])
