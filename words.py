"""Plain sentences for numbers. Fixed wording today; an AI may rephrase later, but every sentence must pass check() first."""
import re
import numpy as np
import market as M
def money(v): return f'{v/1e4:.1f} 萬'
def show(k, f): return ('剛好' if abs(f[2]) < 500 else f'{"多" if f[2] >= 0 else "少"} {money(abs(f[2]))}') if k == 2 else f'{f[3]*100:.1f}%' if k == 3 else money(np.exp(f[k]))
NAME = ['一般情況下剩多少', '運氣差時剩多少', '運氣差時，gap 最小是多少', '每年配息']
def year(v): p = round(v*100); return f'跌 {-p}%' if p < 0 else f'漲 {p}%' if p else '不漲不跌'
def short(v): return f'{v/1e4:.4f}'.rstrip('0').rstrip('.')+' 萬' if v >= 1e4 else f'{v:,.0f} 元'
def need(n): return f'第 {n["year"]} 年拿得出 {short(n["amount"])}'+('，後面要付的也付得出來' if n['needs'] else '')+'的機會'
def differences(new, old, xn, xo):
    """The 2 to 4 numbers that differ most, at least one better and one worse when both exist. Differences too small to see are left out."""
    d = xn-xo; seen = [k for k in range(len(d)) if show(k, new) != show(k, old)]; order = sorted(seen, key=lambda k: -abs(d[k])); up = [k for k in order if d[k] > 0]; down = [k for k in order if d[k] < 0]
    pick = up[:1]+down[:1]; pick += [k for k in order if k not in pick and abs(d[k]) > .02][:4-len(pick)]; return [k for k in pick if d[k] > 0], [k for k in pick if d[k] < 0]
def yield_question(more, less, years): return f'每年多收 {short(round(more, -1))}現金，但 {years} 年後一般少 {short(round(less, -2))}。\n你要換嗎？'
WHY = [*('短期跌 中途要用錢 長期多賺 達到目標 配息 看不懂 其他'.split())]
HINT = {'看不懂': '不懂|不明白|看不清|什麼意思|太複雜|講什麼|說什麼', '短期跌': '跌|虧|怕|晃|波動|睡不著|大起大落', '中途要用錢': '用錢|要用|急用|週轉|不夠付|生活費|付不出', '達到目標': '目標', '配息': '配息|股息|利息|現金流|每年收', '長期多賺': '長期|多賺|賺|成長|成長|放著|以後'}
def sort_why(text): return next((k for k, p in HINT.items() if re.search(p, text)), '其他')       # without AI: by the words used
numbers = lambda text: re.findall(r'\d[\d,]*(?:\.\d+)?', text)
def recap(c):
    """What we take as true, in one paragraph."""
    span = lambda n: f'第 {n["start"]+1} 到 {n["end"]} 年'; line = lambda k: '、'.join(f'{span(n)}每月 {n["monthly"]:,.0f} 元'+(f'（其中 {n["less"]:,.0f} 可以少）' if n.get('less') else '')+(''.join(f'，到第 {y} 年 {n["monthly"]*v:,.0f} 元' for y, v in n['shape'][1:]) if n.get('shape') else '')+(f'，每年漲 {c["wage"]*100:g}%' if n.get('pay') and c.get('ahead') else '')+({0: '', .5: '，加薪時花一半', 1: '，加薪時跟著多花'}.get(c['spend_raise'], '，加薪時會多花') if n.get('follow') and c.get('ahead') and any(m.get('pay') for m in c['ins']) and not n.get('shape') else '') for n in c[k]) or '沒有'
    return f'帳戶 {short(c["money"])}，'+(f'別處的現金 {short(c["other"])}（{"隨時拿得到" if c.get("other_ready") else "不能隨時拿"}，{"帳戶不夠時可以用" if c.get("other_use") else "不拿來付支出"}），' if c.get('other') else '')+f'看 {c["years"]} 年。收入：{line("ins")}。支出：{line("outs")}。大筆要用的錢：'+('、'.join(f'{n["year"]} 年後 {short(n["amount"])}（{"需求" if n["must"] else "目標，今天的價錢"}）' for n in c['needs']) or '沒有')+('。想保有：'+'、'.join(f'第 {n["year"]} 年 {short(n["amount"])}（{"一定要" if n["must"] else "最好有"}）' for n in c['keep']) if c.get('keep') else '')+'。目標：'+(short(c['goal']) if c['goal'] else '沒有')+'。'
def about(v): return short(round(v, -2 if v >= 1e4 else -1)) if v >= 1e3 else f'{v:.0f} 元'
def mix(w): return '、'.join(f'{a} {round(v*100, 1):g}%' for a, v in zip(M.ASSETS, w) if v > 0)
def two_mixes(new, old, here): return f'  手上的組合（{"現在的推薦" if here else "假設"}）：{mix(old)}\n  換成的組合：{mix(new)}'
def from_taps(log):
    """What the client's own taps favoured. Each answer adds to the numbers it chose and takes away from the ones it gave up. At most two, only if positive."""
    s = np.zeros(len(log[0]['d']) if log else 4)
    for q in log:
        size = 1. if q['y'] in (0, 3) else .5; yes = q['y'] < 2
        for k in q['up']: s[k] += size*min(5, abs(q['d'][k]))*(1 if yes else -1)
        for k in q['down']: s[k] += size*min(5, abs(q['d'][k]))*(-1 if yes else 1)
    return [int(k) for k in np.argsort(-s, kind='stable')[:2] if s[k] > 1e-9]
def funds(w): return '、'.join(f'{a} {v*100:.0f}%' for a, v in zip(M.ETF, w) if v > 0)
def chance(v):
    """How often something works out, as it is: never better than it is, and never a promise. All of the futures = about 100%."""
    v = float(v); return '約 100%' if v > 1-1e-9 else '超過 99%' if v >= .995 else f'{int(v*100+1e-6)}%'
