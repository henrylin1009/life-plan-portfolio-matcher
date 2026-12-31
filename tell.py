"""The fixed sentences of the last page and both reports, for the version without AI and for the moment the AI does not answer. The page puts them into the same boxes as the words of the AI.
Four questions an adviser always answers, one general sentence each: 1 need, is it enough. 2 care, what the choices lean to. 3 match, what this portfolio gives and costs. 4 check, the amount that matters most.
A careful tone: what the simulation shows, never a promise, never an order. Every number comes from the report. The English is in lang.txt, like all other texts."""
ENOUGH = 90; SMALL = 5; HELPS = 3                                           # of 100: steady enough; a loss smaller than this makes little difference
LOW, HIGH = .3, .6                                               # up to this much in stocks counts as few ups and downs, from this much as many
STOCKS = (0, 1, 4, 5)
ASK = dict(inc='薪水穩不穩？中間會不會中斷？', pen='退休金每月真的有 {}嗎？', have='這 {}，都可以拿來投資嗎？', out='現在每月大約花 {}，對嗎？', rout='退休後每月大約花 {}，對嗎？')
LEAN = dict(calm='你的選擇比較偏穩', bold='你的選擇比較偏衝', pay='你比較想每年多領一點')
def times(v): return '不到 1 種' if v < 1 else f'{v} 種'
def way(q): return f'少了{q["name"]}的花費' if q['kind'] == 'off' else f'晚 {q["by"]} 年退休' if q['kind'] == 'later' else '每月少花一成'
def lived(R):
    """The hundred lives of the plan, when the page sent them: (how many are enough, the change that helps most or None)."""
    h = R.get('hundred')
    if not h: return None, None
    top = next((q for q in h['causes'] if q['n']-h['was'] >= HELPS), None); return h['n'], top and dict(top, was=h['was'])
def lines(R, who):
    """The four sentences. R: the report. who: 你 or 客戶."""
    ok, t, s = R['ok'], R['taste'], R['sides']; n = s['n']; g = R['together']; calm, bold = '起伏小的', '長期賺比較多的'
    if not R['must']: need = '計畫裡沒有一定要付的錢，所以這裡沒有算夠不夠。'
    elif R.get('hundred'): need = f'100 種人生裡，{times(R["hundred"]["n"])}夠用。'
    else: need = f'照{who}填的計畫，100 種市場裡有 {times(ok)}夠用'+('。' if ok >= ENOUGH else f'，比我們用的標準 {ENOUGH} 種少。')+(f'把{"、".join(g["names"])}也算進去，是 {times(g["n"])}。' if g else '')
    side = calm if t == 'calm' else bold
    if not n: care = f'{who}沒有比過，所以還不知道偏好。'
    elif not s['calm']+s['bold']: care = f'{who}比較的時候，每一題都說差不多。'
    elif t in ('calm', 'bold'): care = f'{who}比較的時候，'+(f'都選{side}。' if s[t] == n else f'多半選{side}。' if 2*s[t] > n else f'兩種都選過，整體比較偏向{side}。')
    elif t == 'pay': care = f'{who}比較的時候，比較想每年多領一點。'
    else: care = f'{who}比較的時候，有時選{calm}，有時選{bold}，還看不出偏哪邊。'
    # read off the portfolio itself, never off the taste
    stock = sum(m['share'] for m in R['mix'] if m['k'] in STOCKS)/100; kind = 'low' if stock <= LOW+1e-9 else 'high' if stock >= HIGH-1e-9 else 'mid'
    match = dict(low='這個配置起伏比較小，長期也可能賺得少一點', high='這個配置長期可能賺比較多，中間也可能跌比較深', mid='這個配置的起伏和成長，都在中間')[kind]
    if (t, kind) in (('calm', 'high'), ('bold', 'low')): match += f'，和{who}偏的方向不太一樣'
    w = (R['worse'] or {}).get('rows'); w = w[0] if w else None; way = w and ('少一成' if w['less'] else '多一成')
    if w and ok >= ENOUGH and ok-w['ok'] < SMALL: check = '填的數字準不準', f'影響最大的是{w["name"]}，如果{way}，會從 {times(ok)}變成 {times(w["ok"])}，差別不大。'
    elif w: check = f'影響最大的是{w["name"]}', f'如果{way}，會從 {times(ok)}變成 {times(w["ok"])}。'
    elif R['must']: check = '填的數字準不準', '每一項差一成，結果都沒有變。差更多的話，還是要重算。'
    else: check = '這筆錢以後要用在哪裡', '填了花費和時間，才能算夠不夠。'
    return dict(need=need, care=care, match=match+'。', check=check, kind=kind, worst=w)
def make(R):
    """{title, why, watch, do, pro_title, person, ask}: the same boxes as letter.py. An item with a second line is (title, text)."""
    a, b = lines(R, '你'), lines(R, '客戶'); w = a['worst']; ok = R['ok']; g = R['together']; tight = g if g and g['n'] < ENOUGH else None; dip = f'{R["span"]}運氣差，{R["money"]}最低剩 {R["low"]}。'
    lean = LEAN.get(R['taste'], '你的選擇還看不出偏哪邊' if R['sides']['n'] else '你還沒有比過'); known = {f['k']: f['t'] for f in R['facts']}; n, top = lived(R)
    title = lean+'。'+(f'100 種人生裡，{times(n)}夠用。' if n is not None and R['must'] else f'照你填的計畫，100 種市場裡有 {times(ok)}夠用'+('。' if ok >= ENOUGH else f'，還沒到 {ENOUGH} 種。') if R['must'] else '計畫裡沒有一定要付的錢。')
    first = f'可以先確認{w["name"]}' if w else '可以先確認填的數字' if R['must'] else '可以先想想這筆錢的用途'
    bad = a['check'][1]
    if top: a['check'] = '計畫裡影響最大的', f'{way(top)}，夠用的人生會從 {times(top["was"])}變成 {times(top["n"])}。'; first = f'可以先想想{top["name"]}要不要調整' if top['kind'] == 'off' else '可以先想想退休的年紀' if top['kind'] == 'later' else '可以先想想每月的花費'
    def fact(k): return ASK[k].format(known.get(k, '')) if k in ASK and (known.get(k) or '{' not in ASK[k]) else None
    if w: q1 = fact(w['key']) or f'{w["name"]}的時間和金額，有多確定？', bad
    elif R['must']: q1 = fact('out') or '每月的收入和花費，還是一樣嗎？', '每一項差一成，結果都沒有變，但所有結果都從這個數字開始。'
    else: q1 = '這筆錢以後打算用在哪裡？', '計畫裡沒有一定要付的錢。'
    q2 = (f'{"、".join(tight["names"])}的時間和價錢，可以調整嗎？', f'都發生的話，100 種市場裡有 {times(tight["n"])}夠用。') if tight else (f'{top["name"]}的時間和價錢，可以調整嗎？', a['check'][1]) if top and top['kind'] == 'off' else dict(low=('長期賺得少一點，可以接受嗎？', b['match']), high=('以前遇過大跌嗎？那時候怎麼做？', dip), mid=('起伏和成長，比較在意哪一個？', b['care']))[a['kind']]
    last = '' if not w else b['check'][1] if '影響最大' in b['check'][1] else '：'.join(b['check'])
    return dict(title=title, why=(a['need'] if n is None else '')+a['care']+a['match'], watch=[a['check']], do=[(first, a['check'][1]), ('收入或花費有大改變時，可以再算一次', '數字變了，結果也會跟著變。')],
                pro_title=lean.replace('你', '客戶')+'。', person=b['need']+(a['check'][1] if top else '')+(f'只放現金的話，是 {times(R["cash"])}。' if R['must'] else '')+b['care']+b['match']+('' if top else last),
                ask=[q1, q2, ('還有什麼沒說到的？', '別的存款、貸款、公司的退休金、帳戶種類、投資經驗，都還沒問。')])
