"""The words the AI writes for the last page and both reports, with a made-up AI: what the clues do not hold is not shown. Also the money of the Chinese page and the changes in the chat."""
import copy, json, re
import ai, chat, lang, letter
C = dict(P1='每月剩下約 520 元', N1='100 個你裡有 83 個夠用', N2='如果薪水少一成，夠用會從 83 個變成 40 個', N3='3 年內運氣差，6 萬最低會剩 4.33 萬', C1='第 1 題：選了「多賺」，代價是「起伏大」', T1='「我可能會被裁員，我有 40,000 元」', U1='這些數字是頁面先猜的')
L = lambda t, *f: {'text': t, 'from': list(f)}; Q = lambda t, x, *f: {'title': t, 'text': x, 'from': list(f)}
GOOD = dict(special=['裁員 T1'], title=L('你最要顧的是薪水', 'N2'), why=[L('你選了多賺的那邊', 'C1'), L('100 個你裡有 83 個夠用', 'N1')], watch=[Q('薪水少了', '夠用會剩 40 個', 'N2')], do=[Q('留一筆急用的錢', '你問過裁員', 'T1'), Q('確認生活費', '這是頁面先猜的', 'U1'), Q('看最低的時候', '運氣差會剩 99.7 萬', 'N3')], pro_title=L('客戶問過裁員', 'T1'), person=[L('客戶在第 1 題選了多賺', 'C1')], ask=[Q('你手上有多少急用的錢？', '客戶問過裁員', 'T1'), Q('生活費是多少？', '這是先猜的', 'U1'), Q('少一成怎麼辦？', '會剩 40 個', 'N2')])
def run(*answers, tongue='zh', lean='bold'):
    """What is shown when the AI answers like this, and how often it was asked."""
    asked = []; ai.ask = lambda system, user, **k: asked.append(user) or json.dumps(answers[min(len(asked), len(answers))-1], ensure_ascii=False); return letter.write(C, tongue, lean), asked
def change(**k): return {**copy.deepcopy(GOOD), **k}
def words():
    t, n = run(GOOD); assert t and len(n) == 1 and len(t['do']) == 3 and '140 萬' in n[0] and '12,000 元' in n[0] and '40,000 元' in n[0] and '400,000' not in n[0], n      # the money of the page, the client's own words as they were
    for k, bad in (('pro_title', L('你問過裁員', 'T1')), ('person', [L('你在第 1 題選了多賺', 'C1')]), ('ask', [Q('你手上有多少急用的錢？', '需要向你確認', 'T1')]*3)):
        t, n = run(change(**{k: bad}), GOOD); assert len(n) == 2 and '客戶' in n[1].split('\n')[-1] and '你' not in ' '.join(q['text'] for q in t[k]), k      # the adviser's page is about the client, not to them
    for bad in (L('你有 84 個夠用', 'N1'), L('你會剩 6 萬', 'N3'), L('你擔心薪水', 'N2'), L('你在第 1 題猶豫', 'N1'), L('一定會夠', 'N1'), L('只要少花點錢，你就能安穩走到最後', 'N1'), L('N1 說夠用', 'N1'), L('你很穩', 'X9'), L('你很穩'), L('all in English', 'N1'), 'x', None):
        t, n = run(change(title=bad), GOOD); assert t['title'][0]['text'] == '你最要顧的是薪水' and len(n) == 2 and 'title' in n[1].split('\n')[-1], bad
        assert run(change(title=bad))[0] is None                  # the key sentence never holds: no AI text at all, not half of it
    two = change(do=GOOD['do'][:2]+[Q('看最低', '會剩 1 萬', 'N3')]); t, n = run(two); assert len(t['do']) == 2 and len(n) == 3      # one thing to do is left out after two more tries
    ai.ask = lambda *a, **k: 'no json'; assert letter.write(C, 'zh') is None
    assert letter.numbers('$5.2K, 5,200 and 6 萬') == {5200., 60000.} and not letter.wrong(L('You asked about work', 'T1'), C, 'en', False) and letter.wrong(L('You asked about work', 'N1'), C, 'en', False)
def judged():
    """The AI may not say something else than the model judged, and holds back with numbers."""
    D = {**C, 'J1': '喜好', 'J2': '影響最大', 'J3': '最有用'}; w = lambda t, src, lean, tongue='zh': letter.wrong(L(t, *src), D, tongue, False, lean)
    for t, ok in (('你選了比較穩的方向', {'calm'}), ('你比較想要路上平穩', {'calm'}), ('你願意衝一點', {'bold'}), ('還看不出你偏哪邊', {'pay', None}), ('你在第 1 題選了比較穩的', {'calm', 'bold', 'pay', None}), ('薪水少了要小心', {'calm', 'bold', 'pay', None})):
        for lean in ('calm', 'bold', 'pay', None): assert (w(t, ['C1'], lean) is None) == (lean in ok), (t, lean, w(t, ['C1'], lean))
    for t, ok in (('You prefer a smooth road', {'calm'}), ('You chose the bolder way', {'bold'}), ('It is not clear yet which side you lean to', {'pay', None}), ('In question 1 you chose the steadier one', {'calm', 'bold', 'pay', None})):
        for lean in ('calm', 'bold', 'pay', None): assert (w(t, ['C1'], lean, 'en') is None) == (lean in ok), (t, lean, w(t, ['C1'], lean, 'en'))
    for t in ('夠用會降到四十次', '十次裡有一次', '百分之八十三'): assert w(t, ['N1'], None), t
    assert w('Enough in eighty three futures', ['N1'], None, 'en') and w('你對數字感到不安', ['T1'], None) and not w('薪水少一成', ['N1'], None)
    assert w('薪水影響最大', ['N2'], None) and not w('薪水影響最大', ['J2'], None) and w('少花錢最有用', ['J2'], None) and not w('少花錢最有用', ['J3'], None)
    assert w('夠用會從 83 個變成 40 個', ['N2'], None) and not w('100 個你裡夠用會變成 40 個', ['N2'], None) and letter.told('從現在到 95 歲，每月少花 2,000 元') == {2000.} and letter.told('100 個你裡，第 2 題，84 到 93 歲') == set()
    two = change(why=[L('100 個你裡有 83 個夠用', 'N1'), L('薪水少一成會剩 40 個', 'N2'), L('你選了多賺的那邊', 'C1')]); t, n = run(two); assert len(t['why']) == 2 and len(n) == 1, t      # the second number of the paragraph is left out
def money():
    """What was filled in with one money stays as it is, what is turned is rounded, and an example is only ten times as much in Taiwan dollars."""
    was = lang.CUR.get(); R = lang.RATE; E = lang.EG
    for cur, L in dict(twd=(('每月 4,345 元', '每月 100,000 元'), ('6 萬', '140 萬'), ('1,200 萬', '2.76 億'), (f'10{E} 萬會剩 8.9{E} 萬', '100 萬會剩 89 萬'), ('投資 100 元', '投資 100 元')), cad=(('每月 4,500 元', '每月 4,500 元'), ('100 個你裡 85 個', '100 個你裡 85 個'), (f'10{E} 萬', '10 萬')), usd=(('每月 4,500 元', '每月 3,140 元'), ('1.2 萬', '8,400 元'), ('65 歲', '65 歲'))).items():
        lang.CUR.set(cur)
        for a, b in L: assert lang.twd(a) == b, (cur, a, lang.twd(a))
    for cur, v, out in (('twd', 52000, dict(twd=52000, cad=2300, usd=1600)), ('twd', 32500, dict(twd=32500, cad=1400, usd=980)), ('usd', 1230, dict(usd=1230)), ('cad', 4500, dict(twd=105000, cad=4500, usd=3100)), ('twd', 8e6, dict(twd=8e6, cad=350000, usd=240000))):
        for c, x in out.items(): lang.CUR.set(c); assert lang.shown(v/R[cur]) == x, (cur, v, c, lang.shown(v/R[cur])); t = f'{v/R[cur]:.5f}{lang.IN} 元'; assert lang.twd(t) == f'{x:,.0f} 元', (t, lang.twd(t))
    lang.CUR.set(was); assert lang.local(dict(a=['6 萬']), 'zh') == dict(a=['140 萬']) and lang.local('6 萬', None) == '6 萬'
def chats():
    lay = lambda t, y=6: chat.tidy([dict(what='no_income', years=y)], t, [])[0]
    assert lay('我可能會被裁員半年') == dict(what='no_income', years=1, short=True) and lay('laid off for 8 months')['years'] == 1 and lay('停工 18 個月') == dict(what='no_income', years=2, short=False) and lay('停工 3 年', 3) == dict(what='no_income', years=3)
if __name__ == '__main__': words(); judged(); money(); chats(); print('AI 寫的字、台幣、聊天的改法：全部通過')
