"""The words the AI writes for the last page and both reports, with a made-up AI: what the clues do not hold is not shown. Also the money of the Chinese page and the changes in the chat."""
import copy, json, re
import ai, chat, lang, letter
C = dict(P1='每月剩下約 520 元', N1='100 次裡有 83 次夠用', N2='如果薪水少一成，夠用會從 83 次變成 40 次', N3='3 年內運氣差，6 萬最低會剩 4.33 萬', C1='第 1 題：選了「多賺」，代價是「起伏大」', T1='「我可能會被裁員，我有 40,000 元」', U1='這些數字是頁面先猜的')
L = lambda t, *f: {'text': t, 'from': list(f)}; Q = lambda t, x, *f: {'title': t, 'text': x, 'from': list(f)}
GOOD = dict(special=['裁員 T1'], title=L('你最要顧的是薪水', 'N2'), why=[L('你選了多賺的那邊', 'C1'), L('100 次裡有 83 次夠用', 'N1')], watch=[Q('薪水少了', '夠用會剩 40 次', 'N2')], do=[Q('留一筆急用的錢', '你問過裁員', 'T1'), Q('確認生活費', '這是頁面先猜的', 'U1'), Q('看最低的時候', '60 萬最低會剩 43.3 萬', 'N3')], pro_title=L('客戶問過裁員', 'T1'), person=[L('客戶在第 1 題選了多賺', 'C1')], ask=[Q('你手上有多少急用的錢？', '客戶問過裁員', 'T1'), Q('生活費是多少？', '這是先猜的', 'U1'), Q('少一成怎麼辦？', '會剩 40 次', 'N2')])
def run(*answers, tongue='zh'):
    """What is shown when the AI answers like this, and how often it was asked."""
    asked = []; ai.ask = lambda system, user, **k: asked.append(user) or json.dumps(answers[min(len(asked), len(answers))-1], ensure_ascii=False); return letter.write(C, tongue), asked
def change(**k): return {**copy.deepcopy(GOOD), **k}
def words():
    t, n = run(GOOD); assert t and len(n) == 1 and len(t['do']) == 3 and '60 萬' in n[0] and '5,200 元' in n[0] and '40,000 元' in n[0] and '400,000' not in n[0], n      # the money of the page, the client's own words as they were
    for bad in (L('你有 84 次夠用', 'N1'), L('你會剩 6 萬', 'N3'), L('你擔心薪水', 'N2'), L('你在第 1 題猶豫', 'N1'), L('一定會夠', 'N1'), L('只要少花點錢，你就能安穩走到最後', 'N1'), L('N1 說夠用', 'N1'), L('你很穩', 'X9'), L('你很穩'), L('all in English', 'N1'), 'x', None):
        t, n = run(change(title=bad), GOOD); assert t['title'][0]['text'] == '你最要顧的是薪水' and len(n) == 2 and 'title' in n[1].split('\n')[-1], bad
        assert run(change(title=bad))[0] is None                  # the key sentence never holds: no AI text at all, not half of it
    two = change(do=GOOD['do'][:2]+[Q('看最低', '會剩 1 萬', 'N3')]); t, n = run(two); assert len(t['do']) == 2 and len(n) == 3      # one thing to do is left out after two more tries
    ai.ask = lambda *a, **k: 'no json'; assert letter.write(C, 'zh') is None
    assert letter.numbers('$5.2K, 5,200 and 6 萬') == {5200., 60000.} and not letter.wrong(L('You asked about work', 'T1'), C, 'en', False) and letter.wrong(L('You asked about work', 'N1'), C, 'en', False)
def money():
    for a, b in (('每月 5,200 元', '每月 52,000 元'), ('6 萬', '60 萬'), ('1,200 萬', '1.2 億'), ('100 次裡 85 次', '100 次裡 85 次'), ('65 歲', '65 歲'), ('投資 100 元', '投資 100 元')): assert lang.twd(a) == b, (a, lang.twd(a))
    assert lang.local(dict(a=['6 萬']), 'zh') == dict(a=['60 萬']) and lang.local('6 萬', None) == '6 萬'
def chats():
    lay = lambda t, y=6: chat.tidy([dict(what='no_income', years=y)], t, [])[0]
    assert lay('我可能會被裁員半年') == dict(what='no_income', years=1, short=True) and lay('laid off for 8 months')['years'] == 1 and lay('停工 18 個月') == dict(what='no_income', years=2, short=False) and lay('停工 3 年', 3) == dict(what='no_income', years=3)
if __name__ == '__main__': words(); money(); chats(); print('AI 寫的字、台幣、聊天的改法：全部通過')
