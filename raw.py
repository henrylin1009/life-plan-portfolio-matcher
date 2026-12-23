"""Reads the raw files of Kenneth French and the Bank of Canada."""
import pandas as pd


def read_ff(path: str) -> pd.DataFrame:
    rows = []
    with open(path, encoding="latin-1") as f:
        for line in f:
            parts = [x.strip() for x in line.split(",")]
            if len(parts) >= 5 and parts[0].isdigit() and len(parts[0]) == 6:
                rows.append([parts[0]] + [float(x) for x in parts[1:5]])
            elif rows and not parts[0].isdigit() and len(rows) > 12:
                break
    df = pd.DataFrame(rows, columns=["ym", "mktrf", "smb", "hml", "rf"]).set_index("ym")
    return df / 100.0


def read_boc_bond_returns(path: str = "data/boc_bond_yields.csv", duration: float = 7.0, convexity: float = 60.0) -> pd.Series:
    """Convert daily BoC 5y/10y yields into monthly total-return approximations."""
    rows = []
    in_obs = False
    with open(path, encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if s.startswith('"date"'):
                in_obs = True
                continue
            if not in_obs or not s:
                continue
            parts = [p.strip('"') for p in s.split(",")]
            if len(parts) >= 3 and parts[1] != "" and parts[2] != "":
                rows.append((parts[0], float(parts[1]), float(parts[2])))
    df = pd.DataFrame(rows, columns=["date", "y10", "y5"])
    df["date"] = pd.to_datetime(df["date"])
    df["ym"] = df["date"].dt.strftime("%Y%m")
    # Month-end yields blended 50/50 (~7y maturity proxy for aggregate bond index)
    m = df.groupby("ym")[["y10", "y5"]].last()
    y = (0.5 * m["y10"] + 0.5 * m["y5"]) / 100.0
    dy = y.diff()
    y_prev = y.shift(1)
    ret = (y_prev / 12.0) - duration * dy + 0.5 * convexity * (dy ** 2)
    return ret.dropna().rename("ca_bond")
