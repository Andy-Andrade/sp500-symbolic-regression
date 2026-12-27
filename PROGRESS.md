# Progress

Last updated: 2026-12-26

## Project direction

Reframed to **Option B**: feed symbolic regression a mixed feature set (trend,
volatility, liquidity, mean-reversion) and test whether it discovers structure
beyond plain momentum — not a straight alpha hunt. The research question is
whether discovered equations combine feature types (e.g. RSI conditional on a
momentum regime).

## Done and tested

All feature/target functions group by `series_id` (see `add_series_id` below),
so shifts, diffs and rolling windows never cross from one ticker to another,
or across a series break within a ticker.

- `sp500sr/targets.py` — `add_forward_return(df, horizon=1)`
- `sp500sr/features.py` — `add_momentum(df, window=21)`, `add_volatility(df,
  window=21)`, `add_volume_ratio(df, window=21)` (today's volume / rolling
  mean of volume, per series), and `add_rsi(df, window=14)` (`.diff()` →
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
notebook: RSI lands in 0-100, momentum values are realistic, AAPL's
`vol_ratio` hit 2.99x on the 2025-12-19 quad-witching day (cross-sectional
median that day was 2.0x — still a good sign the liquidity feature is picking
up real structure), and the last rows of `fwd_return` are correctly NaN per
ticker.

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
- `clean_volume(df)` (added 2026-10-04) — applied to the raw data before
  any feature functions; the cached parquet stays raw and cleaning happens in
  code. Rule 1 cuts each ticker in `CUT_DATES` to its first real trading day.
  Rule 2 drops any remaining `volume == 0` rows (single-day glitches).
  `CUT_DATES`:
  - `SW` 2024-07-08 — Smurfit WestRock NYSE listing; stale pre-listing
    history before
  - `FERG` 2021-03-08 — Ferguson NYSE listing; stale pre-listing history
    before
  - `AMCR` 2019-06-11 — Amcor NYSE listing; stale pre-listing history before
  - `HWM` 2016-12-23 — zero-volume block in its first 37 rows after the
    Alcoa/Arconic split
  - `VRT` 2020-02-07 — Vertiv merger; earlier rows are the SPAC shell

  Lesson: a "trim before first volume > 0" rule failed (it dropped only 15
  rows) because the stale stretches contain stray small-volume days (e.g. SW
  on 2015-01-07, volume 500). Hence the explicit per-ticker cut dates.
- `validate_clean(df, max_flat_run=10)` — run after `clean_volume`; asserts
  no `volume == 0` rows remain and no ticker has a run of unchanged closes
  longer than 10 days. Tested: passes on the cleaned data, fails on the raw
  data (max flat run 66 days).
- `add_series_id(df)` (added 2026-12-26) — run after `validate_clean` and
  before any feature functions. Copies `ticker` into a new `series_id` column,
  then labels DHR rows from 2016-07-05 on as `DHR_2`. `ticker` is unchanged.

### First full run (2026-09-14)

- 503 tickers from Wikipedia → **501 with data, 2 failed** (`FDXF`, `HONA` —
  both recent spinoffs with no history in the window; correctly skipped)
- Date range retrieved: **2015-01-02 → 2025-12-30**
- Final shape: **(1336530, 7)**; 2765 rows per ticker is the max/median
  (458 tickers have full history), mean is ~2,668
- Cache reload verified at ~0.45s (no re-download)
- Verified end to end: all four feature functions plus `add_forward_return`
  run cleanly on the real frame; per-ticker boundaries hold (last row per
  ticker has NaN `fwd_return`).

### Cleaning results (2026-10-04)

- Raw 1,336,530 → cleaned **1,331,032** rows (5,498 dropped: 5,480 from
  rule 1, 18 single-day glitches from rule 2).
- **Resolved:** the SW/FERG/AMCR stale pre-listing data (zero volume, flat
  close) that was producing `vol_21 = 0`, `vol_ratio_21 = 0`, RSI pinned at
  100, and 322 flat-window RSI NaNs. After cleaning, `vol_21 = 0`,
  `vol_ratio_21 = 0` and post-warmup RSI NaNs are all 0; rows with RSI
  exactly 100 fell from 702 to 94.

### Spin-off adjustment artifacts (found 2026-10-04)

- DHR 2016-07-05 +61.2% is a yfinance spin-off mis-adjustment (Fortive): a
  level shift in the price series, not a one-day spike. `auto_adjust`
  handles splits and dividends, not spin-offs.
- **Resolved (2026-12-26):** `add_series_id` puts a series break at that date,
  so no feature or forward-return window crosses it.
- A check of 22 known spin-offs found more suspect jumps on the spin-off
  date:
  - DD 2019-06-03 +17.8%
  - HPQ 2015-11-02 +13.0%
  - DD 2025-11-04 +8.8%
  - T 2022-04-11 +7.7%
  - GE 2024-04-03 +6.7%
  - MMM 2024-04-01 +6.0%
  - GE 2023-01-04 +5.8%
- Why only DHR gets a break: the DD (both), HPQ, T, MMM and GE 2023 jumps
  match reported real moves, so they stay in the data. GE 2024-04-03 is
  probably real, but I found no report of it.
- Only those 22 spin-offs were checked, so other false jumps could remain.

## Known TODO for real data

- `add_rsi`: division by zero when a window has no losses (`avg_loss == 0` →
  `rs = inf`). `100 - 100/(1+inf)` evaluates to exactly `100.0`, which is the
  correct RSI limit, and no `inf` values land in the column. A completely
  flat window (`avg_gain == avg_loss == 0` → `0/0` → NaN) did occur on the
  raw data (322 rows, all from the stale SW/FERG/AMCR stretches) and is gone
  after cleaning, but the function still needs an explicit epsilon/fillna
  guard.

## Dataset prep (in progress, currently in `scratch.ipynb`)

```python
feature_cols = ["mom_21_z", "vol_21_z", "vol_ratio_21_z", "rsi_14_z"]
target_col = "fwd_return"
data = df.dropna(subset=feature_cols + [target_col])
```

- On the cleaned frame: 1,331,032 rows → **1,317,980 after dropna**. dropna
  now drops exactly 13,052 rows = 26 warmup/tail rows × 502 series (21-row
  feature warmup + 5-row forward-return tail; 501 tickers plus `DHR_2`).
  Before the DHR break it dropped 13,026 (26 × 501). Before cleaning it
  dropped 13,381; the extra 355 were mostly flat-window RSI NaNs from stale
  data.
- This code should eventually move out of the notebook into
  `sp500sr/dataset.py`.

## Housekeeping

- Toy-frame test/print code has been stripped from the bottom of the feature
  modules (that logic now lives in the notebook).
- Dataset-prep code still lives in `scratch.ipynb` and needs to move into
  `sp500sr/dataset.py`.

## Still to build (next up)

Remaining Phase 0 items:

1. ~~Post-cleaning validation check~~ — done: `validate_clean` (see data
   layer).
2. ~~Spin-off series breaks~~ — done: `add_series_id`, DHR only (see
   "Spin-off adjustment artifacts" above).
3. **RSI 0/0 guard** in `add_rsi`.
4. **Move dataset prep** from `scratch.ipynb` into `sp500sr/dataset.py`.

Then:

5. **Time-based split with a 5-day embargo** — train ≤ 2021, val 2022–2023,
   test 2024–2025 (boundaries already in `config.yaml` under `splits`). The
   embargo at each boundary stops the 5-day forward-return windows leaking
   across the cuts.
6. PySR run + baselines.
7. Evaluation: IC and a long-short backtest.
