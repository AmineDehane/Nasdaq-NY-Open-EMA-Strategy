# Nasdaq NY Open EMA Strategy

Follows the first 5-minute candle of the New York open on the Nasdaq 100, with the 12 EMA as a trailing stop.

## Rules (5-minute chart)
- **Long:** the 9:30 to 9:35 AM candle closes above the 12 EMA
- **Short:** it closes below the 12 EMA
- **Exit:** price touches the 12 EMA
- **Size:** 100% of equity, one position at a time, no pyramiding

## Results

![No fees](images/no_fees.png)
![With fees](images/with_fees.png)

| After 0.02% fees | In sample | Out of sample |
|---|---|---|
| Period | 2017–2024 | 2025–Dec 2026 |
| Trades | 2,058 | 511 |
| Win rate | 25.0% | 27.2% |
| Net return | +4.8% | +3.3% |
| Sharpe | 0.14 | 0.33 |
| Max drawdown | -17.7% | -5.7% |

## Fees decide the result

| Cost per round trip | Return, 2017–2026 |
|---|---|
| 0% | +81% |
| 0.01% | +40% |
| 0.02% | +8% |
| 0.03% | -16% |

## Limits
- Extra slippage on stops is not included
- Buying and holding the Nasdaq made far more over the same period

## Run it
    pip install pandas numpy pyarrow
    python nasdaq_strategy.py

Price data: [Darthh/Nasdaq-QQQ-Options-Data](https://github.com/Darthh/Nasdaq-QQQ-Options-Data) and [mihaixc/nq-data](https://github.com/mihaixc/nq-data).

For education only. Not financial advice.
