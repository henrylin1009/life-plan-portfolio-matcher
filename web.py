"""The same conversation as a web page on this computer only. Run: python3 web.py   (opens the browser; Control + C stops it)
Demo only, not investment advice. Made-up numbers only."""
import functools, hashlib, http.server, json, os, secrets, sys, threading, time, urllib.parse, webbrowser
from collections import OrderedDict
import numpy as np
import market as M, engine as E, words as T, session as S, ai, cards, film, gate, say, spans, learn, probe, record, ending, askai, lang, report, you, carry, facts
HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = ['#4f9d88', '#1f5b4e', '#9cc3ea', '#c3b3ee', '#ffb629', '#f2a9c9']      # one colour for each asset, the same on every screen
CLOUD = bool(os.environ.get('IGM_CLOUD'))                           # online: a password, limits, and work only while a request is waiting
KEEP = int(os.environ.get('IGM_ROOMS', 3))                                                         # talks held in memory; each needs up to about 80 MB
BUSY = threading.Lock()                                          # one simulation at a time
BIG = threading.Semaphore(1 if CLOUD else 4)                    # pictures take much memory for a moment: online one at a time
ROOMS = OrderedDict(); ROOMS_LOCK = threading.Lock()
class Stop(Exception): pass

class Job:
    """The big table for one set of numbers. It can start before the client presses the button, and is kept for a while: the goal, the certainty and the limits can change without a new run."""
    def __init__(self, c, key): self.c = c; self.key = key; self.whole = False; self.part = 0.; self.over = threading.Event(); self.table = self.ends = None; self.waiting = 0; self.dropped = self.bad = False; threading.Thread(target=self.work, daemon=True).start()
    def tick(self, v):
        self.part = v
        if self.dropped: raise Stop
    def work(self):
        try:
            with BUSY:
                self.tick(0.); Y = self.c['years']; MX = E.build_mixes(); may = self.under(MX); got = example(self.key); R = S.futures(Y); F, ends = (got, None) if got is not None else E.simulate(R, MX[may], self.c, self.tick, ends=True) if self.c['goal'] else (E.simulate(R, MX[may], self.c, self.tick), None); self.table = np.full((len(MX), F.shape[1]), np.nan); self.table[may] = F; self.ends = None if ends is None else np.zeros((len(MX), ends.shape[1]), ends.dtype)
                if ends is not None: self.ends[may] = ends
                self.whole = bool(may.all()); self.part = 1.
            if not CLOUD: S.futures(Y+5); S.futures(35)
        except Stop: self.bad = True
        except Exception as e: print('計算出錯：', type(e).__name__, file=sys.stderr); self.bad = True
        self.over.set()
    def under(self, MX): return E.allowed(MX, {**self.c, 'avoid': []})
    def fill(self):
        """The portfolios above the limit too. Only needed when nothing holds: then the page may say that a higher limit would help."""
        with BUSY:
            if self.whole: return
            MX = E.build_mixes(); rest = ~self.under(MX); R = S.futures(self.c['years']); self.table[rest], more = E.simulate(R, MX[rest], self.c, ends=True) if self.ends is not None else (E.simulate(R, MX[rest], self.c), None); self.whole = True
            if self.ends is not None: self.ends[rest] = more
    def with_goal(self, goal):
        F = self.table.copy(); F[:, 2] = 1. if self.ends is None else (self.ends >= goal).mean(1); return F
READY = os.path.join(HERE, 'example.npz')
def stamp(): return hashlib.sha256(b''.join(open(os.path.join(HERE, n), 'rb').read() for n in ('engine.py', 'market.py', 'fast.c', 'years.c'))).hexdigest()
@functools.lru_cache(1)
def kept():
    """The tables of the example clients, worked out beforehand by make_example.py. Not used when the code has changed since."""
    if not os.path.exists(READY): return {}
    with np.load(READY) as z: return {str(k): z[f'table{i}'] for i, k in enumerate(z['keys'])} if str(z['stamp']) == stamp() else {}
def example(key): return kept().get(key)
JOBS = OrderedDict(); JOBS_LOCK = threading.Lock(); PLAIN = OrderedDict()
def settle(c):
    """The cash that is kept must never make a plan fail. Look first, and quickly, whether any portfolio passes with it. If none does, leave it out before the big table is made, so the table is made once."""
    e = E.without_goals(c)
    if E.reserve(e) is None: return c
    k = json.dumps(e, sort_keys=True, default=float)
    if k not in PLAIN:
        MX = E.build_mixes(); PLAIN[k] = E.any_basic(S.futures(e['years']), e, MX[E.allowed(MX, e)])
        while len(PLAIN) > 50: PLAIN.popitem(last=False)
    return {**c, 'spare_off': True} if PLAIN[k] is False else c
def job_for(c, wait=False):
    """The job for these numbers, a new one if there is none. Jobs nobody waits for any more are stopped."""
    c = E.without_goals(c); k = json.dumps([c[n] for n in ('money', 'years', 'ins', 'outs', 'needs', 'keep', 'floor', 'grow')]+[c.get(n, 0) for n in ('spare_months', 'spare_near', 'spare_share', 'spare_off', 'other', 'other_ready', 'other_use')]+[3 in c['avoid'], c.get('cap', 1.), bool(c['goal'])])
    with JOBS_LOCK:
        j = JOBS.pop(k, None)
        if j is None or j.bad or j.dropped: j = Job(c, k)
        JOBS[k] = j; j.waiting += wait
        for n, o in list(JOBS.items())[:-1]:
            if not o.waiting and (not o.over.is_set() or len(JOBS) > (3 if o.ends is not None else 30)): o.dropped = True; del JOBS[n]
    return j

class Room:
    """One talk. state: working, gap, question, result or error."""
    def __init__(self, client, like=None): self.like = like; self.id = secrets.token_urlsafe(12); self.lock = threading.Lock(); self.film = threading.Lock(); self.tries = self.board = None; self.cards = {}; self.pairs = {}; self.texts = {}; self.ailock = threading.Lock(); self.chat = []; self.form = None; self.doubt = self.reason = None; self.hints = {}; self.told = {}; self.questions = []; self.offers = []; self.early = {}; self.guess = []; self.changed = []; self.known = (None, None); self.free = False; self.begin(client)
    def begin(self, client): self.pairs = {}; self.texts = {}; self.hints = {}; self.told = {}; self.cards = {}; self.doubt = None; self.client = client; self.s = None; self.state = 'working'; self.part = 0.; self.stage = 'mixes'; self.dropped = False; threading.Thread(target=self.work, daemon=True).start()
    def tick(self, v):
        self.part = max(self.part, v)                             # it can run twice, see below, and never goes back
        if self.dropped: raise Stop
    def work(self):
        try:
            while True:
                self.client = settle(self.client); job = job_for(self.client, True)
                try:
                    while not job.over.wait(.1): self.tick(job.part)
                finally:
                    with JOBS_LOCK:
                        job.waiting -= 1
                        if self.dropped and not job.waiting and not job.over.is_set(): job.dropped = True      # nobody wants it any more
                if job.bad: raise RuntimeError
                table = job.with_goal(self.client['goal']); c = E.without_goals(self.client)
                if E.reserve(c) and not len(E.filter_feasible(table, c, E.build_mixes())): self.client = {**self.client, 'spare_off': True}; continue      # what must be paid comes first: cash that is kept never makes a plan fail
                if not len(E.filter_feasible(table, c, E.build_mixes())): job.fill(); table = job.with_goal(self.client['goal'])
                break
            self.tick(1.); s = S.Session(self.client, like=self.like); good = s.run(self.tick, table, lambda v: setattr(self, 'stage', v))
            with self.lock: self.s = s; self.move() if good and (s.zone == 1 or self.like) else setattr(self, 'state', 'gap')
            if len(s.ok) and not self.like and not CLOUD: threading.Thread(target=lambda: (tried(self), painted(self)), daemon=True).start()      # ready before the client gets there
        except Stop: pass
        except Exception as e: print('計算出錯：', type(e).__name__, file=sys.stderr); self.state = 'error'
    def fit(self, s):
        if self.known[0] is not s: self.known = (s, say.fit(s))
        return self.known[1]
    def move(self): self.state = 'result' if self.like else 'pick' if self.s.at is None and not self.s.log and not self.free and not self.s.done else 'question' if self.s.next() else 'who' if not self.s.who and not self.s.rounds else 'fine' if not self.s.fine else 'result'
    def answers(self): return tuple((q['pair'], q['y']) for q in self.s.log)
    def person(self): return record.make(self.s, self.chat, self.form)
    def sheet(self, tongue): return facts.sheet(self.s, self.form, self.fit(self.s), self.reason, tongue)      # what the AI knows about the client, the same everywhere
    def view(self):
        out = dict(id=self.id, state=self.state, trial=bool(self.like))
        if self.s and self.state in ('question', 'reach', 'who', 'fine', 'told', 'result') and len(self.s.ok): out['learned'] = learn.last(self.s); out['asked'] = len(self.s.log)
        if self.state in ('fine', 'told', 'result'): out.update(rounds=self.s.rounds, bumpy=self.s.rounds < self.s.ROUNDS and cards.others(self.s, self.s.shown())['calm'] is not None, more=self.s.one_more() is not None)
        if self.state == 'who': out.update(who=learn.who(self.s), more=self.s.no is None and self.s.one_more() is not None, reason=self.reason and self.reason['text'])
        if self.doubt: out['doubt'] = self.doubt
        if self.state == 'working': out.update(part=self.part, stage=self.stage)
        if self.state != 'working' and self.s: out.update(light=self.s.light, weak=[E.PRESS[k] for k in self.s.weak], calm=self.s.calm, zone=self.s.zone, cash=T.chance(self.s.cash), best_says=T.chance(self.s.best) if self.s.best else None, total=self.s.total, cut_now=bool(E._soft(self.client)) and bool(E.need_line(self.client)[0]*E.SPARE > self.client['money']))
        if self.state != 'working' and self.s: out['fit'] = self.fit(self.s)
        if self.state == 'gap': out.update(best=self.s.best, cash_says=self.s.cash_says())
        if self.state == 'gap': out['fixes'] = [dict(key=f['key'], value=f['value'], text=f['text']) for f in self.s.fixes()]
        if self.state in ('gap', 'pick', 'question', 'confirm', 'result'): out['sure'] = f'{self.client["sure"]*100:.0f}%'
        if self.state == 'pick': s = self.s; out.update(reachable=len(s.ok), most=self.client['most'], years=self.client['years'], lines=s.lines(), lines_after=s.lines(True) if s.wants else None, ai=has_key())
        if self.state == 'question':
            q, s = self.s.now, self.s; F = s.V
            a, b = q['a'], q['b']; better = lambda k: None if T.show(k, F[a]) == T.show(k, F[b]) else bool(s.x[a][k] > s.x[b][k])
            y, words = s.event(q['n']); out.update(pair=say.pair(s, b, a), sides=s.sides(b, a, q['n']), event=dict(year=y, text=words), echo=s.echo(), least=2 if s.mine is not None else LEAST, mine=None if s.mine is None else [int(s.ok[s.mine]) == r for r in (b, a)], films=[film.own(s, s.MX[r])['base'] for r in (b, a)])
            out['kind'] = q.get('kind')
            out['elsewhere'] = T.short(s.e['other']) if s.e.get('other') else None
            out.update(n=q['n'], done=len(s.log), most=self.client['most'], here=q['here'], reachable=len(s.ok), text=q['text'], first=q['part'], old=[float(v) for v in s.MX[b]], new=[float(v) for v in s.MX[a]], terms=s.terms(b, a), facts=[[s.facts(r)[k] for r in (b, a)] for k in s.facts(a) if k in ('配息', '跌兩成', '回本')], extra=s.extra, ai=has_key(), lines=s.lines(), lines_after=s.lines(True) if s.wants else None, compare=s.compare(b, a, q['part']), about=s.about(b, a, q['part']), ranges=s.ranges(b, a), talks=[{k: t[k] for k in ('text', 'why')} for t in (s.talk(b, a, q['part']), s.talk(a, b, q['part']))], years=s.e['years'], earns=bool(s.e['ins']),
                       rows=[dict(name=s.label(k), note=[s.beside(s.F[r], 12+k) for r in (b, a)] if k < 2 else None, old=T.show(k, F[b]), new=T.show(k, F[a]), better=better(k)) for k in range(4) if k != 2 or E.has_need(self.client)]+[dict(name=o[0], note=[o[2], n[2]], old=o[1], new=n[1], better=None if o[1] == n[1] else bool(s.F[a][j] > s.F[b][j])) for j, (o, n) in enumerate(zip(s.held(s.F[b]), s.held(s.F[a])), 0) for j in [E.FIX+2*j+1]]+([dict(name=o[0], note=[o[2], n[2]], old=o[1], new=n[1], better=None if o[1] == n[1] else bool(s.F[a][j] > s.F[b][j])) for o, n, j in zip(s.bad_years(s.F[b]), s.bad_years(s.F[a]), (9, -4))] if s.e.get('other') else []))
        if self.state == 'reach': out['offer'] = self.s.offer(); _, a, b, *_ = self.s.offers[(self.s.t.recommend(), tuple(self.s.turns()))]; out['pair'] = say.pair(self.s, int(self.s.ok[a]), int(self.s.ok[b])); out['name'] = say.aged(self.s, f'{{{out["offer"]["at"]}}}'); out['when'] = say.when(self.s, out['offer']['year'])
        if self.state == 'confirm': out['echo'] = self.s.echo(); far = self.s.mine is not None and len(self.s.last_check()) == 2; out['because'] = self.s.because() if far else None; out['apart'] = self.s.apart() if far else None; out['places'] = None if self.s.mine is None else [self.s.at, self.s.place(self.s.t.recommend())]; out['two'] = [{k: v for k, v in t.items() if k not in ('gave_up', 'funds')} for t in self.s.last_check()]
        if self.state == 'result':
            r = self.s.result(); out.update(reachable=r['reachable'], cares=[T.NAME[k] for k in r['cares']], top=[{k: v for k, v in t.items() if k != 'row'} for t in r['top']],
                                            questions=[dict(n=q['n'], old=q['old'], new=q['new'], answer=q['answer'], why=q['why']) for q in r['questions']], final=S.FINAL, **{k: r[k] for k in ('own', 'calmer', 'sure', 'guessed', 'lines', 'lines_after', 'crash', 'recap', 'two_minds', 'changed', 'dreams', 'all_dreams', 'secure', 'reserve', 'elsewhere', 'took')}, tastes=r['tastes'], against=self.client['against'], knobs=S.knobs(self.client), ai=has_key())
        return out

def has_key():
    try: return ai.USE in ai.MODELS and bool(ai.key(ai.MODELS[ai.USE]['key']))
    except ai.AIError: return False
def room(d):
    with ROOMS_LOCK: r = ROOMS.get(d.get('id')) if isinstance(d.get('id'), str) else None
    if r is None: raise S.Bad('id', '這次對話已經不在了，請重新開始')
    return r

LEAST = 3                                                         # answers needed before the client may skip to the result
def setup(_): return dict(least=LEAST, assets=M.ASSETS, colors=COLORS, answers=E.ANSWERS, must=S.MUST, why_here=S.WHY_HERE, nerve=S.NERVE, live=S.LIVE, why=T.WHY, asks=S.ASKS, ai=has_key(), cloud=CLOUD, usual=usual(), cash=E.CASH, spare=E.SPARE, names=say.NAMES, fields=[dict(key=k, text=t, example=v) for k, t, v in S.ASK])
def chat(d):
    """One turn of the talk. The AI says what it heard, the page puts it in its table and asks the next question. No answer = said so, nothing is guessed."""
    words = lambda v, n, long: isinstance(v, list) and len(v) <= n and all(isinstance(t, str) and len(t) <= long for t in v)
    if 'gap' in d:
        g = d['gap']
        if not words(g, 2, 200) or len(g) != 2: raise S.Bad('text', '資料的格式不對')
        try: return dict(ok=True, say=ai.gap(*g))
        except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(ok=False, why=e.why)
    text, table, missing, half, asked, past, age = (d.get(k) for k in ('text', 'table', 'missing', 'half', 'asked', 'past', 'age'))
    if not isinstance(text, str) or not text.strip(): raise S.Bad('text', '先寫一句')
    if len(text) > 1000: raise S.Bad('text', '太長了，請寫短一點（1,000 字以內）')
    if not words(table, 24, 300) or not words(missing, 12, 40) or not isinstance(half, list) or len(json.dumps(half)) > 3000 or not isinstance(asked, str) or len(asked) > 300 or age is not None and type(age) is not int or not isinstance(past, list) or any(not isinstance(p, list) or len(p) != 2 or not all(isinstance(t, str) for t in p) for p in past): raise S.Bad('text', '資料的格式不對')
    try: got = ai.talk(table, missing, half, asked, [[w, t[:600]] for w, t in past[-60:]], text.strip(), age)
    except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(ok=False, why=e.why)
    return dict(got, ok=True) if got else dict(ok=False, why='unclear')
def idle(d):
    """What is left each month when the money just lies there: no interest, the same income, spending and prices as in the real run, wishes counted too. In today's money, from today to the last month."""
    c = d.get('client'); p = c.get('plan') if isinstance(c, dict) else None
    if not isinstance(p, dict) or not isinstance(p.get('blocks'), list) or not all(isinstance(b, dict) for b in p['blocks']): raise S.Bad('plan', '資料的格式不對')
    c = S.clean({**c, 'keep': [], 'plan': {**p, 'blocks': [{**b, 'must': True} for b in p['blocks']]}}); f = E._flows(c); up = (1+c['grow'])**(np.arange(1, len(f)+1)/12)
    return dict(v=[c['money'], *(round(float(v)) for v in (c['money']+np.cumsum(f))/up)])
MADE = OrderedDict(); MADE_LOCK = threading.Lock()                 # talks made before the client asks: page -> [numbers, Room]
def same(c): return json.dumps(c, sort_keys=True)
def ready(d):
    """The page sends this as soon as the numbers are known, so everything up to the first question is there before the client asks for it. The answer comes when it is done: online the machine only works while somebody waits.
    who: the page that asks. Its newest numbers win, the older ones are stopped."""
    who = d.get('who'); who = who[:40] if isinstance(who, str) else ''; k = same(d.get('client')); end = time.time()+60
    with MADE_LOCK:
        old = MADE.get(who)
        if old and old[0] == k and old[1].state != 'error': mine = old
        else:
            mine = MADE[who] = [k, Room(S.clean(d.get('client')))]; gone = [old] if old else []; MADE.move_to_end(who)
            while len(MADE) > 2: gone.append(MADE.popitem(last=False)[1])
            for g in gone: g[1].dropped = True
    r = mine[1]
    while r.state == 'working' and not r.dropped and time.time() < end: time.sleep(.03)
    if r.state != 'working' and not r.dropped and r.s: r.view(); len(r.s.ok) and painted(r)
    return dict(ok=r.state != 'working' and not r.dropped)
@functools.lru_cache(1)
def usual():
    """Growth of 1 in the steady ready-made mix after 0 to 82 years: 1 in 10 is lower, and the middle. Only for the rough lines while the form is filled in."""
    w = dict(E.ready_mixes())[4]; G = np.cumprod(1+(S.futures(82) @ w.astype('f4')).astype('f8'), 1)[:, 11::12]; return [[1., *map(float, v)] for v in np.percentile(G, [10, 50], axis=0)]
def start(d):
    c = S.clean(d.get('client'))
    with MADE_LOCK: k = next((k for k, v in MADE.items() if v[0] == same(d['client']) and not v[1].dropped and v[1].state != 'error'), None); r = MADE.pop(k)[1] if k is not None else None
    r = r or Room(c); said = d.get('said'); r.form = d['client']      # what the client said in the talk, only for the record that goes to the AI
    if isinstance(said, list): r.chat = [t for t in said if isinstance(t, str) and t.strip() and len(t) <= 1000][-20:]
    with ROOMS_LOCK:
        old = ROOMS.pop(d.get('drop'), None) if isinstance(d.get('drop'), str) else None; ROOMS[r.id] = r; gone = [old] if old else []
        while len(ROOMS) > KEEP: gone.append(ROOMS.popitem(last=False)[1])
    if old: r.questions, r.guess, r.changed = list(old.questions), list(old.guess), (old.changed+report.diff(old.form, r.form))[-30:]      # what was asked stays in the record when the plan is changed
    for g in gone: g.dropped = True
    end = time.time()+2.5                                         # nearly there: no page to wait on
    while r.state == 'working' and time.time() < end: time.sleep(.03)
    return r.view()
def state(d):
    """Online the machine only works while somebody is waiting for an answer, so this answer waits while the numbers are worked out."""
    r = room(d); end = time.time()+(2.5 if CLOUD else 0)
    while r.state == 'working' and time.time() < end: time.sleep(.05)
    with r.lock: return r.view()
def back(d):
    """One step back in the questions. With nothing to go back to, the same view."""
    r = room(d)
    with r.lock:
        s = r.s
        if r.doubt: r.doubt = None; s.doubts[-1]['reply'] = '退回去重看'      # nothing was counted yet: the same question again
        elif r.state in ('question', 'confirm', 'reach', 'who', 'fine', 'told', 'result') and not r.like:
            if s.undo(): r.move()
            elif r.free: r.free = False; s.now = None; r.move()      # before the first comparison: back to the picture
        return r.view()
def reel(d):
    """The lines of the moving pictures. what: tries = while it is still being worked out, settle = where the light page rests, own = the recommended one."""
    r = room(d); what = d.get('what')
    if what not in ('tries', 'settle', 'own'): raise S.Bad('what', '沒有這個圖')
    if what == 'tries':
        return tried(r)
    with r.lock:
        if not r.s: raise S.Bad('what', '還沒算完')
        if what == 'settle': return film.settle(r.s)
        if not len(r.s.ok): raise S.Bad('what', '沒有組合')
        return dict(span=film.span(r.s), **film.own(r.s, r.s.MX[int(r.s.ok[r.s.shown()])]))
def two(r, kind):
    """The two portfolios next to each other on the page now, in the order in which their buttons are numbered."""
    s = r.s
    if kind == 'cmp' and r.state == 'question': return s.now['b'], s.now['a']
    if kind == 'reach' and r.state == 'reach': s.offer(); _, a, b, *_ = s.offers[(s.t.recommend(), tuple(s.turns()))]; return int(s.ok[a]), int(s.ok[b])
    raise S.Bad('kind', '這一題已經過了')
def compare(d):
    """The compare screen, see spans.py. ai: the words of the AI for it, which take longer and come on their own."""
    r = room(d)
    if d.get('ai') is True and (r.state not in ('question', 'reach') or d.get('key') and d['key'] != '-'.join(map(str, sorted(map(int, two(r, d.get('kind'))))))): return dict(texts=None, why='past')      # the page has moved on while the words were asked for: no words, no error
    with r.lock:
        s = r.s; s.heard = r.chat; pair = tuple(map(int, two(r, d.get('kind')))); k = tuple(sorted(pair))
        if k not in r.pairs: r.pairs[k] = spans.make(s, *pair)
        got = r.pairs[k]
        if d.get('ai') is True:                                   # the questions back that could be needed after this answer are written in the same call
            tongue = lang.of(d); h = (k, r.answers(), tongue); left = got['cards'][0]['row']; q = s.now if r.state == 'question' else None; back = {f'{y}-{"x" if p is None else p}': (b, '左邊' if probe.taken(q, y)[0] == left else '右邊') for (y, p), b in probe.ahead(s, got).items()} if q else {}; person = r.sheet(tongue); hint = r.hints.setdefault(h, dict(over=threading.Event(), texts={}))
    if d.get('ai') is True:
        with r.ailock:
            if h not in r.texts:
                try: r.texts[h], hint['texts'] = spans.talk(s, got, person, back, tongue)
                except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(texts=None, why=e.why)
                finally: hint['over'].set()
            texts = r.texts[h]
            if None in texts: del r.texts[h]                      # not kept, so going back to it asks again
        return dict(texts=texts)
    rows = [c['row'] for c in got['cards']]; return dict({n: v for n, v in got.items() if n not in ('facts', 'marks')}, order=[pair.index(q) for q in rows], key='-'.join(map(str, k)))
def answer(d):
    r = room(d); y = d.get('y')
    if type(y) is not int or not -1 <= y <= 6: raise S.Bad('y', '請按四個按鈕其中一個')
    why = d.get('why'); said = d.get('said')
    if why is not None and why not in T.WHY: raise S.Bad('why', '請選其中一個原因')
    if said is not None and (not isinstance(said, str) or len(said) > 200): raise S.Bad('why', '原因請寫短一點（200 字以內）')
    if said and said.strip() and not why: why = T.sort_why(said)
    if why == '看不懂' and y >= 0: return dict(state(d), retell=True)         # not an answer: the same question is told in another way
    ask = None; seen = [k for k in ('short', 'middle', 'long') if k in (d.get('seen') or [])]; sure = d.get('sure') is True
    with r.lock:
        s = r.s
        if r.state == 'question' and d.get('n') == s.now['n'] and y in (4, 5, 6) and not r.doubt:
            a, b = s.now['a'], s.now['b']; k = tuple(sorted((a, b))); got = r.pairs.get(k)
            if got and (ask := probe.look(s, got, y, seen)):      # nothing counts yet: first the client says whether it stays
                side = '左邊' if probe.taken(s.now, y)[0] == got['cards'][0]['row'] else '右邊'; tongue = lang.of(d); hint = r.hints.get((k, r.answers(), tongue)); key = f'{y}-{"x" if ask["kind"] == "clash" else ask["page"]}'
                s.doubts.append(dict(n=s.now['n'], pair=s.now['pair'], kind=ask['kind'], text=probe.text(ask, side))); r.doubt = dict(n=s.now['n'], y=y, kind=ask['kind'], page=ask.get('page'), text=s.doubts[-1]['text']); held = r.doubt; note = s.doubts[-1]
    if ask:                                                       # the words of the AI are usually there already; at most two seconds more
        text = hint['texts'].get(key) if hint and hint['over'].wait(2.) else None; DOUBTS['asked'] += 1; DOUBTS['fixed'] += text is None
        if text is None: print(f'質疑用固定句型：{DOUBTS["fixed"]} / {DOUBTS["asked"]}', file=sys.stderr)
        else: held['said'] = {tongue: text}; note['text'] = text
        held['ai'] = text is not None; threading.Thread(target=rehearse, args=(r, y), daemon=True).start()
        with r.lock: return r.view()
    with r.lock:
        if r.state == 'question' and d.get('n') == r.s.now['n']:  # an old or double click changes nothing
            turned = bool(r.doubt) and y != r.doubt['y']
            if r.doubt: r.s.doubts[-1]['reply'] = ('先看了那一頁，' if d.get('looked') is True else '')+('改選另一張' if turned else '就這樣，不改'); r.doubt = None
            if y < 0:                                             # no recommendation without a few answers and the last check
                if len(r.s.log) < (least := 2 if r.s.mine is not None else LEAST): raise S.Bad('y', f'先答 {least} 題，才能看推薦')
                r.s.skip()
            else: r.s.answer(y, why); r.s.log[-1].update(seen=[dict(short='前 3 年', middle='中間那段', long='到最後')[k] for k in seen], turned=turned)
            r.move()
        return r.view()
DOUBTS = dict(asked=0, fixed=0)                                  # how often the client was stopped, and how often with the fixed words
def rehearse(r, y):
    """While the client reads the question back: the next compare screen as if the answer stays, so it is there at once. Everything is put back afterwards, the dice too."""
    with r.lock:
        s = r.s
        if not r.doubt or r.doubt['y'] != y: return
        dice = s.t.rng.bit_generator.state; now = s.now; s.answer(y); q = s.next()
        if q and (k := tuple(sorted((q['a'], q['b'])))) not in r.pairs: r.pairs[k] = spans.make(s, q['a'], q['b'])
        s.undo(); s.now = now; s.t.rng.bit_generator.state = dice
def board(d):
    """The picture to pick on, with everything ready."""
    r = room(d); painted(r); return r.words if d.get('words') is True else r.board
def tried(r):
    with r.film:
        if not r.tries:
            with BIG: r.tries = film.tries(settle(r.client))
        return r.tries
def painted(r):
    with r.film:
        if r.board is None:
            if not r.s or not len(r.s.ok): raise S.Bad('id', '還沒算完')
            with BIG: b = film.board(r.s)
            r.words = say.board(r.s, b); b.pop('F'); r.board = b
def pick(d):
    """The first pick. at: the place on the picture, None = go on without one."""
    r = room(d)
    with r.lock:
        if r.state == 'pick':
            if d.get('at') is None: r.free = True
            else: r.s.pick(d['at'])
            r.move()
        return r.view()
def story(d):
    """The seven cards. Worked out once for each portfolio on the page."""
    r = room(d)
    with r.lock:
        if r.state not in ('fine', 'told', 'result'): raise S.Bad('id', '還沒有推薦')
        k = (r.s.shown(), r.answers(), r.s.took)
        if k not in r.cards: c = cards.make(r.s); page = say.ending(r.s, c); page['why'] = {**page['why'], 'learned': learn.end(r.s)}; page['who'] = learn.who(r.s); page['tries'] = [t for t, _ in askai.tries(r.form)] if (r.form or {}).get('plan') else []; page.update(ending.make(r.s, int(r.s.ok[r.s.shown()])), back_for=ending.back_for(r.s), together=report.together(r.s, r.form, int(r.s.ok[r.s.shown()])), **report.wanted(r.s, r.form)); r.cards[k] = dict(c, page=page)
        if d.get('words') is True: return r.cards[k]['page']
        return dict({n: v for n, v in r.cards[k].items() if n != 'page'}, film=film.own(r.s, r.s.MX[r.s.ok[r.s.shown()]])['base'])
def reports(d):
    """The two reports of the last page. facts: the client's answers as the page has them, with what was only a first guess."""
    r = room(d); page = story(dict(id=r.id, words=True))
    with r.lock:
        if r.state != 'result': raise S.Bad('id', '還沒有推薦')
        made = next(c for c in r.cards.values() if c['page'] is page); return report.make(r, page, made, report.facts(d.get('facts')))
def accept(d):
    """The last card: keep, calm = change to the steadier one, back = undo that."""
    r = room(d); what = d.get('what')
    if what not in ('keep', 'calm', 'back', 'mine', 'answers'): raise S.Bad('what', '請選其中一個')
    with r.lock:
        if r.state == 'result':
            if what == 'back': r.s.kept and r.s.undo()
            elif not r.s.kept: j = cards.others(r.s, r.s.shown())['calm'] if what == 'calm' else None; r.s.accept('keep' if what == 'calm' and j is None else what, j) if what != 'mine' or r.s.mine is not None else None
        return r.view()
def step(d):
    """After the comparisons. who = yes, that is me, fine = the bad year is acceptable, bumpy = compare with a calmer one, told = the weakest spot is clear, more = one more comparison.
    guess: what the client thought is left of 100,000 after a bad year. Kept for the record."""
    r = room(d); what = d.get('what'); need = dict(who='who', fine='fine', bumpy='fine', told='told'); g = d.get('guess')
    if what not in ('who', 'fine', 'bumpy', 'told', 'more'): raise S.Bad('what', '請選其中一個')
    with r.lock:
        s = r.s
        if r.state == need.get(what) or what == 'more' and r.state in ('who', 'told', 'result'):
            if r.state == 'fine' and isinstance(g, (int, float)) and not isinstance(g, bool) and 0 <= g <= 11: r.guess.append(dict(guess=round(float(g), 1), real=round(10*(1+min(float(s.F[int(s.ok[s.shown()]), 9]), 0)), 1), then=what))
            if what in ('who', 'fine', 'told'): s.save(); setattr(s, what, True)
            elif what == 'bumpy':
                if s.rounds < s.ROUNDS and (j := cards.others(s, s.shown())['calm']) is not None: s.put(j, s.shown(), 'calm')
            elif (r.state != 'who' or s.no is None) and (pair := s.one_more()):
                was = you.sides(s)[learn.SWING]; at = r.state; s.put(*pair, 'more')
                if at == 'who': s.no = dict(side=was)
            r.move()
        return r.view()
def reason(d):
    """What matters most to the client, tapped or typed. Kept as it was said. The AI only files typed words under a short reason, later and on its own; without it the words stay as they are."""
    r = room(d); t = d.get('text'); typed = d.get('typed') is True
    if not isinstance(t, str) or not t.strip() or len(t) > 200: raise S.Bad('text', '先寫一句，200 字以內')
    t = t.strip()
    if not typed and t not in you.SORT: raise S.Bad('text', '請選其中一個')
    with r.lock: got = r.reason = dict(text=t, typed=typed, kind=None if typed else t)
    if typed: threading.Thread(target=lambda: got.update(kind=you.sort(t)), daemon=True).start()
    return dict(ok=True)
def tell(d):
    """The words of the AI for the weakest spot and for who the client is, from the whole record. One call for both."""
    r = room(d); story(dict(id=r.id))
    with r.lock: tongue = lang.of(d); c = (r.s.shown(), r.answers(), r.s.took); k = (*c, tongue, (r.reason or {}).get('text')); weak = r.cards[c]['page']['weak'] if c in r.cards else None; person = r.sheet(tongue)
    if weak is None: raise S.Bad('id', '這一頁已經過了')
    with r.ailock:
        if k not in r.told:
            try: got = ending.tell(person, weak, tongue)
            except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(why=e.why)
            if not got: return got                           # not kept, so it is asked again next time
            r.told[k] = got
        return r.told[k]
def helper(d):
    """Ask AI on the last page, see askai.py. pick: one of the ready questions, go: one that an answer offered; both need no AI. text: typed by the client: the AI only says what was meant, and a change comes back as a "go", so the page can say that the model is at work now.
    past: the question before, when something was asked back. Every answer that is not a number says what was understood, why it can not be worked out, and offers up to two questions that can."""
    r = room(d); text = d.get('text'); tongue = lang.of(d); past = d.get('past'); n = d.get('pick'); go = d.get('go'); form = r.form; ch = []; back = ''; f = None
    if r.state != 'result' or not isinstance(form, dict) or not form.get('plan'): raise S.Bad('id', '這一頁已經過了')
    page = story(dict(id=r.id, words=True)); s = r.s; typed = False
    if n is not None or go is not None:
        T = askai.tries(form) if go is None else r.offers; k = n if go is None else go
        if type(k) is not int or not 0 <= k < len(T): raise S.Bad('pick', '請選其中一個')
        text, ch = T[k][:2]; kind = 'change'; typed = go is not None and len(T[k]) > 2
    else:
        if not isinstance(text, str) or not text.strip(): raise S.Bad('text', '先寫一句')
        if len(text) > 300: raise S.Bad('text', '太長了，請寫短一點')
        if past is not None and not (isinstance(past, list) and len(past) == 2 and all(isinstance(t, str) and len(t) <= 300 for t in past)): raise S.Bad('text', '資料的格式不對')
        text = text.strip(); typed = True
        try: kind, ch, back = askai.hear(form, text, past, tongue)
        except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(kind='off', why=e.why)
        except (TypeError, ValueError, AttributeError): kind = 'unclear'
        if kind == 'change' and ch:
            with r.lock: r.offers.append((text, ch, True)); return dict(kind='go', go=len(r.offers)-1)
    if kind == 'change' and not ch: kind = 'unclear'
    out = dict(kind=kind); L = []; bad = ch[0] if ch else None
    if kind == 'change':
        got = askai.work(s, form, ch); f = got.pop('form', None)
        if got.get('no'): out = dict(kind='no', say=askai.reason(form, got['bad'], got['no'])); bad = got['bad']
        else:
            first, L = askai.direct(s, form, got, ch, r)
            for k in ('then', 'must', 'age'): got.pop(k)
            out.update(got, first=first, causes=askai.causes(ch, form), more=f is not None)
    if kind == 'earliest':
        y = askai.stops(s, form, r); stop = askai.stop_of(form['plan']); bad = dict(what='retire'); out['say'] = askai.reason(form, bad, '') if not stop else f'同樣的組合，最早大約 {y} 歲可以停止工作。' if y else '只改停止工作的年紀，還找不到夠用的。'
        if y and y != stop: L = [(f'看 {y} 歲停止工作', [dict(what='retire', age=y)])]
    if kind == 'unclear':
        own = back.strip() and past is None and bool(lang.ZH.search(back)) == (tongue == 'zh') and len(back) < 200; out = dict(kind='unclear', **(dict(say=back, own=True) if own else dict(say=askai.LOST)))
    if kind == 'adviser': out['say'] = (f'你問的是{back}。' if back else '')+askai.ADVISER
    if kind == 'other': out['say'] = askai.OFF; bad = None
    if kind == 'page':
        try: out['say'] = askai.page_says(s, page, text, tongue, r.sheet(tongue)); out['own'] = True
        except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(kind='off', why=e.why)
        if not out['say']: return dict(kind='off', why='no')
    if not L and out['kind'] in ('no', 'unclear', 'adviser', 'other') or kind == 'earliest' and not L: L = askai.offers(s, form, bad, r)
    with r.lock:
        at = len(r.offers); r.offers += L; out['offers'] = [dict(t=t, go=at+i) for i, (t, _) in enumerate(L)]
        r.questions.append(dict(out, text=text, own=out.get('own', False), typed=typed, row=int(s.ok[s.shown()]), form=f if out['kind'] == 'change' and out.get('more') else None)); r.questions = r.questions[-40:]; out['ref'] = len(r.questions)-1
    return out
def helped(d):
    """What comes after the numbers of a "what if". what: words = why it changes, from the AI; other = whether another portfolio would be chosen now, which takes a few seconds."""
    r = room(d); k = d.get('ref'); q = r.questions[k] if type(k) is int and 0 <= k < len(r.questions) else None; tongue = lang.of(d)
    if q is None or q['kind'] != 'change': raise S.Bad('id', '這一頁已經過了')
    if d.get('what') == 'other':
        if q.get('form') is None: return dict(say=None)
        if 'other' not in q:
            c = settle(S.clean(q['form'])); job = job_for(c, True); job.over.wait(40)
            with JOBS_LOCK: job.waiting -= 1
            if job.bad or not job.over.is_set(): return dict(say=None)
            table = job.with_goal(c['goal']); s = S.Session(c, like=r.s); good = s.run(None, table); row = int(s.ok[s.t.recommend()]) if good else None
            q['other'] = '這樣改，沒有一種組合夠安全。' if not good else '這個組合就不夠穩了，會換成另一個組合。' if q['unsafe'] else '改了以後，照你的喜好會換成另一個組合。' if r.s.took is None and not np.array_equal(s.MX[row], r.s.MX[q['row']]) and abs(s.MX[row]-r.s.MX[q['row']]).sum() > .25 else None
        return dict(say=q['other'])
    with r.ailock:
        h = 'why_'+tongue
        if h not in q:
            try: q[h] = askai.why(q, tongue, r.sheet(tongue))
            except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(say=None, why=e.why)
        return dict(say=q[h])
def ask(d):
    """A question before choosing, from the buttons. The talk itself never changes."""
    r = room(d); got = {k: d.get(k) for k in ('kind', 'year', 'years', 'amount', 'percent')}
    with r.lock:
        if r.state != 'question' or d.get('n') != r.s.now['n']: raise S.Bad('ask', '這一題已經過了')
        return dict(ok=True, **r.s.suppose(got))
def what_if(d):
    """Work it out on a copy. The client's own talk stays as it is."""
    r = room(d)
    if r.state != 'result': raise S.Bad('id', '先走到推薦，再試「如果」')
    new = Room(S.turn(r.client, d.get('changes')), like=r.s)
    with ROOMS_LOCK: ROOMS[new.id] = new; ROOMS.move_to_end(r.id); ROOMS.move_to_end(new.id); gone = [ROOMS.popitem(last=False)[1] for _ in range(max(0, len(ROOMS)-KEEP))]
    for g in gone: g.dropped = True
    return dict(new.view(), said=[S.say_change(r.client, c['key'], c['value'], c.get('year')) for c in d['changes']])
def keep(d):
    """The client says: do it this way. The copy becomes the talk."""
    r = room(d)
    with r.lock:
        if r.state != 'result' or not r.like: raise S.Bad('id', '這個改法還不能用')
        r.like = None; return dict(r.view(), client=S.as_form(r.client))
def confirm(d):
    r = room(d)
    if d.get('pick') not in (0, 1) or isinstance(d.get('pick'), bool): raise S.Bad('pick', '請選其中一個')
    with r.lock:
        if r.state == 'confirm': r.s.confirm(d['pick']); r.move()
        return r.view()
def reach(d):
    """The question about a goal: 0 = stay with the tastes, 1 = the bolder portfolio."""
    r = room(d)
    if type(d.get('pick')) is not int or d['pick'] not in (0, 1): raise S.Bad('pick', '請選其中一個')
    with r.lock:
        if r.state == 'reach': r.s.reach(d['pick']); r.move()
        return r.view()
def order(d):
    """Which goal comes first. The recommendation stays, only the chances are worked out again."""
    r = room(d)
    with r.lock:
        if r.state != 'result' or type(d.get('first')) is not int or d['first'] not in r.s.turns(): raise S.Bad('first', '請選其中一個目標')
        r.s.order(d['first']); return r.view()
def choose(d):
    """The fall question changed the recommendation: show the first one again, or the new one. Only what is shown changes."""
    r = room(d)
    if not isinstance(d.get('back'), bool): raise S.Bad('back', '請選其中一個')
    with r.lock:
        if r.state != 'result' or not r.s.moved(): raise S.Bad('back', '推薦沒有變，不用選')
        r.s.back = d['back']; return r.view()
def fix(d):
    """Apply one line of the gap card and run again."""
    r = room(d)
    with r.lock:
        if r.state != 'gap': return r.view()
        f = next((f for f in r.s.fixes() if f['key'] == d.get('key')), None)
        if f is None: raise S.Bad('key', '沒有這個選項')
        r.begin(r.s.fixed(f['key'])); return dict(r.view(), client=S.as_form(r.client))
def ways(d):
    """The plan does not hold: which single changes, made by the page in the blocks, are enough. kinds: [[plan, plan ...] ...], the smallest change first."""
    r = room(d); K = d.get('kinds')
    if r.state != 'gap' or not r.s or r.s.zone != 3: raise S.Bad('id', '這一頁已經過了')
    if not isinstance(K, list) or len(K) > 8 or not all(isinstance(L, list) and len(L) <= 12 for L in K): raise S.Bad('kinds', '資料的格式不對')
    def plan(f):
        try: return S.clean(f)
        except S.Bad: return None
    K = [[c for c in map(plan, L)] for L in K]; K = [L if all(L) else [] for L in K]
    return dict(ways=carry.ways(r.s, K, settle))
def lean(d):
    """The client knows that cash is not enough and still wants to see the portfolios. Only where one is safe enough."""
    r = room(d)
    with r.lock:
        if r.state != 'gap' or r.s.zone != 2: raise S.Bad('id', '這裡不能往下看')
        r.move(); return r.view()
def goals(d):
    """Only for the small picture while the form is filled in: about how likely each goal is, with the steady ready-made mix."""
    c = S.clean(d.get('client')); w = dict(E.ready_mixes())[4]; g = E.Goals(S.futures(c['years']), np.array(w), c); turn = sorted((j for j, n in enumerate(c['needs']) if not n['must']), key=lambda j: c['needs'][j]['year']); buy = [(c['needs'][j]['year'], c['needs'][j]['amount'], c['needs'][j].get('rise')) for j in turn]
    got = {j: f'{g.chance(buy[:i+1])[1]*100:.0f}%' for i, j in enumerate(turn)}; return dict(chances=[got.get(j) for j in range(len(c['needs']))])
ENDS = OrderedDict(); ENDS_LOCK = threading.Lock()
def scale(d):
    """The yardstick: what a few ready-made mixes give with the client's numbers. Money is sent as a number and as the text to show. Goals are not in it, see goals."""
    c = E.without_goals(S.clean(d.get('client'))); mixes = E.ready_mixes(c['avoid']); k = json.dumps([c[n] for n in ('money', 'years', 'avoid', 'needs', 'keep', 'ins', 'outs', 'grow', 'other', 'other_ready', 'other_use')])
    with ENDS_LOCK:
        if k not in ENDS: ENDS[k] = E.endings(S.futures(c['years']), mixes, c)
        ENDS.move_to_end(k); ends, paid, left = ENDS[k]
        while len(ENDS) > 60: ENDS.popitem(last=False)
    say = lambda v: dict(value=float(v), text=T.money(v)); shares = [s for s, _ in mixes]; rows = []; W = np.array([w for _, w in mixes])
    for name, s in (('穩健', 4 if 4 in shares else 0), ('積極', 10)):
        if s in shares: i = shares.index(s); rows.append(dict(name=name, mix=T.mix(mixes[i][1]), **{n: say(v) for n, v in zip(('low', 'mid', 'high'), np.percentile(ends[i], [10, 50, 90]))}))
    flow = E._flows(c); idle = c['money']
    soft = E._soft(c)
    if soft: idle = float(E._walk(np.zeros((1, len(flow), 6), 'f4'), np.eye(6)[3], c['money'], flow, soft)[1][0, -1])
    else:
        for f in flow: idle = max(0., idle+float(f))              # money left lying, no return, never below 0
    F = E.simulate(S.futures(c['years']), W, c); light, weak, calm = E.light(S.futures(c['years']), S.futures(c['years']+5), F, {**c, 'max_fall': 1., 'cap': 1., 'avoid': []}, W)
    lines = left[shares.index(4 if 4 in shares else shares[0])]; need = E.need_years(c); each = [float(paid[:, 0].max()) for _ in c['needs']]
    return dict(idle=say(idle), rows=rows, chance=float((ends >= c['goal']).mean(1).max()) if c['goal'] else None, needs=each, light=light, weak=[E.PRESS[w] for w in weak], calm=calm,
                net=[float(f) for f in (flow-soft[0] if soft else flow)[::12]], need=need, asset=[[c['money'], *map(float, v)] for v in lines])          # net: a month, year by year; the lines: today and the end of each year
GET = {'/api/setup': setup, '/api/state': state}; POST = {'/api/chat': chat, '/api/start': start, '/api/compare': compare, '/api/answer': answer, '/api/reel': reel, '/api/story': story, '/api/report': reports, '/api/accept': accept, '/api/step': step, '/api/reason': reason, '/api/tell': tell, '/api/board': board, '/api/pick': pick, '/api/back': back, '/api/ready': ready, '/api/idle': idle, '/api/fix': fix, '/api/lean': lean, '/api/ways': ways, '/api/reach': reach, '/api/order': order, '/api/confirm': confirm, '/api/choose': choose, '/api/range': scale, '/api/goals': goals, '/api/ask': ask, '/api/helper': helper, '/api/helped': helped, '/api/whatif': what_if, '/api/keep': keep}

class Handler(http.server.BaseHTTPRequestHandler):
    timeout = 30
    def send(self, code, body, kind='application/json'):
        body = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for k, v in {'Content-Type': kind+'; charset=utf-8', 'Content-Length': str(len(body)), 'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff', 'X-Frame-Options': 'DENY',
                     'Content-Security-Policy': "default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; img-src data:; base-uri 'none'; form-action 'none'"}.items(): self.send_header(k, v)
        self.end_headers(); self.wfile.write(body)
    def mine(self):                                              # refuse other web sites that try to reach this server
        if CLOUD: o = self.headers.get('Origin'); return o is None or o == 'https://'+(self.headers.get('Host') or '') or o == os.environ.get('IGM_ORIGIN')
        good = [f'{h}:{self.server.server_port}' for h in ('127.0.0.1', 'localhost')]; o = self.headers.get('Origin')
        return self.headers.get('Host') in good and (o is None or o in ['http://'+h for h in good])
    def run(self, todo, d):
        if CLOUD: ai.NOW.who = gate.who(self)
        try: self.send(200, todo(d))
        except S.Bad as e: self.send(400, dict(error=str(e), field=e.field))
        except (BrokenPipeError, ConnectionError): pass
        except Exception as e: print('網頁出錯：', type(e).__name__, file=sys.stderr); self.send(500, dict(error='出了點問題，請再試一次'))
    def do_GET(self):
        u = urllib.parse.urlsplit(self.path)
        if not self.mine(): return self.send(403, dict(error='不能從這裡打開'))
        if CLOUD and not gate.known(self): return gate.page(self) if u.path == '/' else self.send(401, dict(error='請重新整理，再輸入一次密碼'))
        if CLOUD and (no := gate.busy(self, u.path)): return self.send(429, dict(error=no))
        if u.path == '/': return self.send(200, open(os.path.join(HERE, 'page.html'), 'rb').read(), 'text/html')
        if u.path in GET: return self.run(GET[u.path], dict(urllib.parse.parse_qsl(u.query)))
        self.send(404, dict(error='沒有這一頁'))
    def do_POST(self):
        self.close_connection = True
        if not self.mine(): return self.send(403, dict(error='不能從這裡打開'))
        if CLOUD and self.path == '/enter': return gate.enter(self)
        if CLOUD and not gate.known(self): return self.send(401, dict(error='請重新整理，再輸入一次密碼'))
        if CLOUD and (no := gate.busy(self, self.path)): return self.send(429, dict(error=no))
        if self.path not in POST: return self.send(404, dict(error='沒有這一頁'))
        try:
            n = int(self.headers.get('Content-Length') or 0)
            if not 0 < n <= (120000 if self.path == '/api/ways' else 20000) or 'application/json' not in (self.headers.get('Content-Type') or ''): raise ValueError
            d = json.loads(self.rfile.read(n))
            if not isinstance(d, dict): raise ValueError
        except (ValueError, RecursionError): return self.send(400, dict(error='資料的格式不對', field=''))
        self.run(POST[self.path], d)
    def log_message(self, *a): pass

class Server(http.server.ThreadingHTTPServer): daemon_threads = True
def make(port=8766):
    if CLOUD:
        gate.ready(); ai.LEFT[0] = gate.ai_left
        if not E.fast.LIB: sys.exit('沒有快的程式，不開。')
        return Server(('0.0.0.0', port), Handler)
    try: return Server(('127.0.0.1', port), Handler)
    except OSError: return Server(('127.0.0.1', 0), Handler)      # that port is taken: use any free one
if __name__ == '__main__':
    srv = make(int(os.environ.get('PORT', 8766)))
    if CLOUD: print('開了'); S.futures(58); srv.serve_forever()
    url = f'http://127.0.0.1:{srv.server_port}/'; print(f'網頁在這裡：{url}\n要停就按 Control + C。')
    if '--quiet' not in sys.argv: webbrowser.open(url)
    try: srv.serve_forever()
    except KeyboardInterrupt: print('\n先到這裡。')
