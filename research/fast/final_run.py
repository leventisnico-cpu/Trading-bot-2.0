"""Final check of WIDE_RULES.md. Usage: python3 final_run.py FROM TO OUT_FOLDER CSV_FOLDER [CSV_FOLDER ...] ("-" as OUT_FOLDER writes no trade lists)"""
import sys
import numpy as np
import pandas as pd
import run
import wide_run
from daytype_run import T, kinds
from wide_run import row, s1_want

LIST = ("S1Q", "W1", "W16")
plain = wide_run.signals


def with_s1(a, last, idx):
    out, unit = plain(a, last, idx)
    s = s1_want(a)
    out["S1"], out["S1Q"] = s, s * (kinds(a, last, idx).type != "quiet").to_numpy()[:, None]
    return out, unit


wide_run.signals = with_s1


def both(res):
    x, m = (pd.concat([res[k][j] for k in LIST], axis=1).mean(axis=1) for j in (0, 1))
    return x, m, np.concatenate([res[k][2] for k in LIST])


if __name__ == "__main__":
    start, end, folder = sys.argv[1:4]
    d = pd.concat([run.load_astral(f) for f in sys.argv[4:]]).drop_duplicates("t").sort_values("t")
    a, days, last = run.grid(d[d.t < pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)], 5, True)
    res = wide_run.nets(a, days, last, start, end)
    res["P"] = both(res)
    r = pd.DataFrame({k: row(*x) for k, x in res.items()}).T
    for s, n in ((1, "long"), (-1, "short")):
        r[n + "_bp"] = [x[2][x[2][:, 1] == s, 2].mean() * 1e4 if (x[2][:, 1] == s).any() else np.nan for x in res.values()]
    pd.set_option("display.width", 250)
    first = [*LIST, "P", "S1"]
    print(r.loc[first + [k for k in r.index if k not in first]].to_string(float_format=lambda v: f"{v:.2f}"))
    x = pd.DataFrame({k: res[k][0] for k in first})
    print((x.groupby(x.index.year).sum() * 100).round(1).to_string())
    print(x.corr().round(2).to_string())
    print("worst day", (x.min() * 100).round(2).to_dict())
