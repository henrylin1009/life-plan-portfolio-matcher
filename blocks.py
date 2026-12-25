"""From the picture to the program. One kind of block for everything: a row of points [age, dollars a month], straight between them; two points at the same age are a step.
A block: name, dir ('in' or 'out'), points, must (False = would like it), loan (the last stretch is a loan: borrowed at the prices of the year it starts, then the same amount to the end), until (the id of the block whose start ends this one), off (not counted now).
All amounts are in today's prices. The area under a block is the money that is paid, to the dollar."""
PENSION = '退休金'
FAINT = .5                                                       # dollars a month: less than this is nothing
def years_of(pts):
    """What is paid in each year between the first and the last point: the middle of that year, so that the sum over the years is the area."""
    out = []
    for (a, v), (b, w) in zip(pts, pts[1:]): out += [(y, v+(w-v)*(y+.5-a)/(b-a)) for y in range(a, b)]
    return out
def ends(blocks, last):
    """Linked ends: a block that stops when another one starts moves with it. Without the other one it goes on to the end."""
    start = {b['id']: b['points'][0][0] for b in blocks if b.get('id') is not None and not b.get('off')}; out = []
    for b in blocks:
        p = [list(q) for q in b['points']]
        if b.get('until') is not None: p[-1][0] = max(p[-2][0]+1, start.get(b['until'], last) if b['until'] != b.get('id') else last)
        out.append({**b, 'points': p})
    return out
def pieces(b, events=True):
    """Cut a block at its steps. Each piece: from, to, the points, once (a year on its own between steps: paid in one go), loan."""
    p = b['points']; runs = [[p[0]]]
    for q in p[1:]:
        if q[0] == runs[-1][-1][0]: runs.append([q])
        else: runs[-1].append(q)
    runs = [r for r in runs if len(r) > 1]; return [dict(a=r[0][0], b=r[-1][0], points=r, once=events and r[-1][0]-r[0][0] == 1, loan=bool(b.get('loan')) and r is runs[-1]) for r in runs]
def line(r, age, end, **more):
    """One piece as a line of the form: the first year, and the other years as a part of it. None = nothing is paid."""
    ys = [(y, v) for y, v in years_of(r['points']) if age <= y < end]; top = max((v for _, v in ys), default=0.)
    if top < FAINT: return None
    while ys[0][1] < max(FAINT, top/900): ys.pop(0)
    first, n = ys[0][1], len(ys); at = {y: v/first for y, v in ys}; keep = [y for i, (y, v) in enumerate(ys) if i in (0, n-1) or abs(ys[i-1][1]+ys[i+1][1]-2*v) > 1e-6*top]
    out = dict(monthly=first, start=ys[0][0]-age, end=ys[-1][0]+1-age, **more)
    if any(abs(at[y]-1) > 1e-9 for y in keep): out['shape'] = [[y-age+1, at[y]] for y in keep]
    if r['loan']: out['flat'] = True
    if r['once']: out['once'] = True
    return out
def check(d, bad):
    """The picture from outside. bad(text) raises. Returns the arguments for rows()."""
    real = lambda v, lo, hi: isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi; age, end = d.get('age'), d.get('end')
    if type(age) is not int or type(end) is not int or not 18 <= age < end <= 100: bad('圖上的年紀不對')
    def pts(p, whole):
        if not isinstance(p, list) or not 2 <= len(p) <= 16 or any(not isinstance(q, list) or len(q) != 2 or type(q[0]) is not int or not age <= q[0] <= end or not real(q[1], 0, 1e8) for q in p): bad('圖上有一個點不對')
        if any(a[0] > b[0] for a, b in zip(p, p[1:])) or p[0][0] == p[-1][0] or p[0][0] == p[1][0] or p[-1][0] == p[-2][0] or any(a[0] == c[0] for a, c in zip(p, p[2:])) or whole and (p[0][0] != age or p[-1][0] != end): bad('圖上的點次序不對')
        return p
    B = d.get('blocks') or []
    if not isinstance(B, list) or len(B) > 10 or any(not isinstance(b, dict) or b.get('dir') not in ('in', 'out') or type(b.get('id')) is not int or type(b.get('until')) not in (int, type(None)) or any(not isinstance(b.get(k) or False, bool) for k in ('must', 'loan', 'off')) for b in B): bad('圖上有一塊不對')
    if len({b['id'] for b in B}) < len(B): bad('圖上有一塊不對')
    stop = d.get('stop')
    if type(stop) not in (int, type(None)) or stop is not None and not -1 <= stop <= end: bad('圖上停止工作的年紀不對')
    return dict(age=age, end=end, stop=stop, income=pts(d.get('income'), True), living=pts(d.get('living'), True), blocks=[dict(id=b['id'], name=str(b.get('name') or '其他')[:14], dir=b['dir'], must=bool(b.get('must')), loan=bool(b.get('loan')), off=bool(b.get('off')), until=b.get('until'), points=pts(b.get('points'), False)) for b in B])
def rows(age, end, income, living, blocks, grow=2.1, stop=None):
    """The lines of the form. income, living: points from `age` to `end`. grow: how much prices rise, percent.
    A sum that must be paid is given at the price of its day. One that the client would like stays in today's prices, and brings along what follows: the payments after it, and the lines that end because of it (rent).
    Those lines are not cut short in what must be paid: without the house the rent goes on.
    stop: the age at which the work ends, 0 = no such moment on the picture. A step before it is a new salary, not a pension. None = the first step is the stop."""
    ins, outs, needs = [], [], []; whole = lambda pts, kinds, **o: [{**r, **(o if not k else {})} for n, p in enumerate(pieces(dict(points=pts), False)) for k in [min(n, 1) if stop is None else int(0 < stop <= p['a'])] if (r := line(p, age, end, kind=kinds[k]))]
    ins += whole(income, ('薪水', '退休金'), pay=True); outs += whole(living, ('每月花費', '停下來以後的花費')); live = [b for b in ends(blocks, end) if not b.get('off') and b['points'][0][0] < end]
    pension = lambda b: stop and b['dir'] == 'in' and b['name'] == PENSION and b['points'][0][0] >= stop and b['points'][-1][0] >= end      # the money after the work, to the end: the same line as when it was drawn together with the pay
    for b in live:
        if pension(b): ins += [r for p in pieces(b, False) if (r := line(p, age, end, kind=PENSION))]
    bought = {}                                                  # wishes that start with a sum: id -> its need
    for b in live:
        if pension(b): continue
        name, cut = b['name'], [p for p in pieces(b) if line(p, age, end)]
        if b['dir'] == 'in': ins += [line(p, age, end, kind=name, extra=True) for p in cut]; continue
        if b.get('must'):
            for p in cut:
                r = line(p, age, end, kind=name, extra=True)
                if not p['once']: outs.append(r); continue
                y = max(1, r['start']); needs.append(dict(kind=name, year=y, amount=12*r['monthly']*(1+grow/100)**y, must=True))
            continue
        k = next((i for i, p in enumerate(cut) if p['once']), len(cut))
        outs += [{**(r := line(p, age, end, kind=name, extra=True)), 'less': r['monthly']} for p in cut[:k]]
        if k < len(cut):
            r = line(cut[k], age, end); n = dict(kind=name, year=max(1, r['start']), amount=12*r['monthly'], must=False, then=[line(p, age, end) for p in cut[k+1:]], stops=[]); needs.append(n)
            if cut[k]['a'] == b['points'][0][0] and b.get('id') is not None: bought[b['id']] = n
    for b in live:                                               # the lines that a wish would end: in full, and the part that is saved
        n = bought.get(b.get('until'))
        if n is None or b['dir'] == 'in' or b['until'] == b.get('id'): continue
        last = pieces(b)[-1]; a, v = b['points'][-1]
        if v < FAINT or a >= end: continue
        r = dict(kind=b['name'], monthly=v, start=a-age, end=end-age, extra=True, **({} if b.get('must') else {'less': v}), **({'flat': True} if last['loan'] else {})); outs.append(r); n['stops'].append({k: r[k] for k in ('monthly', 'start', 'end', 'flat') if k in r})
    return dict(ins=ins, outs=outs, needs=[{k: v for k, v in n.items() if v != []} for n in needs])
