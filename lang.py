"""The English of everything. One table for the page and the program: lang.txt, a line for each sentence, Chinese || English.
In a line {$} is an amount, {n} a number, {x} anything, which is looked up again. A sentence that is not in the table is cut at its marks and looked up in parts. The page does the same, see lang.js in page.html."""
import contextvars, functools, math, os, re
HERE = os.path.dirname(os.path.abspath(__file__)); ZH = re.compile('[\u3400-\u9fff]')
def table(): return [tuple(p.strip(' ') for p in l.rstrip('\n').split('||')) for l in open(os.path.join(HERE, 'lang.txt'), encoding='utf-8') if '||' in l and l[0] != '#']
KIND = {'$': r'(-?\$?[\d,]+(?:\.\d+)?[KM]?(?: ?[萬億]元?| ?元)?)', 'n': r'([\d,]+(?:\.\d+)?)', 'x': r'((?!萬|元|億)[^。；]*?[^。；，、：])'}
def build():
    whole = {}; rules = []
    for zh, en in table():
        if '{' not in zh: whole[zh] = en; continue
        names = []; out = ''
        for t in re.split(r'(\{[$nx]\d?\})', zh):
            if re.fullmatch(r'\{[$nx]\d?\}', t): names.append(t); out += KIND[t[1]]
            else: out += re.escape(t)
        rules.append((-len(re.sub(r'\{.*?\}', '', zh)), re.compile(out), names, en))
    return whole, sorted(rules, key=lambda r: r[0])
WHOLE, RULES = build(); MISS = set()
def money(t):
    m = re.fullmatch(r'(-?)\$?([\d,]+(?:\.\d+)?)([KM]?)(?: ?([萬億])元?| ?元)?', t); v = float(m[2].replace(',', ''))*{'': 1, 'K': 1e3, 'M': 1e6}[m[3]]*{None: 1, '萬': 1e4, '億': 1e8}[m[4]]; return m[1]+'$'+(f'{v/1e6:.2f}'.rstrip('0').rstrip('.')+'M' if v >= 999500 else f'{round(v):,}')
def many(t): return re.sub(r'(\d[\d,.]*)( [A-Za-z]+)?( [A-Za-z]+)\(s\)', lambda m: m[1]+(m[2] or '')+m[3]+('' if m[1] == '1' else 's'), re.sub(r'\$(\d+\.\d)(?![\d.,KM])', r'$\g<1>0', t))
def cap(t): return re.sub(r'^(["\'(]*)([a-z])', lambda m: m[1]+m[2].upper(), t)
def low(t): return t[0].lower()+t[1:] if re.match(r"[A-Z][a-z' ]", t) and not re.match(r"(I|Leo|Sam|Google|Gemini|Canad|US|AI)\b|I'|Canad", t) else t
# the money of the request: twd, cad or usd, chosen with the button beside the language. Set by web.py for every request
CUR = contextvars.ContextVar('cur', default='twd'); CURS = dict(twd=('台幣', 'Taiwan dollars, written NT$'), cad=('加幣', 'Canadian dollars, written $'), usd=('美金', 'US dollars, written $'))
def use(d): c = d.get('cur') if isinstance(d, dict) else None; CUR.set(c if isinstance(c, str) and c in CURS else 'twd' if of(d) == 'zh' else 'cad')
RATE = dict(cad=1., usd=1/1.4339, twd=33/1.4339)                 # inside, every amount is in Canadian dollars. A round rate of December 2026, the same as in lang.js
def times(): return RATE[CUR.get()]
def tidy(x, d=2):
    """Rounded so that it reads well: d figures, and halves of the second one below 20."""
    a = abs(x)
    if a < 10: return float(half(x))
    p = 10.**(math.floor(math.log10(a)+1e-12)+1-d); u = max(1., p/2 if d == 2 and a/p < 20 else p); return half(x/u)*u
def half(x): return math.floor(x+.5)
def shown(v):
    """An amount of the plan as the page shows it: what was filled in stays, what is turned is rounded."""
    x = v*times(); r = half(x); return float(r) if abs(x-r) < 1e-3 else tidy(x)
def snap(v): return shown(v)/times()
def fine(v):
    """What stands for {x}: something the table knows, or a short name of the client's own."""
    if not ZH.search(v) or not ZH.search(_en(v)): return True
    return len(v) <= 14 and not re.search('[，：、。；（]', v)
@functools.lru_cache(20000)
def look(t):
    """One piece from the table, None = not there."""
    if not ZH.search(t): return t
    if t in WHOLE: return WHOLE[t]
    if re.fullmatch(r'-?\$?[\d,.]+ ?([萬億]元?|元)', t): return money(t)
    if t[-1] != '。' and t+'。' in WHOLE: return WHOLE[t+'。'].rstrip('.')
    for _, r, names, tpl in RULES:
        m = r.fullmatch(t)
        if not m or any(k[1] == 'x' and not fine(v) for k, v in zip(names, m.groups())): continue
        out = tpl
        for k, v in zip(names, m.groups()): out = out.replace(k, money(v) if k[1] == '$' else v if k[1] == 'n' else low(_en(v)) if ZH.search(v) and re.search('[a-z,] $', tpl.split(k)[0]) else _en(v))
        return many(out)
    if len(t) > 1 and t[-1] not in '。？！，、；：' and (o := look(t+'。')): return o.rstrip('.')
    return None
def en(t):
    """The English of a text, in the money of the request."""
    if not isinstance(t, str): return t
    return mark(_en(twd(t) if ZH.search(t) else t))
def mark(t): return re.sub(r'(?<!NT)\$(?=\d)', 'NT$', t) if CUR.get() == 'twd' else t
@functools.lru_cache(20000)
def _en(t):
    out = whole(t); return re.sub(r'(?<=[a-z,(] )Age (?=\d)|(?<=\()Age (?=\d)', 'age ', out) if isinstance(out, str) else out
def whole(t):
    if not isinstance(t, str) or not ZH.search(t): return t
    a, b, c = re.fullmatch(r'(\s*)(.*?)(\s*)', t, re.S).groups(); got = look(b)
    if got is not None: return a+got+c
    for marks, join in (('。？！', None), ('；', '; '), ('：', ': '), ('，', ', '), ('、', ', ')):
        parts = [p for p in re.split(f'(?<=[{marks}])', b) if p]
        if len(parts) < 2 and not (join is None and b[-1] in marks): continue
        out = []
        for p in parts:
            end = p[-1] if p[-1] in marks else ''; p = p[:-1] if end else p; q = look(p+end) if end else None; full = q is not None; q = q if full else _en(p)
            out.append(cap(q)+('' if full else {'。': '.', '？': '?', '！': '.', '': ''}[end]) if join is None else q if not out else low(q))
        return a+(' ' if join is None else join).join(out)+c
    if (m := re.fullmatch('「(.+)」', b)): return a+'"'+_en(m[1])+'"'+c
    if (m := re.fullmatch('(.+)（(.+)）', b)): return a+_en(m[1])+' ('+low(_en(m[2]))+')'+c
    MISS.add(b); return a+re.sub(r'-?[\d,.]*\d ?(?:[萬億]元?|元)', lambda m: money(m[0]), b)+c
def deep(v): return {en(k): deep(x) for k, x in v.items()} if isinstance(v, dict) else [deep(x) for x in v] if isinstance(v, (list, tuple)) else en(v)
# An amount in a text of the program, turned the same way as in lang.js. EG stands behind an example such as "10 萬 becomes 8.9 萬", which is no money of the client: only ten times as much in Taiwan dollars. IN stands behind what the client filled in
DONE = '\u2060'; EG = '\u2061'; IN = '\u2062'; AMT = re.compile('(?<![\\d,.$])(\\d[\\d,]*(?:\\.\\d+)?)([\u2061\u2062]?)( ?)(萬元?|元)'); FEW = re.compile(r'(?<![\d,.])(?:1|100) 元')
def _num(v, d): t = f'{v:,.{d}f}'; return t.rstrip('0').rstrip('.') if d else t
def twd(t):
    if not isinstance(t, str) or not re.search('[萬元]', t) or FEW.search(t) and '萬' not in t: return t
    k = times()
    def one(m):
        w = 1e4 if m[4][0] == '萬' else 1.; v = float(m[1].replace(',', ''))*w; x = v*k; near = tidy(x)
        out = v*(10 if CUR.get() == 'twd' else 1) if m[2] == EG else shown(v) if m[2] else near if abs(near-x) <= w/10**len(m[1].partition('.')[2])*k*.501 else tidy(x, 3)
        return f'{_num(out/1e8, 2)} 億{m[4][1:]}' if w > 1 and out >= 1e8 else f'{_num(out/1e4, 4)}{m[3]}{m[4]}' if w > 1 and out >= 1e4 else f'{_num(out, 0)}{" 元" if w > 1 else m[3]+m[4]}'
    return AMT.sub(one, t)
def local(v, tongue):
    """The data for the AI, in the words and the money of the page. tongue None: left as it is, for data that is turned later."""
    if tongue is None: return v
    if tongue == 'en': return deep(v)
    return {twd(k): local(x, tongue) for k, x in v.items()} if isinstance(v, dict) else [local(x, tongue) for x in v] if isinstance(v, (list, tuple)) else twd(v)
def of(d): return 'en' if isinstance(d, dict) and d.get('lang') == 'en' else 'zh'
