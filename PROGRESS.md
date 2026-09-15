# Progress

Last updated: 2026-09-14

## Project direction

Reframed to **Option B**: feed symbolic regression a mixed feature set (trend,
volatility, liquidity, mean-reversion) and test whether it discovers structure
beyond plain momentum — not a straight alpha hunt. The research question is
whether discovered equations combine feature types (e.g. RSI conditional on a
momentum regime).

## Done, tested, and understood — do not rewrite

All feature/target functions use a per-ticker `groupby` so ticker boundaries
never leak into each other (shifts, diffs, rolling windows all respect it).

- `sp500sr/targets.py` — `add_forward_return(df, horizon=1)`
- `sp500sr/features.py` — `add_momentum(df, window=21)`, `add_volatility(df,
  window=21)`, `add_volume_ratio(df, window=21)` (today's volume / rolling
  mean of volume, per ticker), and `add_rsi(df, window=14)` (`.diff()` →
  gain/loss via `.clip()` → rolling-mean avg gain/loss → `rs =
  avg_gain/avg_loss` → `rsi = 100 - 100/(1+rs)`, simple rolling-mean version,
  not Wilder's smoothing; values verified in the 0-100 range)
- `sp500sr/features.py` — `zscore_features(df, feature_cols)`: per-day
  cross-sectional z-scoring, `(col - groupby("date")[col].transform("mean"))
  / groupby("date")[col].transform("std")`, writing `{col}_z`. Verified on a
  single date: z-scores have mean ≈ 0, std ≈ 1.

As of 2026-09-14, all four feature functions were consolidated from separate
files (`volatility.py`, `volume.py`, `rsi.py`) into `features.py`; those
three files were deleted. `targets.py` stays separate. No function logic
changed in the move.

### Verified on real data

All five feature/target functions were checked against the real frame in the
notebook: RSI lands in 0-100, momentum values are realistic, `vol_ratio`
spiked ~3x on the 2025-12-19 quad-witching day (a good sign the liquidity
feature is picking up real structure), and the last rows of `fwd_return` are
correctly NaN per ticker.

## Data layer — `sp500sr/data.py` (added 2026-09-14)

- `fetch_sp500_tickers(cfg, force_refresh=False)` — scrapes the Wikipedia
  constituents table and normalizes tickers for yfinance (`.` → `-`, so
  `BRK.B` → `BRK-B`). Caches to `data/raw/sp500_constituents.csv`; re-fetches
  when the cache is older than `universe.refresh_days`. Note: Wikipedia 403s
  pandas' default urllib user-agent, so the page is pulled with `requests`
  and an explicit UA header, then parsed with `pd.read_html`.
- `download_ohlcv(tickers, start, end, max_retries, batch_size=50)` —
  `yf.download(..., auto_adjust=True, group_by="ticker", threads=True)` in
  batches of 50, with per-batch retries. Reshapes to long format
  (`date, ticker, open, high, low, close, volume`), sorted by ticker then
  date — the shape `features.py` expects. Failed/delisted tickers are skipped
  and collected, not raised.
- `fetch_universe_ohlcv(cfg, force_refresh=False)` — top level: reads the
  parquet cache at `data/raw/ohlcv_combined.parquet` if present, otherwise
  downloads and writes it. `python -m sp500sr.data` runs it and prints a
  summary.

### First full run (2026-09-14)

- 503 tickers from Wikipedia → **501 with data, 2 failed** (`FDXF`, `HONA` —
  both recent spinoffs with no history in the window; correctly skipped)
- Date range retrieved: **2015-01-02 → 2025-12-30**
- Final shape: **(1336530, 7)**, ~2765 rows per ticker
- Cache reload verified at ~0.45s (no re-download)
- Verified end to end: all four feature functions plus `add_forward_return`
  run cleanly on the real frame; per-ticker boundaries hold (last row per
  ticker has NaN `fwd_return`).

## Known TODO for real data

- `add_rsi`: division by zero when a window has no losses (`avg_loss == 0` →
  `rs = inf`). On the real data this turned out to be benign — `100 -
  100/(1+inf)` evaluates to exactly `100.0`, which is the correct RSI limit,
  and no `inf` values land in the column. The remaining edge case is a
  completely flat window (`avg_gain == avg_loss == 0` → `0/0` → NaN). Still
  worth an explicit epsilon/fillna guard, but it is not corrupting output
  today.

## Dataset prep (in progress, currently in `scratch.ipynb`)

```python
feature_cols = ["mom_21_z", "vol_21_z", "vol_ratio_21_z", "rsi_14_z"]
target_col = "fwd_return"
data = df.dropna(subset=feature_cols + [target_col])
```

- 1,336,530 raw rows → **1,323,149 after dropna** (13,381 dropped, ~1%,
  consistent with the expected rolling-window warmup).
- This code should eventually move out of the notebook into
  `sp500sr/dataset.py`.

## Housekeeping

- Toy-frame test/print code has been stripped from the bottom of the feature
  modules (that logic now lives in the notebook).
- Dataset-prep code still lives in `scratch.ipynb` and needs to move into
  `sp500sr/dataset.py`.

## Still to build (next up)

1. **Time-based split** — train ≤ 2021-12-31, val ≤ 2023-12-31, test after
   (boundaries already in `config.yaml` under `splits`).
2. **Embargo of `horizon` days at each split boundary** so the 5-day
   forward-return windows can't leak across the train/val/test cuts.
3. PySR run + baselines.
4. Evaluation: IC and a long-short backtest.

## Workflow notes

This codebase is being hand-built incrementally, one function at a time,
each tested before moving on. Don't rewrite or refactor functions already
marked done above — only add what's explicitly asked for next.
