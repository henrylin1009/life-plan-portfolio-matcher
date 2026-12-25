"""Market inputs: six assets of the whole world, all in US dollars.
Shape of returns (volatility, crashes, assets falling together) = real monthly history, 1990 to today.
Long-run average = one international set of assumptions (J.P. Morgan LTCMA 2026, before fees). Fees are then taken out. See SOURCES.md.
Not investment advice."""
import os, re, sys
import numpy as np
try: import pandas as pd
except ImportError: pd = None                                    # online only the finished numbers are there, see paths
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = ['美國股', '已開發國家股', '全球債券', '現金', '高股息股', '新興市場股']     # the second: developed countries without the US
ETF    = ['VTI', 'VEA', 'BNDW', 'BIL', 'VYM+VYMI', 'VWO']              # one real fund each, for dividend and fee
YIELD  = np.array([.0109, .0241, .0416, .0310, .0308, .0225])    # see SOURCES.md. Cash: the long-run rate below, not the rate of today
MER    = np.array([.0003, .0003, .0005, .0014, .0006, .0006])
READY = os.path.join(HERE, 'assets.npy')                          # months x 6 assets, after fees: all the online version needs
STOCK  = np.array([1, 1, 0, 0, 1, 1], bool)
# yearly compound returns before fees. All stock markets get the same one, that of the whole world: nobody knows which region wins, and the forecasts for them change from year to year
GUIDE = dict(world=.070, bond=.043, cash=.031); PRICES = .025
EM_MOST = .2                                                      # emerging markets, at most (our choice). The world index has about a tenth

def table(name, title, col):
    """One column of a monthly file of Kenneth French, as a share: month -> return. title: a word of the line above the table, None = the first table."""
    d = {}; on = title is None; k = None
    for x in open(os.path.join(HERE, 'data', name)).read().split('\n'):
        a = [q.strip() for q in x.split(',')]
        if not on: on = title in x; continue
        if k is None: k = a.index(col) if col in a else None; continue
        if not re.fullmatch(r'\d{6}', a[0]):
            if d: break
            continue
        if float(a[k]) > -99: d[a[0]] = float(a[k])/100
    return pd.Series(d)

def abroad():
    """High-dividend stocks outside the US, in US dollars (the top 30% of each country by dividend yield)."""
    d = {}
    for x in open(os.path.join(HERE, 'data', 'Ind_all.Dat')).read().split('\n')[4:]:
        a = x.split()
        if not a or not re.fullmatch(r'\d{6}', a[0]): break
        d[a[0]] = float(a[8])/100
    return pd.Series(d)

def treasuries(duration=6.5, convexity=55.):
    """Bonds of 6 to 7 years: the month-end yields of 5 and 10 year US government bonds, half each, turned into returns. They stand for global government bonds with the currency hedged."""
    read = lambda n: pd.read_csv(os.path.join(HERE, 'data', n+'.csv'), index_col=0, parse_dates=True).iloc[:, 0].dropna().groupby(lambda t: t.strftime('%Y%m')).last()/100
    y = (read('DGS5')+read('DGS10'))/2; d = y.diff(); return (y.shift(1)/12-duration*d+convexity*d**2/2).dropna()

def history():
    us, rf = (table('F-F_Research_Data_Factors.csv', None, c) for c in ('Mkt-RF', 'RF')); dev, em = (table(f, None, 'Mkt-RF') for f in ('Developed_ex_US_3_Factors.csv', 'Emerging_5_Factors.csv'))
    return pd.DataFrame(dict(us=us+rf, dev=dev+rf, em=em+rf, high=(table('Portfolios_Formed_on_D-P.csv', 'Value Weight Returns -- Monthly', 'Hi 30')+abroad())/2, bond=treasuries(), cash=rf)).dropna()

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
    us, dev, em, bond, cash = (level(h[k].to_numpy(), GUIDE.get(k, GUIDE['world'])) for k in ('us', 'dev', 'em', 'bond', 'cash')); high = h['high'].to_numpy()
    # High-dividend stocks have no assumption of their own: cash plus the extra return of the stock market times how much of its moves they keep (beta). Half US, half the rest of the world, and so is the market they are held against. No free lunch assumed.
    x, m = (h['high']-h['cash']).to_numpy(), ((h['us']+h['dev'])/2-h['cash']).to_numpy(); beta = np.cov(x, m)[0, 1]/m.var(ddof=1)
    return np.c_[us, dev, bond, cash, high-high.mean()+cash.mean()+beta*((us+dev)/2-cash).mean(), em]

def paths(h, n=2000, years=30, block=12, seed=11):
    """n possible futures x months x 6 assets, after fees. 12 months in a row are copied from history at a time."""
    X, s = _drawn(h, n, years, block, seed); return X[(s[..., None]+np.arange(block)).reshape(n, -1)].astype('f4')
def _drawn(h, n, years, block, seed): X = (np.load(READY) if h is None else assets(h)-MER/12); return X, np.random.default_rng(seed).integers(0, len(X)-block+1, (n, years*12//block))
def pieces(h, n=2000, years=30, block=12, seed=11):
    """The same futures as paths(), as what they are made of: which piece of history each year is (futures x years), and the pieces (pieces x 12 months x 6 assets)."""
    X, s = _drawn(h, n, years, block, seed); return s, X[np.arange(len(X)-block+1)[:, None]+np.arange(block)].astype('f4')

if __name__ == '__main__':
    h = history(); X = assets(h); print(h.index[0], h.index[-1], len(h), '個月，美元'); yearly = lambda A: (np.expm1(np.log1p(A).mean(0)*12)*100).round(2); print(ASSETS)
    print('過去的年報酬（只供參考，沒有用在推演）', yearly(h[['us', 'dev', 'bond', 'cash', 'high', 'em']].to_numpy())); print('用的年報酬，扣費用前', yearly(X)); print('扣費用後', yearly(X-MER/12))
    print('波動 %', (X.std(0, ddof=1)*12**.5*100).round(1)); print('一起漲跌（相關）'); print(np.corrcoef(X.T).round(2))
    G = np.cumprod(1+X, 0); print('歷史最大跌幅 %', ((1-G/np.maximum.accumulate(np.r_[np.ones((1, 6)), G], 0)[1:]).max(0)*100).round(0))
    for y in ('2008', '2022'): print(y, ((1+h.loc[y+'01':y+'12']).prod()-1).round(3).to_dict())
