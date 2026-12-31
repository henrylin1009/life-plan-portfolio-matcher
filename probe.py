"""Finds the answers in the comparisons that do not fit what the answers before them taught. Found by the program and never by the AI, and nothing here says which side is right."""
import numpy as np
import engine as E, learn
ODD = .20; AFTER = 2                                             # clash: the answer had less than this chance before it was given, and at least so many answers came before
def taken(q, y): return (q['a'], q['b']) if y == 4 else (q['b'], q['a'])      # rows of the table: the side taken, the other one
def chance(s, y, X=None):
    """How likely this answer was, from what was known before it."""
    t, q = s.t, s.now; return float(t.p() @ E.three(t.ahead(q['pair'], q['view'], X))[:, y-4])
def odd(s, y, X=None):
    """True = this answer points the other way than what the answers before it taught. The client is never stopped for it, only the report for the adviser says so."""
    if s.now.get('kind') or y not in (4, 6) or len(s.log) < AFTER or chance(s, y, X) >= ODD: return False
    F = s.F; me, other = (F[r] for r in taken(s.now, y))
    for k in (learn.SWING, learn.PAY):
        if not learn.seen(s, s.now, k) or not learn.asked(s, k): continue
        m, d, up = learn.belief(s.t, s.t.lp, k); way = int(m > .5); now = int(me[8] < other[8]) if k == learn.SWING else int(me[4] > other[4])
        if now != way and learn.side(m, d, up) == way: return True
    return False
