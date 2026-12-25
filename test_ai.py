"""The one line to the AI, with a pretend AI server and no real key: waiting, the spare model, the memory, the count, and what a visitor may use."""
import http.server, json, os, threading
os.environ.update(NVIDIA_API_KEY='not-a-real-key', IGM_AI='nemotron', IGM_AI_SPARE='')
import ai
reply = []; got = []
class H(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        got.append(json.loads(self.rfile.read(int(self.headers['Content-Length'])))); r = reply.pop(0); code, text = r if isinstance(r, tuple) else (200, r)
        self.send_response(code); self.end_headers(); self.wfile.write((text if code != 200 else json.dumps(dict(choices=[dict(message=dict(content=text))]))).encode())
    def log_message(self, *a): pass
srv = http.server.HTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start(); ai.time.sleep = lambda s: None
for n in ('nemotron', 'kimi'): ai.MODELS[n].update(url=f'http://127.0.0.1:{srv.server_port}', minute=1000)
def tell(q, *r, **k): reply[:] = r; got.clear(); return ai.ask('規則', q, place='測試', **k)
def fails(kind, q, *r):
    try: tell(q, *r)
    except ai.AIError as e: assert type(e) is kind, (q, type(e)); return True
    raise AssertionError(q)
DAY = (429, '{"quotaId": "RequestsPerDay"}'); BUSY = (503, '')
assert tell('一', '好') == '好' and len(got) == 1 and tell('一') == '好' and not got                              # the same question again: from memory
assert tell('二', '<think>嗯</think>好') == '好' and tell('三', BUSY, '好') == '好' and len(got) == 2             # busy once, then fine
assert fails(ai.AIError, '四', BUSY, BUSY, BUSY) and fails(ai.AIError, '五', (401, '')) and len(got) == 1 and fails(ai.AIError, '六', '', '', '')
assert fails(ai.DayOver, '七', DAY, DAY, DAY) and ai.OVER['nemotron'] == ai.today() and fails(ai.DayOver, '八') and not got      # used up today: nothing more is sent
ai.SPARE = 'kimi'; assert tell('九', '好') == '好' and got[0]['model'] == ai.MODELS['kimi']['model']; ai.OVER.clear()
ai.LEFT[0] = lambda who: who != '用完的人'; ai.NOW.who = '用完的人'; assert fails(ai.DayOver, '十') and not got and tell('一') == '好'; ai.NOW.who = '別人'; assert tell('十', '好') == '好'
c = ai.COUNT; assert c['測試', '問'] == 10 and c['測試', '失敗'] == 5 and tell('十一', '好', again=True) and c['測試', '重寫'] == 1, c
ai.USE = 'off'; assert fails(ai.AIError, '十二') and not got; print('AI 的入口：全部通過')
