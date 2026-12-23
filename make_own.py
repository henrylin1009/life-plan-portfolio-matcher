"""What each portfolio does in the 2,000 futures whatever the client is: falls, growth, swings, bad years. Worked out once for each number of years and kept in own.npz, so no client has to wait for it. Run: python3 make_own.py"""
import os, sys, time
import numpy as np
from concurrent.futures import ProcessPoolExecutor
import market as M, engine as E, session as S
def one(Y): at, X = M.pieces(S.past(), years=Y); return Y, E.owns(np.ascontiguousarray(at.T, 'u2'), X, E.build_mixes())
if __name__ == '__main__':
    t = time.perf_counter(); years = range(1, 88)
    with ProcessPoolExecutor(int(sys.argv[1]) if len(sys.argv) > 1 else 6) as pool: got = dict(pool.map(one, sorted(years, reverse=True)))
    np.savez(E.OWN, stamp=E.own_stamp(), **{f'y{Y}': v for Y, v in got.items()}); print(len(got), '種年數', round(os.path.getsize(E.OWN)/1e6, 1), 'MB', round(time.perf_counter()-t), '秒')
