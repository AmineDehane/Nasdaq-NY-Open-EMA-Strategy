"""
Nasdaq NY Open EMA Strategy (Nasdaq 100, 5-minute)

Entry : when the 9:30 to 9:35 AM New York candle closes above the 12 EMA, go long. Below it, go short.
Exit  : when price touches the 12 EMA. The stop moves to the latest EMA after every candle.
Size  : 100% of equity, one position at a time, no pyramiding.

Run   : pip install pandas numpy pyarrow
        python nasdaq_strategy.py
Needs git installed. The first run downloads the price data.
For education only. Not financial advice.
"""
import glob
import os
import subprocess

import numpy as np
import pandas as pd

# ───────── Settings ─────────
START, SPLIT = pd.Timestamp("2017-01-01"), pd.Timestamp("2025-01-01")  # out of sample starts at SPLIT
CAPITAL = 10_000
EMA_LEN = 12
FEE = 0.0002  # 0.02% per round trip


# ───────── Data: 5-minute candles in New York time ─────────
def git(*args):
    subprocess.run(["git", *args], check=True)


def load_prices():
    main, recent = "data/nas100", "data/nq_recent"
    if not os.path.isdir(main):
        print("Downloading Nasdaq prices")
        git("clone", "-q", "--depth", "1", "--filter=blob:none", "--no-checkout",
            "https://github.com/Darthh/Nasdaq-QQQ-Options-Data", main)
        git("-C", main, "sparse-checkout", "set", "--no-cone", "/nasdaq100/nas100-m1/")
        git("-C", main, "checkout", "-q")
    if not os.path.isdir(recent):
        git("clone", "-q", "--depth", "1", "https://github.com/mihaixc/nq-data", recent)
    cols = ["open", "high", "low", "close"]
    m = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(f"{main}/nasdaq100/nas100-m1/*/*.parquet"))])[cols]
    m = m[m.index < "2026-11-28"]
    five = m.resample("5min").agg({"open": "first", "high": "max", "low": "min", "close": "last"}).dropna()
    # The main source stops in late November 2026. After that, use Nasdaq futures (NQ).
    r = pd.concat([pd.read_csv(f, index_col=0, parse_dates=True) for f in sorted(glob.glob(f"{recent}/data/5m/*.csv"))])[cols]
    r = r[~r.index.duplicated()].sort_index()
    return pd.concat([five, r[r.index > five.index[-1]]])


# ───────── Strategy ─────────
def backtest(b):
    o, hi, lo, c = (b[k].to_numpy() for k in ("open", "high", "low", "close"))
    ema = np.full(len(c), np.nan)
    ema[EMA_LEN - 1] = c[:EMA_LEN].mean()
    k = 2 / (EMA_LEN + 1)
    for i in range(EMA_LEN, len(c)):
        ema[i] = k * c[i] + (1 - k) * ema[i - 1]

    t = b.index
    open_candle = (t.hour == 9) & (t.minute == 30) & (t.dayofweek < 5) & (t >= START)
    trades, free = [], 0
    for i in np.flatnonzero(open_candle):
        if i < free or i + 1 >= len(c) or c[i] == ema[i]:
            continue  # still in a trade, or no signal
        side = 1 if c[i] > ema[i] else -1
        j = i + 1  # enter at the next candle's open
        while j < len(c) and (lo[j] > ema[j - 1] if side == 1 else hi[j] < ema[j - 1]):
            j += 1  # price has not touched the EMA yet
        if j == len(c):
            break  # still open at the end of the data
        stop = ema[j - 1]
        price = min(o[j], stop) if side == 1 else max(o[j], stop)  # a gap past the stop fills at the open
        trades.append((t[i + 1], t[j], side, o[i + 1], price, side * (price / o[i + 1] - 1) - FEE))
        free = j
    return pd.DataFrame(trades, columns=["entry_time", "exit_time", "side", "entry", "exit", "net"])


# ───────── Results ─────────
def stats(t, days):
    r = t.net.set_axis(t.exit_time.dt.normalize()).reindex(days).fillna(0)
    bal = CAPITAL * (1 + r).cumprod()
    yearly = np.sqrt(len(r) / ((days[-1] - days[0]).days / 365.25))
    win, loss = t.net[t.net > 0], t.net[t.net <= 0]
    streak = worst = 0
    for x in t.net:
        streak = streak + 1 if x <= 0 else 0
        worst = max(worst, streak)
    return {"Trades": len(t), "% profitable": f"{100 * len(win) / len(t):.1f}%",
            "Net return": f"{100 * (bal.iloc[-1] / CAPITAL - 1):+.1f}%", "Profit factor": f"{win.sum() / -loss.sum():.2f}",
            "Sharpe": f"{r.mean() / r.std() * yearly:.2f}",
            "Sortino": f"{r.mean() / np.sqrt((r.clip(upper=0) ** 2).mean()) * yearly:.2f}",
            "Omega": f"{r.clip(lower=0).sum() / -r.clip(upper=0).sum():.2f}",
            "Max drawdown": f"{100 * (bal / bal.cummax().clip(lower=CAPITAL) - 1).min():.1f}%",
            "Longest losing streak": worst}


if __name__ == "__main__":
    os.makedirs("results", exist_ok=True)
    prices = load_prices()
    trades = backtest(prices)
    trades.to_csv("results/trades.csv", index=False)
    t = prices.index
    days = pd.DatetimeIndex(t[(t >= START) & (t.dayofweek < 5) & (t.hour == 9)].normalize().unique())
    print(f"Prices to {t[-1]:%Y-%m-%d}")
    for title, start, end in (("In sample", START, SPLIT), ("Out of sample", SPLIT, days[-1] + pd.Timedelta(days=1))):
        part = trades[(trades.entry_time >= start) & (trades.entry_time < end)]
        d = days[(days >= start) & (days < end)]
        table = pd.DataFrame({"All": stats(part, d), "Long": stats(part[part.side == 1], d),
                              "Short": stats(part[part.side == -1], d)})
        print(f"\n{title}\n{table.to_string()}")
        table.to_csv(f"results/{title.lower().replace(' ', '_')}.csv")
    yearly = trades.groupby(trades.exit_time.dt.year).net.agg(trades="size", return_pct=lambda x: 100 * ((1 + x).prod() - 1))
    yearly.index.name = "year"
    print(f"\nYearly\n{yearly.round(1).to_string()}")
    yearly.round(2).to_csv("results/yearly.csv")
