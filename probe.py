"""The moment in the comparisons where it is worth asking once more, found by the program and never by the AI: the answer does not fit what the answers before it taught.
Nothing here says which side is right. An answer counts only once, after the client has said whether it stays."""
import re
import numpy as np
import engine as E, learn, say
ODD = .20; AFTER = 2                                             # clash: the answer had less than this chance before it was given, and at least so many answers came before
MOST = 2                                                         # times in one talk that the client is stopped
PICKED = {(learn.SWING, 1): '比較穩的那邊', (learn.SWING, 0): '比較衝的那邊', (learn.PAY, 1): '配息比較多的那邊', (learn.PAY, 0): '配息比較少的那邊'}
SAID = {(learn.SWING, 0): '跌|虧|賠|睡不著|怕|變少|不敢|緊張|穩', (learn.SWING, 1): '不怕|沒關係|放得住|多賺|衝|長大', (learn.PAY, 1): '不需要配息|不用配息', (learn.PAY, 0): '配息|固定的錢|領'}      # what the client may have said that does not fit the side taken now
def quote(s, pattern):
    """A short piece of the client's own words in the talk that fits, word for word, or None. Never the same one twice."""
    used = ' '.join(q['text'] for q in s.doubts)
    for t in getattr(s, 'heard', None) or []:
        for c in re.split(r'[，。,.！？!?；;\n]', t):
            c = re.sub(r'^(我|然後|還有|而且|因為)+', '', c.strip())
            if 4 <= len(c) <= 24 and re.search(pattern, c) and c not in used: return c
def taken(q, y): return (q['a'], q['b']) if y == 4 else (q['b'], q['a'])      # rows of the table: the side taken, the other one
def chance(s, y, X=None):
    """How likely this answer was, from what was known before it."""
    t, q = s.t, s.now; return float(t.p() @ E.three(t.ahead(q['pair'], q['part'], X))[:, y-4])
def clash(s, y, X=None):
    if y not in (4, 6) or len(s.log) < AFTER or chance(s, y, X) >= ODD: return None
    F = s.F; me, other = (F[r] for r in taken(s.now, y)); got = []
    for k in (learn.SWING, learn.PAY):
        if not learn.seen(s, s.now, k) or not learn.asked(s, k): continue
        m, d, up = learn.belief(s.t, s.t.lp, k); way = int(m > .5); now = int(me[8] < other[8]) if k == learn.SWING else int(me[4] > other[4])
        if now != way and learn.side(m, d, up) == way: got.append((abs(m-.5), k, way, now))
    if not got: return None
    _, k, way, now = max(got); return dict(kind='clash', quote=quote(s, SAID[k, now]), was=learn.LEVEL[k, way], now=PICKED[k, now], chance=chance(s, y, X))
def look(s, y, X=None):
    """What to ask before this answer counts, or None."""
    return None if s.now.get('kind') or len(s.doubts) >= MOST or any(q['pair'] == s.now['pair'] for q in s.doubts) else clash(s, y, X)
def text(q):
    """The words of the question. Always these, never from the AI."""
    return (f'你一開始說「{q["quote"]}」，這次選了{q["now"]}。' if q.get('quote') else f'前面看起來你{q["was"]}，這次選了{q["now"]}。')+'還是想選這張嗎？'
