"""The compare page with a changed case: a block of the plan larger or smaller, or another age to retire. Only what is shown for the two portfolios on the page changes, and what the answer teaches.
The plan, the portfolios that are safe enough and the one at the end are never touched."""
import copy, json
import numpy as np
import askai, engine as E, report, session as S, spans
MOST = 30; STEP = 5; SOONER = 10; LATER = 5                       # percent up or down, and years earlier or later
def read(form, d):
    """(key, the changed plan), or (None, None) when nothing is changed. d: {size: {block: percent}, stop: years}."""
    if d in (None, {}): return None, None
    size = d.get('size') or {} if isinstance(d, dict) else None; years = d.get('stop') or 0 if isinstance(d, dict) else 0; bad = S.Bad('case', '這個情況沒辦法算，請換一個。')
    if not isinstance(size, dict) or type(years) is not int or not -SOONER <= years <= LATER or any(type(v) is not int or abs(v) > MOST or v % STEP for v in size.values()): raise bad
    size = {k: v for k, v in sorted(size.items()) if v}; f = copy.deepcopy(form)
    if not size and not years: return None, None
    for k, v in size.items():
        change = next((i[4] for i in report.items(f) if i[0] == k and k != 'have'), None)
        if change is None: raise bad
        f = change(1+v/100)
    try:
        if years: askai.one(f, dict(what='retire', years=years))      # the pension does not start earlier
    except askai.No: raise bad
    return json.dumps([size, years], sort_keys=True), f
def other(s, form):
    """The same talk seen with the changed plan: the same portfolios in the same futures, and the same moment in the second question."""
    spans.middle(s); t = copy.copy(s); [t.__dict__.pop(k, None) for k in ('views_', 'sides_', 'ways_')]; t.c = S.clean(form); t.e = E.without_goals(t.c); return t
def terms(t, rows):
    """What the formula sees of these portfolios with the changed plan."""
    W = t.MX[list(rows)]; return E.terms(dict(client=t.e, table=E.simulate(S.futures(t.e['years']), W, t.e)), np.arange(len(W)))
