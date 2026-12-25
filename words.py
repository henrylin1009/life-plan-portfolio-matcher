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
WHY = [*('短期跌 中途要用錢 長期多賺 達到目標 配息 看不懂 其他'.split())]
HINT = {'看不懂': '不懂|不明白|看不清|什麼意思|太複雜|講什麼|說什麼', '短期跌': '跌|虧|怕|晃|波動|睡不著|大起大落', '中途要用錢': '用錢|要用|急用|週轉|不夠付|生活費|付不出', '達到目標': '目標', '配息': '配息|股息|利息|現金流|每年收', '長期多賺': '長期|多賺|賺|成長|成長|放著|以後'}
numbers = lambda text: re.findall(r'\d[\d,]*(?:\.\d+)?', text)
def about(v): return short(round(v, -2 if v >= 1e4 else -1)) if v >= 1e3 else f'{v:.0f} 元'
def mix(w): return '、'.join(f'{a} {round(v*100, 1):g}%' for a, v in zip(M.ASSETS, w) if v > 0)
def funds(w): return '、'.join(f'{a} {v*100:.0f}%' for a, v in zip(M.ETF, w) if v > 0)
def chance(v):
    """How often something works out, as it is: never better than it is, and never a promise. All of the futures = about 100%."""
    v = float(v); return '約 100%' if v > 1-1e-9 else '超過 99%' if v >= .995 else f'{int(v*100+1e-6)}%'
