"""The same conversation as a web page on this computer only. Run: python3 web.py   (opens the browser; Control + C stops it)
Demo only, not investment advice. Made-up numbers only."""
import functools, hashlib, http.server, json, os, secrets, sys, threading, time, urllib.parse, webbrowser
from collections import OrderedDict
import numpy as np
import market as M, engine as E, words as T, session as S, ai, cards, film, gate, say, spans, learn, probe, record, ending, askai, lang, report, carry, facts, yours, choices, whatif, you, chat, letter, tell
HERE = os.path.dirname(os.path.abspath(__file__))
# one colour for each asset, and the colour of the text on it: the only place, every page and report asks for it here
COLORS = [['#1f5b4e', '#fff'], ['#79b7a1', '#121816'], ['#ecd9a0', '#121816'], ['#cfd6d2', '#121816'], ['#b98900', '#fff'], ['#5c86a8', '#fff']]
CLOUD = bool(os.environ.get('IGM_CLOUD'))                           # online: a password, limits, and work only while a request is waiting
KEEP = int(os.environ.get('IGM_ROOMS', 3))                                                         # talks held in memory; each needs up to about 80 MB
BUSY = threading.Lock()                                          # one simulation at a time
BIG = threading.Semaphore(1 if CLOUD else 4)                    # pictures take much memory for a moment: online one at a time
ROOMS = OrderedDict(); ROOMS_LOCK = threading.Lock()
def quiet():
    """The long sums step aside for the page. Only Linux can do this for one thread alone."""
    if not sys.platform.startswith('linux'): return
    try: os.setpriority(os.PRIO_PROCESS, threading.get_native_id(), 10)
    except OSError: pass
class Stop(Exception): pass

class Job:
    """The big table for one set of numbers. It can start before the client presses the button, and is kept for a while: the goal, the certainty and the limits can change without a new run."""
    def __init__(self, c, key): self.c = c; self.key = key; self.whole = False; self.part = 0.; self.over = threading.Event(); self.table = self.ends = None; self.waiting = 0; self.dropped = self.bad = False; threading.Thread(target=self.work, daemon=True).start()
    def tick(self, v):
        self.part = v
        if self.dropped: raise Stop
    def work(self):
        quiet()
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
    """One client. state: working, gap, pick, question, similar, result or error."""
    def __init__(self, client, like=None): self.like = like; self.id = secrets.token_urlsafe(12); self.lock = threading.Lock(); self.film = threading.Lock(); self.tries = self.fan = self.fans = None; self.cards = {}; self.pairs = {}; self.texts = {}; self.ailock = threading.Lock(); self.form = None; self.doubt = None; self.finds = {}; self.questions = []; self.offers = []; self.early = {}; self.changed = []; self.known = (None, None); self.begin(client)
    def begin(self, client): self.cases = OrderedDict(); self.pairs = {}; self.texts = {}; self.finds = {}; self.cards = {}; self.doubt = None; self.client = client; self.s = None; self.state = 'working'; self.part = 0.; self.stage = 'mixes'; self.dropped = False; threading.Thread(target=self.work, daemon=True).start()
    def tick(self, v):
        self.part = max(self.part, v)                             # it can run twice, see below, and never goes back
        if self.dropped: raise Stop
    def work(self):
        quiet()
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
                break
            self.tick(1.); s = S.Session(self.client, like=self.like); good = s.run(self.tick, table, lambda v: setattr(self, 'stage', v))
            with self.lock: self.s = s; self.move() if good else setattr(self, 'state', 'gap')      # gap: not even the best portfolio comes near
        except Stop: pass
        except Exception as e: print('計算出錯：', type(e).__name__, file=sys.stderr); self.state = 'error'
    def fit(self, s):
        if self.known[0] is not s: self.known = (s, say.fit(s))
        return self.known[1]
    def move(self): s = self.s; self.state = 'question' if s.next() else 'result' if s.who else 'similar'
    def whole(self): return S.whole(self.form)                    # the same client when the goals are paid too
    def answers(self): return tuple((q['pair'], q['y']) for q in self.s.log)
    def person(self): return record.make(self.s, self.form)
    def sheet(self, tongue): return facts.sheet(self.s, self.form, self.fit(self.s), tongue, yours.table(yours.side(self.s, self.s.ok[self.s.shown()], self.form, self.whole())))      # what the AI knows about the client
    def view(self):
        s = self.s; out = dict(id=self.id, state=self.state)
        if self.state == 'working': return dict(out, part=self.part, stage=self.stage)
        if not s: return out
        out['fit'] = self.fit(s)
        if self.state in ('question', 'similar', 'result'): out.update(learned=learn.last(s), asked=len(s.log), rounds=s.rounds)
        if self.doubt: out['doubt'] = self.doubt
        if self.state == 'question': out.update(n=s.now['n'], done=len(s.log), least=LEAST, kind=s.now.get('kind'))
        if self.state == 'similar': out.update(similar=choices.page(s, self.form, self.whole()), more=s.no is None and s.one_more() is not None)
        if self.state == 'result': J = choices.rows(s, self.form, self.whole()); out.update(bumpy=s.rounds < s.ROUNDS and cards.others(s, s.shown())['calm'] is not None, near=len(J), at=J.index(s.shown()) if s.shown() in J else 0)
        return out

def has_key():
    try: return ai.USE in ai.MODELS and bool(ai.key(ai.MODELS[ai.USE]['key']))
    except ai.AIError: return False
def room(d):
    with ROOMS_LOCK:
        r = ROOMS.get(d.get('id')) if isinstance(d.get('id'), str) else None
        if r is not None: ROOMS.move_to_end(r.id)                 # in use: the talk that nobody has touched for longest goes first
    if r is None: raise S.Bad('id', '這次對話已經不在了，請重新開始')
    return r

LEAST = 3                                                         # answers needed before the client may skip to the result
ASK = os.environ.get('IGM_ASK') == 'on'                            # Ask AI on the last page. Put away for now: its button stays hidden and its two addresses refuse
def setup(_): return dict(ask=ASK, colors=COLORS, ai=has_key(), cloud=CLOUD, names=say.NAMES)
MADE = OrderedDict(); MADE_LOCK = threading.Lock()                 # talks made before the client asks: page -> [numbers, Room]
def same(c): return json.dumps(c, sort_keys=True)
def ready(d):
    """Does the plan hold: asked by the page with the blocks after every change, and everything for the next page is ready with it. The answer comes when it is done.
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
    if r.state in ('working', 'error') or r.dropped or not r.s: return dict(ok=False)
    if d.get('rest') is True:                                    # the client has stopped changing things: the next page too
        if len(r.s.ok): r.form = r.form or d['client']; tried(r)
        return dict(ok=True)
    with r.lock:
        if d.get('fans') is True:                                # the picture behind every bar, right after the first answer
            if not r.fans: r.fans = carry.fans(r.s)
            return dict(ok=True, fans=r.fans)
        if not r.fan: at = carry.best(r.s); r.fan = dict(at=at, **carry.fan(r.s, carry.steps(r.s)[at]))
        return dict(ok=True, fit=r.fit(r.s), fan=r.fan)
def start(d):
    c = S.clean(d.get('client'))
    with MADE_LOCK: k = next((k for k, v in MADE.items() if v[0] == same(d['client']) and not v[1].dropped and v[1].state != 'error'), None); r = MADE.pop(k)[1] if k is not None else None
    r = r or Room(c); r.form = d['client']
    with ROOMS_LOCK:
        old = ROOMS.pop(d.get('drop'), None) if isinstance(d.get('drop'), str) else None; ROOMS[r.id] = r; gone = [old] if old else []
        while len(ROOMS) > KEEP: gone.append(ROOMS.popitem(last=False)[1])
    if old: r.questions, r.changed = list(old.questions), (old.changed+report.diff(old.form, r.form))[-30:]      # what was asked stays in the record when the plan is changed
    for g in gone: g.dropped = True
    if not CLOUD: threading.Thread(target=ahead, args=(r,), daemon=True).start()
    end = time.time()+2.5                                         # nearly there: no page to wait on
    while r.state == 'working' and time.time() < end: time.sleep(.03)
    return r.view()
def ahead(r):
    """The moving picture, ready before the client gets there."""
    while r.state == 'working' and not r.dropped: time.sleep(.05)
    if r.s and len(r.s.ok) and not r.dropped: tried(r)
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
        elif r.state in ('question', 'similar', 'result') and s.undo(): r.move()
        return r.view()
def reel(d):
    """The lines of the moving picture while everything is worked out."""
    return tried(room(d))
def two(r):
    """The two portfolios next to each other on the page now, in the order in which their buttons are numbered."""
    if r.state != 'question': raise S.Bad('kind', '這一題已經過了')
    return r.s.now['b'], r.s.now['a']
def seen(r, d):
    """What the compare page is worked out with: (key, session, plan). A changed case is kept, so the next questions have it at once."""
    k, form = whatif.read(r.form, d.get('case'))
    if k is None: return None, r.s, r.form
    if k not in r.cases:
        while len(r.cases) > 9: r.cases.popitem(last=False)
        r.cases[k] = whatif.other(r.s, form), form
    return k, *r.cases[k]
def terms(r, d):
    """What the formula sees of the two on the page, the way they were shown. None = the plan as it is."""
    k, s, _ = seen(r, d); return None if k is None else whatif.terms(s, (r.s.now['a'], r.s.now['b']))
def compare(d):
    """The compare screen, see spans.py. ai: the words of the AI for it, which take longer and come on their own."""
    r = room(d)
    if d.get('ai') is True and (r.state != 'question' or d.get('key') and d['key'] != '-'.join(map(str, sorted(map(int, two(r)))))): return dict(yours=None, why='past')      # the page has moved on while the words were asked for: no words, no error
    with r.lock:
        pair = tuple(map(int, two(r))); k = tuple(sorted(pair)); case, s, form = seen(r, d); whole = None if case else r.whole(); w = k, case
        if w not in r.pairs: r.pairs[w] = spans.make(s, *pair, whole)
        got = r.pairs[w]
    if d.get('ai') is True:                                       # what the two mean for this client. First the sheet, which takes a moment, then one question to the AI
        tongue = lang.of(d); h = w, tongue, lang.CUR.get()
        with r.ailock:
            if h not in r.texts:
                with r.lock: now = tuple(sorted(map(int, two(r)))) if r.state == 'question' else None
                if now != k: return dict(yours=None, why='past')      # answered while it waited: do not ask the AI for nothing
                if w not in r.finds: r.finds[w] = yours.findings(s, got, form, whole)
                try: made = yours.talk(r.finds[w], yours.who(s, form), tongue)
                except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(yours=None, why=e.why)
                if made is None: return dict(yours=None, why='unclear')      # not kept, so "again" asks again
                r.texts[h] = made
            return dict(yours=r.texts[h])
    rows = [c['row'] for c in got['cards']]; return dict(got, order=[pair.index(q) for q in rows], key='-'.join(map(str, k)))
def answer(d):
    r = room(d); y = d.get('y')
    if type(y) is not int or not -1 <= y <= 6: raise S.Bad('y', '請按四個按鈕其中一個')
    ask = None; seen = [k for k in ('short', 'middle', 'long') if k in (d.get('seen') or [])]; sure = d.get('sure') is True
    with r.lock:
        s = r.s
        if r.state == 'question' and d.get('n') == s.now['n'] and y in (4, 5, 6) and not r.doubt:
            a, b = s.now['a'], s.now['b']; shown = any(k == tuple(sorted((a, b))) for k, _ in r.pairs)
            if shown and (ask := probe.look(s, y, terms(r, d))):      # nothing counts yet: first the client says whether it stays
                s.doubts.append(dict(n=s.now['n'], pair=s.now['pair'], kind=ask['kind'], text=probe.text(ask))); r.doubt = dict(n=s.now['n'], y=y, kind=ask['kind'], text=s.doubts[-1]['text'])
    if ask:
        threading.Thread(target=rehearse, args=(r, y, d), daemon=True).start()
        with r.lock: return r.view()
    with r.lock:
        if r.state == 'question' and d.get('n') == r.s.now['n']:  # an old or double click changes nothing
            turned = bool(r.doubt) and y == 10-r.doubt['y']
            if r.doubt: r.s.doubts[-1]['reply'] = '改選另一張' if turned else '差不多，選不出來' if y == 5 else '就這樣，不改'; r.doubt = None
            if y < 0:                                             # no recommendation without a few answers and the last check
                if len(r.s.log) < LEAST: raise S.Bad('y', f'先答 {LEAST} 題，才能看推薦')
                r.s.skip()
            else: X = terms(r, d); r.s.answer(y, X=X); r.s.log[-1].update(case=X is not None, seen=[dict(short='前 3 年', middle='大筆支出', long='到最後')[k] for k in seen], turned=turned)
            r.move()
        return r.view()
def rehearse(r, y, d):
    """While the client reads the question back: the next compare screen as if the answer stays, so it is there at once. Everything is put back afterwards, the dice too."""
    with r.lock:
        s = r.s
        if not r.doubt or r.doubt['y'] != y: return
        dice = s.t.rng.bit_generator.state; now = s.now; s.answer(y, X=terms(r, d)); q = s.next()
        if q:
            case, t, _ = seen(r, d); w = tuple(sorted((int(q['a']), int(q['b'])))), case
            if w not in r.pairs: r.pairs[w] = spans.make(t, q['a'], q['b'], None if case else r.whole())
        s.undo(); s.now = now; s.t.rng.bit_generator.state = dice
def tried(r):
    with r.film:
        if not r.tries:
            with BIG: r.tries = film.tries(settle(r.client))
        return r.tries
def story(d):
    """The page at the end. Worked out once for each portfolio."""
    r = room(d)
    with r.lock:
        if r.state != 'result': raise S.Bad('id', '還沒有推薦')
        return end(r)['page']
def end(r):
    s = r.s; k = (s.shown(), r.answers(), s.took)
    if k not in r.cards:
        row = int(s.ok[s.shown()]); c = cards.make(s); page = say.ending(s, c); page['why'] = {**page['why'], 'learned': learn.end(s)}; page.update(who=learn.who(s), tries=[t for t, _ in askai.tries(r.form)], low=low_of(r, row), **ending.make(s, row, r.whole()), back_for=ending.back_for(s), together=report.together(s, r.form, row), **report.wanted(s, r.form)); r.cards[k] = dict(c, page=page)
    return r.cards[k]
def low_of(r, row): z = yours.side(r.s, row, r.form, r.whole()); return dict(low=say.big(z['low']), span=z['span'], money=say.big(r.s.e['money']))      # the lowest point of the first years with bad luck: the same on the last page and in both reports
def made(r, F):
    """The numbers of both reports, worked out once."""
    page = end(r)['page']; k = (r.s.shown(), r.answers(), r.s.took, json.dumps(F, ensure_ascii=False), len(r.changed))
    if getattr(r, 'report', (None,))[0] != k: r.report = k, report.make(r, page, F); r.report[1]['told'] = tell.make(r.report[1])
    return r.report[1], page
def letters(d):
    """The words of the last page and both reports, see letter.py. said and keep: what the client wrote to the AI on the way. told: the fixed sentences for the same boxes, see tell.py. why: no words of the AI, so the page shows told."""
    r = room(d); tongue = lang.of(d); keep = chat.book(d)[0]; said = [chat.short(t, 160) for t in (d.get('said') if isinstance(d.get('said'), list) else [])[-letter.SAID:]]
    with r.lock:
        if r.state != 'result': return dict(text=None, why='past')
        R, page = made(r, report.facts(d.get('facts'))); told = R['told']
    if getattr(ai.NOW, 'off', False) or not has_key(): return dict(text=None, told=told, why='off')
    with r.ailock:
        with r.lock:
            if r.state != 'result': return dict(text=None, why='past')
            C = letter.clues(r, R, page, [t for t in said if t], keep)
        try: got = letter.write(C, tongue, R['taste'])
        except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(text=None, told=told, why=e.why)
        return dict(text=got, told=told, why=None if got else 'unclear')
def reports(d):
    """The two reports of the last page. facts: the client's answers as the page has them, with what was only a first guess."""
    r = room(d)
    with r.lock:
        if r.state != 'result': raise S.Bad('id', '還沒有推薦')
        return made(r, report.facts(d.get('facts')))[0]
def step(d):
    """After the comparisons. take = this one of the similar portfolios (at: its place in the list), bumpy = compare the one at the end with a calmer one, more = one more comparison."""
    r = room(d); what = d.get('what'); at = d.get('at', 0)
    if what not in ('take', 'bumpy', 'more'): raise S.Bad('what', '請選其中一個')
    with r.lock:
        s = r.s
        if what == 'take' and r.state == 'similar':
            J = choices.rows(s, r.form, r.whole())
            if type(at) is not int or not 0 <= at < len(J): raise S.Bad('at', '請選其中一個')
            s.save(); s.alt = J[at] if at else None; s.who = True
        elif what == 'bumpy' and r.state == 'result':
            if s.rounds < s.ROUNDS and (j := cards.others(s, s.shown())['calm']) is not None: s.put(j, s.shown(), 'calm')
        elif what == 'more' and r.state == 'similar' and s.no is None and (pair := s.one_more()): was = you.sides(s)[learn.SWING]; s.put(*pair, 'more'); s.no = dict(side=was)
        r.move(); return r.view()
def helper(d):
    """Ask AI on the last page, see askai.py. pick: one of the ready questions, go: one that an answer offered; both need no AI. text: typed by the client: the AI only says what was meant, and a change comes back as a "go", so the page can say that the model is at work now.
    past: the question before, when something was asked back. Every answer that is not a number says what was understood, why it can not be worked out, and offers up to two questions that can."""
    r = room(d); text = d.get('text'); tongue = lang.of(d); past = d.get('past'); n = d.get('pick'); go = d.get('go'); form = r.form; ch = []; back = ''; f = None
    if r.state != 'result' or not isinstance(form, dict) or not form.get('plan'): raise S.Bad('id', '這一頁已經過了')
    page = story(dict(id=r.id)); s = r.s; typed = False
    if n is not None or go is not None:
        T = askai.tries(form) if go is None else r.offers; k = n if go is None else go
        if type(k) is not int or not 0 <= k < len(T): raise S.Bad('pick', '請選其中一個')
        text, ch = T[k][:2]; kind = 'change'; typed = go is not None and len(T[k]) > 2
    else:
        if not isinstance(text, str) or not text.strip(): raise S.Bad('text', '先寫一句')
        if len(text) > 300: raise S.Bad('text', '太長了，請寫短一點')
        if past is not None and not (isinstance(past, list) and len(past) == 2 and all(isinstance(t, str) and len(t) <= 300 for t in past)): raise S.Bad('text', '資料的格式不對')
        text = text.strip(); typed = True
        try: kind, ch, back = askai.hear(form, text, past, tongue); ch = chat.smaller(ch)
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
            q['other'] = '這樣改，沒有一種組合夠安全。' if not good else '這個組合就不夠穩了，會換成另一個組合。' if q['unsafe'] else '改了以後，照你的喜好會換成另一個組合。' if r.s.took is None and r.s.alt is None and not np.array_equal(s.MX[row], r.s.MX[q['row']]) and abs(s.MX[row]-r.s.MX[q['row']]).sum() > .25 else None
        return dict(say=q['other'])
    with r.ailock:
        h = 'why_'+tongue+lang.CUR.get()
        if h not in q:
            try: q[h] = askai.why(q, tongue, r.sheet(tongue))
            except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(say=None, why=e.why)
        return dict(say=q[h])
LADDER = np.array([[(k+1)//2, k-(k+1)//2-(k > 5), 10-k, 0, 0, k > 5] for k in range(11)])/10      # from all bonds to all stocks: enough to see how often a sum can be reached
def wanted(d):
    """The sum the client wants to have at an age, in today's money: (age, amount), or None."""
    g = d.get('goal')
    if not isinstance(g, dict): return None
    a, v = g.get('age'), g.get('amount')
    if any(isinstance(x, bool) or not isinstance(x, (int, float)) for x in (a, v)) or not 1 <= v <= 1e9: raise S.Bad('goal', '這個數字太大或太小，算不了。')
    return int(a), float(v)
def counted(client, goal):
    """How often the best portfolio is enough with this plan, and how often the sum is there at that age. For the sum: the best of eleven portfolios from calm to bold, of those that hold the plan as well as it can be."""
    c = settle(S.clean(client)); e = E.without_goals(c); R = S.futures(e['years']); best = float(E.search(R, e)); must = E._items(e)[0]['line'].any(); out = dict(best=carry.full(best), level=E.level(best, e['sure']) if must else 'green')
    if goal:
        y = goal[0]-int(client['plan']['age'])
        if not 1 <= y <= e['years']: raise S.Bad('goal', '那個年紀不在這個計畫裡。')
        got = []
        for w in LADDER[E.allowed(LADDER, e)]: V, lost, _ = E.fates(R, w, e); got.append((float((lost == 0).mean()), float((V[:, y]/(1+c.get('grow', 0.))**y >= goal[1]).mean())))
        line = min(e['sure'], max(h for h, _ in got))-1e-9; out['goal'] = carry.full(max(g for h, g in got if h >= line))
    return out
def attempt(d):
    """How often this plan is enough. The chat on the blocks page asks this for every change it shows."""
    return dict(ok=True, **counted(d.get('client'), wanted(d)))
def seek(d):
    """The smallest change that is enough. clients: the same plan with more and more of one change, drawn by the page. Halved again and again, so forty of them take about six counts. at None = not even the last one is enough, and the numbers are of that one."""
    L = d.get('clients'); goal = wanted(d); got = {}
    if not isinstance(L, list) or not 1 <= len(L) <= 60: raise S.Bad('clients', '這個改法算不了。')
    def ok(i):
        if i not in got: got[i] = counted(L[i], goal)
        return got[i]['goal'] >= 90 if goal else got[i]['level'] == 'green'
    lo, hi = 0, len(L)-1
    if not ok(hi): return dict(ok=True, at=None, **got[hi])
    while lo < hi: m = (lo+hi)//2; lo, hi = (lo, m) if ok(m) else (m+1, hi)
    ok(hi); return dict(ok=True, at=hi, **got[hi])
def looking(r, d, page):
    """The numbers of the page the client looks at, for the chat: (facts, session, plan)."""
    s = r.s; form = r.form
    if page == 'chart': return facts.sheet(s, form, r.fit(s), None), None, form
    if page == 'cmp':
        a, b = two(r); case, t, form = seen(r, d); whole = None if case else r.whole(); w = tuple(sorted((int(a), int(b)))), case
        if w not in r.pairs: r.pairs[w] = spans.make(t, a, b, whole)
        got = r.pairs[w]
        if w not in r.finds: r.finds[w] = yours.findings(t, got, form, whole)
        x, y = r.finds[w]['names']; return dict(left=x, right=y, 比較=r.finds[w], 更多={n: chat.one(t, c['row'], form, whole) for n, c in zip((x, y), got['cards'])}, 計畫=facts.light(t, r.fit(t))), s, form
    if page == 'sim': P = choices.page(s, form, r.whole()); return dict(這幾個組合={q['name']: dict(離偏好=q['far'], 差在哪=q['apart'] or '最靠近', **chat.one(s, int(s.ok[j]), form, r.whole())) for q, j in zip(P['rows'], choices.rows(s, form, r.whole()))}, 怎麼看出來的=P['why']), s, form
    page_ = end(r)['page']; return dict(結果=askai.shown(s, page_), 各個時候的錢=yours.table(yours.side(s, int(s.ok[s.shown()]), form, r.whole())), 計畫=facts.sheet(s, form, r.fit(s), None)), s, form
SHORT = '（這裡最短算 1 年）'
def talk(d):
    """One message to the AI at the side of a page, see chat.py. On the page with the blocks a change comes back as it was understood and the page draws it and asks attempt() for the count. On the last page the model works it out here."""
    page = d.get('page'); text = d.get('text'); tongue = lang.of(d); keep, last = chat.book(d); r = s = None; form = None
    if page not in chat.PAGES: raise S.Bad('page', '這一頁不能問')
    if not isinstance(text, str) or not text.strip(): raise S.Bad('text', '先寫一句')
    if len(text) > 300: raise S.Bad('text', '太長了，請寫短一點')
    text = text.strip()
    if page == 'q6':
        k = d.get('at'); L = d.get('here') if isinstance(d.get('here'), list) else []; facts_ = dict(help=chat.help_(k, tongue), filled_in={chat.short(a, 40): chat.short(b, 40) for a, b in [q for q in L if isinstance(q, list) and len(q) == 2][:10]}, 接下來=['年紀和錢', '每月收入和花費', '退休', '以後的大事', '把計畫畫成積木，看錢夠不夠'])
    else:
        if page == 'chart':
            if not ready(dict(client=d.get('client'), who=d.get('who')))['ok']: return dict(kind='off', why='busy')
            with MADE_LOCK: r = next((v[1] for v in MADE.values() if v[0] == same(d.get('client'))), None)
            if r is None: return dict(kind='off', why='busy')
            r.form = r.form or d['client']
        else: r = room(d)
        with r.lock:
            if page != 'chart' and r.state != dict(cmp='question', sim='similar', done='result')[page]: raise S.Bad('kind', '這一頁已經過了')
            facts_, s, form = looking(r, d, page)
    old = False
    if s is None and d.get('id'):                                # back from the comparisons: what was chosen there still counts for the talk
        try: q = room(d); s = q.s if q.s.log else None; old = page == 'q6' or q.form != form
        except S.Bad: pass
    try: got = chat.ask(page, text, tongue, facts_, form, s, keep, last, old, *chat.results(d) if page == 'chart' else ())
    except ai.AIError as e: print('AI：', e, file=sys.stderr); return dict(kind='off', why=e.why)
    except ValueError: return dict(kind='off', why='no')
    if page != 'done' or got['kind'] not in ('change', 'earliest'): return got
    s = r.s; stop = askai.stop_of(form['plan']); out = dict(kind='table', keep=got['keep'], cases=[])
    if got['kind'] == 'earliest':
        y = askai.stops(s, form, r); return dict(kind='fixed', keep=got['keep'], say=askai.reason(form, dict(what='retire'), '') if not stop else f'同樣的組合，最早大約 {y} 歲可以停止工作。' if y else '只改停止工作的年紀，還找不到夠用的。')
    for ch in [[c] for c in got['changes']] if got['apart'] else [got['changes']]:
        w = askai.work(s, form, ch); w.pop('form', None)
        if w.get('no'): out['cases'].append(dict(no=askai.reason(form, w['bad'], w['no']))); continue
        if any(c.get('short') for c in ch): w['said'] += SHORT
        first, _ = askai.direct(s, form, w, ch, r); why = [] if w['same'] else askai.causes(ch, form); out['cases'].append(dict(said=w['said'], rows=w['rows'], first=first, why=why, unsafe=w['unsafe'], same=w['same']))
    return out
GET = {'/api/setup': setup, '/api/state': state}; POST = {'/api/start': start, '/api/ready': ready, '/api/reel': reel, '/api/compare': compare, '/api/answer': answer, '/api/step': step, '/api/back': back, '/api/story': story, '/api/report': reports, '/api/letter': letters, '/api/talk': talk, '/api/try': attempt, '/api/seek': seek, **({'/api/helper': helper, '/api/helped': helped} if ASK else {})}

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
        ai.NOW.off = d.get('ai') == 'off'                         # the link without AI: whatever is asked for, ai.ask refuses
        lang.use(d)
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
            if not 0 < n <= (200000 if self.path == '/api/seek' else 40000) or 'application/json' not in (self.headers.get('Content-Type') or ''): raise ValueError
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
