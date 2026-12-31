"""Everything that is known about one client, in one place. For the report to the adviser. Only facts: nothing is guessed here."""
import lang, say, spans
mix = lambda s, r: spans.held_mix(s, r)
def situation(s, form):
    plan = (form or {}).get('plan'); c = s.c
    if not plan: return plain(s)
    old = lambda a: f'{a} 歲'; month = lambda v: f'每月 {v:,.0f}'; path = lambda l: '、'.join(dict.fromkeys(f'{old(a)}{month(v)}' for a, v in l)); out = {'年齡': old(plan['age']), '拿來投資的錢': say.big(c['money']), '算到': old(plan['end']), '收入': path(plan['income']), '生活費': path(plan['living'])}; big = []
    for b in plan.get('blocks') or []:
        if b.get('off'): continue
        l = b['points']; t = f'{b["name"]}（{"收入" if b["dir"] == "in" else "需求" if b["must"] else "目標，沒有算進夠不夠"}）：'
        if len(l) > 2 and l[1][0] == l[0][0]+1 and l[2][0] == l[1][0]: t += f'{old(l[0][0])}先付 {say.big(l[0][1]*12)}，之後{month(l[2][1])}，到 {old(l[-1][0])}'
        elif l[-1][0] <= l[0][0]+1: t += f'{old(l[0][0])}一次 {say.big(l[0][1]*12)}'
        else: t += f'{old(l[0][0])}到 {old(l[-1][0])}，{month(l[0][1])}'
        big.append(t)
    return {**out, '大事和其他': big} if big else out
def plain(s):
    c = s.c; at = lambda y: say.when(s, y) if y else '今天'; out = {}
    if c.get('age'): out['年齡'] = f'{c["age"]} 歲'
    out['拿來投資的錢'] = say.big(c['money']); out['算到'] = say.when(s, c['years'])
    row = lambda n: f'{at(n["start"])}到 {say.when(s, n["end"])}，每月約 {say.big(n["monthly"]*(n.get("shape") or [[0, 1]])[0][1])}'+(f'，之後慢慢變成約 {say.big(n["monthly"]*n["shape"][-1][1])}' if n.get('shape') else '')
    out['收入'] = [row(n) for n in c['ins']]; out['支出'] = [(f'{n["kind"]}：' if n.get('kind') else '')+row(n) for n in c['outs']]
    names = c.get('names') or []; out['大事'] = [f'{names[j] if j < len(names) else "大筆支出"}，{say.when(s, n["year"])}，{say.big(n["amount"])}，{"需求" if n["must"] else "目標，沒有算進夠不夠"}' for j, n in enumerate(c['needs'])]
    return {k: v for k, v in out.items() if v}
def held(s, r):
    f = s.F[r]; return dict(內容=mix(s, r), 每年起伏=f'{f[8]*100:.0f}%', 每年配息和利息=f'{f[4]*100:.1f}%', 壞的一年=f'10{lang.EG} 萬大約剩 {10*(1+min(float(f[9]), 0)):.1f}{lang.EG} 萬' if f[9] < -.005 else '幾乎不跌')
def make(s, form=None):
    out = {'客戶的情況（今天的錢）': situation(s, form)}
    past = []
    for q in s.log:
        l, r = spans.sides(s, q['a'], q['b']); y = q['y']; left = (q['a'] if y == 4 else q['b']) == l; name = ('比較穩', '比較衝') if q.get('view') in ('short', 'long') or not q.get('view') and (s.F[r, 8] >= 1.25*s.F[l, 8] or abs(s.F[l, 4]-s.F[r, 4]) < .01) else ('配息較少', '配息較多') if s.F[l, 4] < s.F[r, 4] else ('配息較多', '配息較少'); got = '差不多，選不出來' if y == 5 else f'選了{"左邊" if left else "右邊"}，{name[0 if left else 1]}的那個'
        past.append(dict(題=q['n'], 左邊=held(s, l), 右邊=held(s, r), 答案=got, 打開看過的頁=q.get('seen') or []))
    if past: out['每一題'] = past
    return out
