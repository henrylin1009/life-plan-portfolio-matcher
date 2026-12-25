"""Runs fast.c, the slow loops of engine.py in C. The compiler of the computer builds it once, next to this file. Without a compiler LIB is None and engine.py does the same sums in Python, slower."""
import ctypes as C, hashlib, os, subprocess, sys, tempfile
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); D, B, L = C.POINTER(C.c_double), C.POINTER(C.c_ubyte), C.POINTER(C.c_long)
class Plan(C.Structure): _fields_ = [('N', C.c_long), ('T', C.c_long), ('R', C.c_void_p), ('money', C.c_double), ('w3', C.c_double), *((k, C.c_void_p) for k in ('flow', 'first', 'want', 'keep', 'wish', 'still', 'need', 'big', 'due')), ('steep', C.c_double), ('items', C.c_long), ('when', C.c_void_p), ('later', C.c_void_p), ('marks', C.c_long), ('mark', C.c_void_p), ('other', C.c_int), ('use', C.c_int), ('elsewhere', C.c_double), ('slim', C.c_int)]
OUT = ('end', 'fall', 'grown', 'year', 'last', 'worst', 'cost', 'least', 'total', 'full', 'mark', 'A', 'Ay', 'had', 'all', 'kept', 'rest', 'paid', 'alone')
class Out(C.Structure): _fields_ = [(k, C.c_void_p) for k in OUT]
def build(name='fast.c'):
    if os.environ.get('IGM_FAST') == 'off': return None
    try:
        code = open(os.path.join(HERE, name), 'rb').read(); chip = os.uname().machine; to = os.path.join(HERE, 'built', f'{name[:-2]}_{chip}_{hashlib.sha256(code).hexdigest()[:12]}.so')
        if not os.path.exists(to):
            os.makedirs(os.path.dirname(to), exist_ok=True); new = tempfile.mktemp(dir=os.path.dirname(to)); subprocess.run(['cc', '-O3', '-ffp-contract=off', '-fno-math-errno', '-shared', '-fPIC', '-o', new, os.path.join(HERE, name), '-lm'], check=True, capture_output=True, timeout=60); os.replace(new, to)
        lib = C.CDLL(to)
        if name != 'fast.c': return lib
        lib.run.argtypes = [C.POINTER(Plan), C.c_void_p, C.c_long, C.c_long, *[C.c_void_p]*4, C.c_void_p]; lib.run.restype = None; return lib
    except Exception as e: print('沒有加速，照舊的方法算：', type(e).__name__, file=sys.stderr); return None
LIB = build()
class Years(C.Structure): _fields_ = [('N', C.c_long), ('Y', C.c_long), ('S', C.c_long), ('at', C.c_void_p), ('money', C.c_double), *((k, C.c_void_p) for k in ('flow', 'need', 'want', 'room', 'due', 'when')), ('marks', C.c_long), ('mark', C.c_void_p), ('slim', C.c_int)]
YEARS = LIB and build('years.c')
if YEARS: YEARS.falls.restype = YEARS.years.restype = None; YEARS.falls.argtypes = [C.c_long]*3+[C.c_void_p]*5; YEARS.years.argtypes = [C.POINTER(Years)]+[C.c_void_p]*6
at = lambda a: None if a is None else a.ctypes.data
f8 = lambda a: None if a is None else np.ascontiguousarray(a, 'f8')
def plan(R, money, flow, soft=None, first=None, **k):
    """R must be one block of memory. The arrays are kept on the plan, so they live as long as it does."""
    N, T, _ = R.shape; p = Plan(N=N, T=T, money=float(money)); s = soft or (None,)*3; p.hold = dict(R=R, flow=f8(flow), first=f8(first), want=f8(s[0]), keep=f8(s[1]), wish=None if soft is None else f8(np.broadcast_to(s[2], T)), **{n: v for n, v in k.items() if isinstance(v, np.ndarray)})
    for n, v in p.hold.items(): assert v is None or v.flags.c_contiguous; setattr(p, n, at(v))
    for n, v in k.items():
        if not isinstance(v, np.ndarray): setattr(p, n, v)
    return p
def copy(p, w3): q = Plan.from_buffer_copy(p); q.w3 = float(w3); q.hold = p.hold; return q
def walk(R, w, money, flow, soft, first):
    """What engine._walk gives back."""
    r = R @ w.astype('f4'); p = plan(R, money, flow, soft, None if w[3] >= .999 else first); p.w3 = float(w[3]); N, T = r.shape; G, V, raw = (np.empty((T, N)) for _ in range(3)); out = None if soft is None else np.empty((T, N))
    LIB.run(p, at(r), 0, N, at(G), at(V), at(raw), at(out), None); return G.T, V.T, raw.T, flow if soft is None else out.T
def paths(p, w, r):
    """One portfolio in every future: what _row needs, one number (or one a year) for each."""
    q = copy(p, w[3]); N, T = p.N, p.T; o = {k: np.empty(N) for k in OUT if k not in ('year', 'Ay', 'mark', 'paid', 'alone')}; o.update(year=np.empty((N, T//12)), Ay=np.empty((N, T//12) if p.other else 0), mark=np.empty((max(p.marks, 1), N)), paid=np.empty((p.items, N), 'u1'), alone=np.empty(N, 'u1'))
    if w[3] >= .999: q.first = None
    LIB.run(q, at(r), 0, N, None, None, None, None, C.byref(Out(**{k: at(v) for k, v in o.items()}))); return o
def run(p, r, a, b, o): LIB.run(p, at(r), a, b, None, None, None, None, C.byref(Out(**{k: at(v) for k, v in o.items()})))
