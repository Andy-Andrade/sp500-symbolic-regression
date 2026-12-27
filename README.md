# S&P 500 returns

Can a readable equation explain stock returns beyond momentum, the habit of recent winners to keep winning?

Symbolic regression searches for equations short enough to read. A common criticism is that on price data alone it mostly rediscovers momentum. So I'm giving it four kinds of signal, to see whether the equations it finds combine them. The goal is to understand what it finds, not to beat the market.

**Status: in progress.** The data, cleaning and features are done. I haven't run any models yet.

![Price and shares traded for the stock SW, 2015 to 2025. The part before July 8, 2024 is gray and was cut. The rest is orange and was kept.](docs/sw-prices.png)

*Before July 8, 2024 the price of SW (Smurfit Westrock) looks normal at first, but the data shows no trading at all on 1,381 of 2,392 days. I cut the gray part and kept the orange.*

## The data

Daily prices and volumes from Yahoo Finance for 501 S&P 500 stocks, January 2015 to December 2025.

| Step | Rows |
|---|---:|
| Downloaded | 1,336,530 |
| Cut from five stocks, before their current listing, merger or split | 5,480 |
| Cut as single days with zero volume | 18 |
| Left after cleaning | 1,331,032 |
| With all four features and a 5-day return | 1,317,980 |

My first cleaning rule started each stock at its first day with any volume. It removed only 15 rows, because the stale stretches contain stray days with small volumes. So I set the first day by hand for each of the five stocks. The dates and reasons are in `CUT_DATES` in `sp500sr/data.py`.

`validate_clean` stops the run if any zero-volume rows are left, or if a stock's closing price stays the same for more than 10 days in a row. It passes on the clean data and fails on the raw data.

## The features

- **Momentum:** return over the last 21 trading days
- **Volatility:** standard deviation of daily returns over 21 days
- **Volume ratio:** today's volume compared with its 21-day average
- **RSI:** a 0 to 100 score that compares gains with losses over 14 days

Each one is scaled against the other stocks on the same day. The target is the return over the next 5 trading days.

## Run it

I use Python 3.11. This installs only what the code needs so far. `requirements.txt` also lists packages for later steps.

```
pip install yfinance pandas pyarrow requests lxml PyYAML
python -m sp500sr.data
```

The second command downloads the prices and saves them in `data/raw/`. The data isn't in this repo. My row counts come from a download on September 14, 2026. Yours will differ a little, because the S&P 500 list and the adjusted prices change.

Then, from the repo folder:

```python
from sp500sr.config import load_config
from sp500sr.data import fetch_universe_ohlcv, clean_volume, validate_clean, add_series_id
from sp500sr.features import add_momentum, add_volatility, add_volume_ratio, add_rsi, zscore_features
from sp500sr.targets import add_forward_return

df, _ = fetch_universe_ohlcv(load_config())
df = clean_volume(df)
validate_clean(df)
df = add_series_id(df)

df = add_momentum(df)
df = add_volatility(df)
df = add_volume_ratio(df)
df = add_rsi(df)
df = zscore_features(df, ["mom_21", "vol_21", "vol_ratio_21", "rsi_14"])
df = add_forward_return(df, horizon=5)
```

## Files

| File | What it does |
|---|---|
| `sp500sr/data.py` | Downloads, cleans and checks the prices |
| `sp500sr/features.py` | The four features and the same-day scaling |
| `sp500sr/targets.py` | The return to predict |
| `sp500sr/config.py`, `config.yaml` | Dates and settings |
| `PROGRESS.md` | My working notes: what I found and what's next |

I wrote the code, with help from Claude on the part that downloads the data. I also used Claude to review my code and find problems.

## Known problems

- The stock list is the S&P 500 on the day of the download, so companies that dropped out before then are missing. That tends to make past returns look better than they were.
- Danaher's false 61.2% jump on July 5, 2016 is now handled with a series break. I only checked 22 known spin-offs, so others could remain.

## Next

1. Split the data by time: train through 2021, tune on 2022 and 2023, test on 2024 and 2025, with a 5-day gap so no return overlaps two periods.
2. Run symbolic regression and compare it with a linear model, XGBoost and a small neural network.
3. Run a backtest.

More on the cleaning, with a chart you can drag through: [project page](https://andy-andrade.github.io/andyandrade.githu.io/SP500-Symbolic-Regression.html)
