"""Two moments in the comparisons where it is worth asking once more, both found by the program and never by the AI.
clash: the answer does not fit what the answers before it taught. blind: the side taken is clearly behind on a page that was never opened.
Nothing here says which side is right. An answer counts only once, after the client has said whether it stays."""
import re
import numpy as np
import engine as E, learn, say
ODD = .20; AFTER = 2                                             # clash: the answer had less than this chance before it was given, and at least so many answers came before
BEHIND = {'運氣差的話': (.05, 3), '一般情況': (.30, 12)}            # blind: at least this part less money than the other side, and at least so many months of living. From made-up talks of two clients: who takes the bolder side is behind by 1 to 9% and only with bad luck, who takes the calmer one by 50 to 90% in the usual case at the end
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
def chance(s, y):
    """How likely this answer was, from what was known before it."""
    t, q = s.t, s.now; a, b = q['pair']; S = t.part if q['part'] else t.S; return float(t.p() @ E.three(S[:, a]-S[:, b])[:, y-4])
def clash(s, y):
    if y not in (4, 6) or len(s.log) < AFTER or chance(s, y) >= ODD: return None
    F = s.F; me, other = (F[r] for r in taken(s.now, y)); got = []
    for k in (learn.SWING, learn.PAY):
        if not learn.seen(s, s.now, k) or not learn.asked(s, k): continue
        m, d, up = learn.belief(s.t, s.t.lp, k); way = int(m > .5); now = int(me[8] < other[8]) if k == learn.SWING else int(me[4] > other[4])
        if now != way and learn.side(m, d, up) == way: got.append((abs(m-.5), k, way, now))
    if not got: return None
    _, k, way, now = max(got); return dict(kind='clash', quote=quote(s, SAID[k, now]), was=learn.LEVEL[k, way], now=PICKED[k, now], chance=chance(s, y))
def blinds(s, d, y):
    """Every way in which the side taken is clearly behind on a page. behind: how many times the least that counts. d: the compare screen, see spans.make."""
    if y not in (4, 6): return []
    me = [c['row'] for c in d['cards']].index(taken(s.now, y)[0]); out = []; month = s.c['living'] if s.c['living'] >= 100 else .01*s.e['money']
    for i, (p, m) in enumerate(zip(d['pages'], d['marks'])):
        if not m: continue
        for n, v in m['money']:
            part, months = BEHIND[n]; far = 1-v[me]/max(v[1-me], 1.)
            if far >= part and v[1-me]-v[me] >= months*month: out.append(dict(kind='blind', quote=quote(s, '退休|養老|老了' if p['key'] == 'long' else re.escape(p.get('mark') or '沒有這個')), page=i, tab=p['tab'], luck=n, when=m['when'], mine=v[me], other=v[1-me], behind=far/part))
    return out
def look(s, d, y, seen):
    """What to ask before this answer counts, or None. seen: the pages that were opened."""
    if s.now.get('kind') or len(s.doubts) >= MOST or any(q['pair'] == s.now['pair'] for q in s.doubts): return None
    if (c := clash(s, y)): return c
    if any(q['kind'] == 'blind' for q in s.doubts): return None
    b = [b for b in blinds(s, d, y) if d['pages'][b['page']]['key'] not in seen]; return max(b, key=lambda b: b['behind']) if b else None
def ahead(s, d):
    """What could be asked after each answer, for the AI to put into words before the client chooses: {(answer, page or None): question}."""
    if s.now.get('kind') or len(s.doubts) >= MOST or any(q['pair'] == s.now['pair'] for q in s.doubts): return {}
    out = {}
    for y in (4, 6):
        if (c := clash(s, y)): out[y, None] = c; continue        # comes first, so no other one can come up
        if any(q['kind'] == 'blind' for q in s.doubts): continue
        for b in sorted(blinds(s, d, y), key=lambda b: b['behind']): out[y, b['page']] = b
    return out
def text(q, side):
    """The fixed words, for when the AI is not ready. side: 左邊 or 右邊."""
    if q['kind'] == 'clash': return (f'你一開始說「{q["quote"]}」，這次選了{q["now"]}。' if q.get('quote') else f'前面看起來你{q["was"]}，這次選了{q["now"]}。')+'還是想選這張嗎？'
    return (f'你說過「{q["quote"]}」。' if q.get('quote') else '')+f'「{q["tab"]}」你還沒看。{q["when"]}{q["luck"]}，這邊大約有 {say.big(q["mine"])}，另一邊有 {say.big(q["other"])}。先看一眼嗎？'
