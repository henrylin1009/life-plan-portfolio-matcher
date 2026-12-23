"""Market inputs for the MVP: six assets, all in Canadian dollars.
Shape of returns (volatility, crashes, assets falling together) = real monthly history.
Long-run average = 2026 guideline of FP Canada / Institute of Financial Planning (before fees). Fees are then taken out.
Not investment advice."""
import os, re, sys
import numpy as np
try: import pandas as pd
except ImportError: pd = None                                    # online only the finished numbers are there, see paths
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')                                 # the raw files, see data/README.md
ASSETS = ['加拿大大盤股', '全球股', '加拿大債券', '現金', 'Covered call', '低波動美股']
ETF    = ['XIC', 'XAW', 'ZAG', 'ZMMK', 'ZWC', 'ZLU']             # one real fund each, for dividend and fee
YIELD  = np.array([.0197, .0122, .0337, .0241, .0650, .0157])    # see SOURCES.md
MER    = np.array([.0006, .0022, .0009, .0013, .0072, .0033])
READY = os.path.join(HERE, 'assets.npy')                          # months x 6 assets, after fees: all the online version needs
STOCK  = np.array([1, 1, 0, 0, 1, 1], bool)
US_SHARE = .65                                                   # global stocks = 65% US + 35% other developed (our choice)
GUIDE = dict(ca=.063, us=.064, intl=.066, bond=.032, cash=.024)  # yearly compound returns before fees

def canada():
    """Monthly Canadian stock market (dividends included) in CAD, and the monthly change of the US dollar in CAD.
    The file holds the same returns in both currencies, so the exchange rate follows from the two."""
    L = open(os.path.join(HERE, 'data', 'Canada.Dat')).read().split('\n'); out = []
    for title in ('Dollar', 'Local'):
        i = next(n for n, x in enumerate(L) if re.search(rf'Value-Weight {title}\s+Returns\s+All 4 Data Items Not Reqd', x))+3; d = {}
        while re.match(r'\d{6} ', L[i]): a = L[i].split(); d[a[0]] = float(a[1])/100; i += 1
        out.append(pd.Series(d))
    return out[1], (1+out[1])/(1+out[0])-1

def low_beta():
    """The fifth of US stocks that moves least with the market (value weighted, in US dollars)."""
    d = {}; L = open(os.path.join(HERE, 'data', 'Portfolios_Formed_on_BETA.csv')).read().split('\n'); i = next(n for n, x in enumerate(L) if 'Value Weighted Returns -- Monthly' in x)+2
    while re.match(r'\d{6},', L[i]): a = L[i].split(','); d[a[0]] = float(a[1])/100; i += 1
    return pd.Series(d)

def tbills():
    """Cash: each month earns the 3-month Treasury bill yield of the month before."""
    d = pd.Series({m[1]+m[2]: float(m[3]) for m in re.finditer(r'"(\d{4})-(\d\d)-\d\d","([\d.]+)"', open(os.path.join(HERE, 'data', 'TB.CDN.90D.MID.csv')).read())})
    return (d/1200).shift(1)

def history():
    import raw as A
    us, dev = (A.read_ff(os.path.join(DATA, f)) for f in ('F-F_Research_Data_Factors.csv', 'Developed_ex_US_3_Factors.csv')); ca, fx = canada()
    cad = lambda x: (1+x['mktrf']+x['rf'])*(1+fx)-1; low = low_beta()
    return pd.DataFrame(dict(ca=ca, us=cad(us), intl=cad(dev), low=(1+low)*(1+fx)-1, low_x=low-us['rf'], us_x=us['mktrf'], bond=A.read_boc_bond_returns(os.path.join(DATA, 'boc_bond_yields.csv')), cash=tbills())).dropna()

def level(r, yearly):
    """Move a monthly series up or down so that its compound yearly return equals the guideline."""
    lo, hi = -.03, .03
    for _ in range(60):
        d = (lo+hi)/2
        if np.log1p(r+d).mean()*12 < np.log1p(yearly): lo = d
        else: hi = d
    return r+d

def assets(h):
    """h: the table from history(). Returns months x 6 assets, before fees."""
    ca, us, intl, bond, cash = (level(h[k].to_numpy(), GUIDE[k]) for k in ('ca', 'us', 'intl', 'bond', 'cash'))
    prem = lambda x, m: np.cov(x, m)[0, 1]/m.var(ddof=1)         # how much of the market's moves an asset keeps (beta)
    put  = lambda r, mean: r-r.mean()+mean
    # Neither fund has a guideline return. Each gets cash plus the market's extra return times its beta: no free lunch assumed.
    call = np.minimum(ca, .018)                                  # built, not real history: gains above 1.8% a month are given away
    call = put(call, cash.mean()+prem(call, ca)*(ca-cash).mean())
    low  = put(h['low'].to_numpy(), cash.mean()+prem(h['low_x'], h['us_x'])*(us-cash).mean())
    return np.c_[ca, US_SHARE*us+(1-US_SHARE)*intl, bond, cash, call, low]

def paths(h, n=2000, years=30, block=12, seed=11):
    """n possible futures x months x 6 assets, after fees. 12 months in a row are copied from history at a time."""
    X, s = _drawn(h, n, years, block, seed); return X[(s[..., None]+np.arange(block)).reshape(n, -1)].astype('f4')
def _drawn(h, n, years, block, seed): X = (np.load(READY) if h is None else assets(h)-MER/12); return X, np.random.default_rng(seed).integers(0, len(X)-block+1, (n, years*12//block))
def pieces(h, n=2000, years=30, block=12, seed=11):
    """The same futures as paths(), as what they are made of: which piece of history each year is (futures x years), and the pieces (pieces x 12 months x 6 assets)."""
    X, s = _drawn(h, n, years, block, seed); return s, X[np.arange(len(X)-block+1)[:, None]+np.arange(block)].astype('f4')

if __name__ == '__main__':
    h = history(); X = assets(h); print(h.index[0], h.index[-1], len(h), '個月，加幣')
    raw = np.c_[h['ca'], US_SHARE*h['us']+(1-US_SHARE)*h['intl'], h['bond'], h['cash']]
    print('過去的年報酬（只供參考，沒有用在推演）', (np.expm1(np.log1p(raw).mean(0)*12)*100).round(1))
    print('用的年報酬，扣費用前', (np.expm1(np.log1p(X).mean(0)*12)*100).round(2)); print('扣費用後', (np.expm1(np.log1p(X-MER/12).mean(0)*12)*100).round(2))
    print('波動 %', (X.std(0, ddof=1)*12**.5*100).round(1)); print('一起漲跌（相關）'); print(np.corrcoef(X.T).round(2))
    G = np.cumprod(1+X, 0); print('歷史最大跌幅 %', ((1-G/np.maximum.accumulate(np.r_[np.ones((1, 6)), G], 0)[1:]).max(0)*100).round(0))
    for y in ('2008', '2022'): print(y, ((1+h.loc[y+'01':y+'12']).prod()-1).round(3).to_dict())
