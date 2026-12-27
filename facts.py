"""The one sheet about a client that goes to the AI wherever it explains or answers. Only facts the program knows, short, the same words everywhere, and a list of what was never asked."""
import engine as E, askai, lang, learn, report, say
UNKNOWN = ['稅和帳戶種類', '貸款以外的債', '別處的存款', '家人的收入', '保險', '健康', '投資經驗']
def month(v): return f'每月 {lang.snap(v):,.0f} 元'
def much(v): return say.T.short(lang.snap(v))
def path(l, stop):
    """A line as its parts: now, the ages in between where it bends, the last year before retiring, after retiring. Never two amounts for one age."""
    l = [tuple(p) for p in l]; out = {'現在': month(l[0][1])}; work = [p for p in l if not stop or p[0] < stop]; after = [p for p in l if stop and p[0] >= stop]
    seen = l[0][1]
    for i, (a, v) in enumerate(work[1:], 1):
        if i+1 < len(work) and work[i+1][0] == a or a == l[-1][0]: continue      # a jump has two points: only what it becomes counts
        if stop and a == stop-1: continue
        if abs(v-seen) >= 10: out[f'{a} 歲'] = month(v); seen = v
    if stop:
        last = next((v for a, v in reversed(work)), l[0][1])
        if abs(last-l[0][1]) >= 10: out['退休前最後一年'] = month(last)
        out['退休後'] = month(after[-1][1] if after else last)
    return out
def big(b):
    l = b['points']; one = l[-1][0] <= l[0][0]+1; kind = '收入' if b['dir'] == 'in' else '需求，要付' if b['must'] else '目標，錢夠才做，沒有算進夠不夠，剩多少錢的數字裡也沒有'
    if len(l) > 2 and l[1][0] == l[0][0]+1 and l[2][0] == l[1][0]: pay = f'先付 {much(l[0][1]*12)}，之後{month(l[2][1])}，到 {l[-1][0]} 歲'
    elif one: pay = f'一次 {much(l[0][1]*12)}'
    else: pay = f'{month(l[0][1])}，到 {l[-1][0]} 歲'
    return dict(名稱=b['name'], 年紀=f'{l[0][0]} 歲', 多少=pay, 要不要緊=kind)
def light(s, fit):
    if not fit['must']: return {'結果': '沒有一定要付的錢'}
    n = lambda v: '不到 1 個' if v < 1 else f'{v} 個'; return {'結果': '沒有組合夠用' if fit['level'] == 'red' else '還可以，但沒有到很穩，計畫可能要再調整' if fit['level'] == 'yellow' else '只放現金就夠用' if s.zone == 1 else '要投資才夠用', '夠用的意思': f'一定要付的錢都付得出來。100 個你裡 {fit["sure"]} 個以上是很穩，{round(100*E.OKAY)} 個以上還可以', '適合的組合': f'{fit["total"]:,} 種裡有 {fit["count"]:,} 個', '只放現金，100 個你裡夠用': n(fit['cash']), '最好的組合，100 個你裡夠用': n(fit['best']), '最好的組合，100 個你裡不夠': n(100-fit['best'])}
def left(p, age):
    """What is left of a month at this age: pay less living costs and the big things that run then. The AI must not calculate, so it is given."""
    at = lambda l: next((v0 if a1 == a0 else v0+(v1-v0)*(age+.5-a0)/(a1-a0) for (a0, v0), (a1, v1) in zip(l, l[1:]) if a0 <= age+.5 <= a1), 0.); v = at(p['income'])-at(p['living'])
    for b in p['blocks']:
        if not b.get('off') and b['points'][-1][0] > b['points'][0][0]+1: v += at(b['points'])*(1 if b['dir'] == 'in' else -1)
    return f'每月剩下約 {lang.snap(v):,.0f} 元' if v >= 5 else f'每月不夠約 {lang.snap(-v):,.0f} 元，從投資的錢拿' if v <= -5 else '剛好打平'
def sheet(s, form, fit, tongue='zh', table=None):
    p = (form or {}).get('plan'); out = {}
    if p:
        stop = askai.stop_of(p); out = {'年齡': f'{p["age"]} 歲', '現在拿來投資的錢': much(form['money']), '停止工作': f'{stop} 歲' if stop else '已經退休', '計畫算到': f'{p["end"]} 歲', '收入': path(p['income'], stop), '生活費，不含下面的大事': path(p['living'], stop), '收入減掉所有花費': {'現在': left(p, p['age']), **({'剛退休': left(p, stop), '最後': left(p, p['end']-1)} if stop else {'最後': left(p, p['end']-1)})}, '大事': [big(b) for b in p['blocks'] if not b.get('off')] or '沒有'}
    out['計畫撐不撐得住'] = light(s, fit)
    if s.log: out['從選擇學到的'] = [f'{q["name"]}：{q["text"]}'+(q['sure'] or '') for q in learn.end(s)['parts']]
    if table: out['這個組合，在幾個時候的錢，目標也算進去'] = table
    out['沒有問過，所以不知道'] = UNKNOWN; return lang.local(out, tongue)
