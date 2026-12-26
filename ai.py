"""The line to the AI. Every question to an AI goes through ask(): for the words on the compare page (yours.py) and for Ask AI (askai.py). It never chooses a portfolio.
To switch company, set IGM_AI: gemini, nemotron, kimi, or off for no AI. A key comes from the environment."""
import hashlib, json, os, re, sys, threading, time, urllib.error, urllib.request
from collections import Counter, OrderedDict, defaultdict, deque
USE = os.environ.get('IGM_AI', 'gemini'); SPARE = os.environ.get('IGM_AI_SPARE', 'gemini-old')      # the main model, and the one that takes over when the free questions of the main one are used up today. Any name of MODELS, empty = none
NV = 'https://integrate.api.nvidia.com/v1'
MODELS = {'nemotron': dict(url=NV, key='NVIDIA_API_KEY', model='nvidia/nemotron-3.5-super-vl-120b-a12b', extra={'chat_template_kwargs': {'enable_thinking': False}}),
          'kimi':     dict(url=NV, key='NVIDIA_API_KEY', model='moonshotai/kimi-k3.1-pro', extra={}),
          'gemini':   dict(url='https://generativelanguage.googleapis.com/v1beta/models/', key='GEMINI_API_KEY', model='gemini-3.5-flash-lite', google=True, minute=12)}
MODELS['gemini-old'] = {**MODELS['gemini'], 'model': 'gemini-3.1-flash-lite'}
MODELS.update({n: {**MODELS['gemini'], 'model': m, 'minute': 28, 'wait': w, 'tries': 5} for n, m, w in (('gemma', 'gemma-4-26b-a4b-it', 20), ('gemma-big', 'gemma-4-31b-it', 60))})      # same key, but the free questions are counted for each model on its own
class AIError(Exception): why = 'busy'
class DayOver(AIError): why = 'day'
HELD = {}                                                        # keys that were read, in memory only

def key(name):
    if USE == 'off': raise AIError('AI 關掉了')
    if os.environ.get(name): return os.environ[name].strip()
    if name in HELD: return HELD[name]
    raise AIError(f'找不到 {name}，請設成環境變數')

NOW = threading.local(); LEFT = [None]                           # who asks (set by web.py for each request), and the check of how much this person has left (online only)
LINE = threading.Lock(); LAST = defaultdict(deque); OVER = {}             # when the last questions went out, and the day on which the free ones ran out
def today(): return time.strftime('%Y-%m-%d', time.gmtime(time.time()-8*3600))      # the free questions start again at midnight in California
FIRST = [0]; KNOWN = OrderedDict(); COUNT = Counter()             # visitors who are waiting, answers of this run (memory only), and how many questions went out, by place
def turn(minute, use, later=False, patience=10):
    """Wait for a place in the line: at most so many a minute for the whole site. A long line = say so instead of waiting. later: work in the background, a visitor who is waiting goes first."""
    until = time.time()+patience
    while True:
        with LINE:
            now = time.time(); q = LAST[use]
            while q and q[0] < now-60: q.popleft()
            free = max(q[-1]+.5 if q else now, q[0]+60 if len(q) >= minute else now)
            if later and FIRST[0]: free = max(free, now+.3)
            if free <= now: q.append(now); return
        if free > until: raise AIError('排隊的人太多')
        time.sleep(max(.05, free-time.time()))
def shape(m, system, user, tokens, form):
    """Address, body and head of one question. Google has its own way, the others share one."""
    if 'google' in m: return m['url']+m['model']+':generateContent', dict(systemInstruction=dict(parts=[dict(text=system)]), contents=[dict(role='user', parts=[dict(text=user)])], generationConfig=dict(temperature=.2, maxOutputTokens=tokens, thinkingConfig=dict(thinkingLevel='minimal'), **(dict(responseMimeType='application/json', responseJsonSchema=form) if form else {}))), lambda k: {'x-goog-api-key': k}
    return m['url']+'/chat/completions', dict(model=m['model'], messages=[dict(role='system', content=system), dict(role='user', content=user)], temperature=.2, max_tokens=tokens, **m['extra']), lambda k: {'Authorization': 'Bearer '+k}
def words(d): return ''.join(p.get('text', '') for p in d['candidates'][0]['content'].get('parts', []) if not p.get('thought')) if 'candidates' in d else d['choices'][0]['message']['content'] or ''
def why_not(text):
    """From a 429: is the whole day used up, and how long to wait."""
    m = re.search(r'"retryDelay":\s*"([\d.]+)s"', text); return 'PerDay' in text, float(m[1]) if m else 2.
def note(place, what):
    """The simple count, in the log. Nothing a client wrote is in it."""
    with LINE: COUNT[place, what] += 1; print('AI 次數：'+'、'.join(f'{p} {w} {n}' for (p, w), n in sorted(COUNT.items())), file=sys.stderr)
def ask(system, user, tokens=700, tries=3, wait=20, form=None, place='其他', again=False, later=False, patience=10):
    """The answer in words. When the free questions of the main model are used up for today, the spare model answers. Only when neither can: say so.
    The same question with the same facts is answered from memory. place: who asks, for the count. again: the answer before could not be used. later: nobody is waiting for it. patience: how many seconds it may stand in the line."""
    if USE not in MODELS or getattr(NOW, 'off', False): raise AIError('AI 關掉了')
    k = hashlib.sha256(json.dumps([system, user, form], ensure_ascii=False).encode()).digest()
    with LINE:
        if k in KNOWN: KNOWN.move_to_end(k); return KNOWN[k]
    if LEFT[0] and getattr(NOW, 'who', None) and not LEFT[0](NOW.who): raise DayOver('這個人今天問太多次了')
    note(place, '重寫' if again else '問')
    with LINE: FIRST[0] += not later
    try:
        try: t = _ask(USE, system, user, tokens, tries, wait, form, later, patience)
        except DayOver:
            if SPARE not in MODELS or SPARE == USE: raise
            t = _ask(SPARE, system, user, tokens, tries, max(wait, MODELS[SPARE].get('wait', 0)), form, later, patience)
    except AIError: note(place, '失敗'); raise
    finally:
        with LINE: FIRST[0] -= not later
    with LINE:
        KNOWN[k] = t
        while len(KNOWN) > 300: KNOWN.popitem(last=False)
    return t
def _ask(use, system, user, tokens, tries, wait, form, later, patience=10):
    """One model. Busy or no answer: a little later once more, three times in all."""
    m = MODELS[use]; k = key(m['key']); url, body, head = shape(m, system, user, tokens, form); body = json.dumps(body).encode(); err = ''
    tries = max(tries, m.get('tries', 0))                         # often busy, but then it says so at once
    for n in range(tries):
        if OVER.get(use) == today(): raise DayOver('今天的次數用完了')
        turn(m.get('minute', 40), use, later, patience); rest = min(n+1., 2.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(url, body, {**head(k), 'Content-Type': 'application/json', 'Accept': 'application/json'}), timeout=wait) as r: text = words(json.load(r))
            text = re.sub(r'<think>.*?</think>', '', text, flags=re.S).strip()
            if text: return text
            err = 'AI 沒有回答'
        except urllib.error.HTTPError as e:
            err = f'AI 服務回了錯誤 {e.code}'
            if e.code == 429:
                day, rest = why_not(e.read().decode('utf-8', 'replace'))
                if day: OVER[use] = today(); continue
                if rest > 8: break
            elif e.code not in (500, 502, 503, 504): break
        except (OSError, ValueError, KeyError, IndexError, TypeError) as e: err = f'連不上 AI 或看不懂它的回答（{type(e).__name__}）'
        if n+1 < tries: time.sleep(rest)
    if OVER.get(use) == today(): raise DayOver('今天的次數用完了')
    raise AIError(err)
if __name__ == '__main__':                                       # python3 ai.py : one question, to see whether the key works
    try: print('AI 回答：', ask('用一句台灣繁體中文回答。', '你好', tokens=100)); print('可以用了。')
    except AIError as e: print('還不行：', e)
