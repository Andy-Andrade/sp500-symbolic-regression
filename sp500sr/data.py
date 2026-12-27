from __future__ import annotations

import io
import logging
import time

import pandas as pd
import requests
import yfinance as yf

from sp500sr.config import Config, load_config

logger = logging.getLogger(__name__)

WIKI_SP500_URL = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"

# Wikipedia 403s the default urllib user-agent that pd.read_html would send.
WIKI_HEADERS = {"User-Agent": "sp500sr/0.1 (research project; contact via github)"}

OHLCV_COLUMNS = ["date", "ticker", "open", "high", "low", "close", "volume"]


def normalize_ticker(ticker):
    return ticker.strip().replace(".", "-")


def fetch_sp500_tickers(cfg, force_refresh=False):
    cache_path = cfg.universe.cache_path

    if cache_path.exists() and not force_refresh:
        age_days = (time.time() - cache_path.stat().st_mtime) / 86400
        if age_days < cfg.universe.refresh_days:
            tickers = pd.read_csv(cache_path)["ticker"].tolist()
            logger.info("Loaded %d tickers from cache %s", len(tickers), cache_path)
            return tickers

    logger.info("Fetching S&P 500 constituents from Wikipedia")
    response = requests.get(WIKI_SP500_URL, headers=WIKI_HEADERS, timeout=30)
    response.raise_for_status()

    table = pd.read_html(io.StringIO(response.text), match="Symbol")[0]
    tickers = [normalize_ticker(t) for t in table["Symbol"].tolist()]

    cache_path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"ticker": tickers}).to_csv(cache_path, index=False)
    logger.info("Fetched %d tickers, cached to %s", len(tickers), cache_path)

    return tickers


def _to_long(raw, ticker):
    raw = raw.dropna(how="all")
    if raw.empty:
        return None

    missing = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c not in raw.columns]
    if missing:
        return None

    index = raw.index
    if getattr(index, "tz", None) is not None:
        index = index.tz_localize(None)

    out = pd.DataFrame(
        {
            "date": index,
            "ticker": ticker,
            "open": raw["Open"].to_numpy(),
            "high": raw["High"].to_numpy(),
            "low": raw["Low"].to_numpy(),
            "close": raw["Close"].to_numpy(),
            "volume": raw["Volume"].to_numpy(),
        }
    )

    return out.dropna(subset=["close"])


def _extract_ticker_frame(raw, ticker):
    if isinstance(raw.columns, pd.MultiIndex):
        if ticker not in raw.columns.get_level_values(0):
            return None
        return raw[ticker]
    return raw


def download_ohlcv(tickers, start, end, max_retries=3, batch_size=50):
    frames = []
    failed = []
    batches = [tickers[i : i + batch_size] for i in range(0, len(tickers), batch_size)]

    for batch_num, batch in enumerate(batches, start=1):
        logger.info("Batch %d/%d: downloading %d tickers", batch_num, len(batches), len(batch))

        raw = None
        for attempt in range(1, max_retries + 1):
            try:
                raw = yf.download(
                    batch,
                    start=start,
                    end=end,
                    auto_adjust=True,
                    group_by="ticker",
                    threads=True,
                    progress=False,
                )
                break
            except Exception as exc:
                logger.warning(
                    "Batch %d attempt %d/%d failed: %s", batch_num, attempt, max_retries, exc
                )

        if raw is None or raw.empty:
            logger.warning("Batch %d returned no data, marking %d tickers failed", batch_num, len(batch))
            failed.extend(batch)
            continue

        for ticker in batch:
            ticker_raw = _extract_ticker_frame(raw, ticker)
            long_df = _to_long(ticker_raw, ticker) if ticker_raw is not None else None

            if long_df is None or long_df.empty:
                failed.append(ticker)
            else:
                frames.append(long_df)

    if not frames:
        return pd.DataFrame(columns=OHLCV_COLUMNS), failed

    combined = pd.concat(frames, ignore_index=True)
    combined = combined.sort_values(["ticker", "date"]).reset_index(drop=True)

    return combined[OHLCV_COLUMNS], failed


def fetch_universe_ohlcv(cfg, force_refresh=False):
    combined_path = cfg.data.combined_path

    if combined_path.exists() and not force_refresh:
        df = pd.read_parquet(combined_path)
        logger.info("Loaded cached OHLCV from %s (%d rows)", combined_path, len(df))
        return df, []

    tickers = fetch_sp500_tickers(cfg, force_refresh=force_refresh)
    df, failed = download_ohlcv(
        tickers,
        cfg.data.start_date,
        cfg.data.end_date,
        max_retries=cfg.data.max_retries,
    )

    n_ok = df["ticker"].nunique() if not df.empty else 0
    logger.info("Download complete: %d succeeded, %d failed", n_ok, len(failed))

    combined_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(combined_path, index=False)
    logger.info("Wrote %d rows to %s", len(df), combined_path)

    return df, failed


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    cfg = load_config()
    df, failed = fetch_universe_ohlcv(cfg)

    n_ok = df["ticker"].nunique() if not df.empty else 0
    print()
    print(f"tickers with data : {n_ok}")
    print(f"tickers failed    : {len(failed)}")
    if failed:
        print(f"failed list       : {failed}")
    if not df.empty:
        print(f"date range        : {df['date'].min().date()} -> {df['date'].max().date()}")
    print(f"dataframe shape   : {df.shape}")

CUT_DATES = {               # first real trading day
    "SW": "2024-07-08",     # smurfit westrock nyse listing
    "FERG": "2021-03-08",   # ferguson nyse listing
    "AMCR": "2019-06-11",   # amcor nyse listing
    "HWM": "2016-12-23",    # end of zero volume block after alcoa split
    "VRT": "2020-02-07",    # vertiv merger; earlier rows are spac shell
}

def clean_volume(df):
    # rule one, map each row's ticker to its cut date
    cutoff = pd.to_datetime(df["ticker"].map(CUT_DATES))
    keep = (cutoff.isna()) | (df["date"] >= cutoff)
    df = df[keep]

    # rule two: drop remaining single day zero volume glitches
    df = df[df["volume"] > 0]


    return df.reset_index(drop=True)

def add_series_id(df):
    # copy of name
    df["series_id"] = df["ticker"]

    # find the rows to change
    moved = (
        (df["ticker"] == "DHR")
        & (df["date"] >= "2016-07-05")
    )

    # change those rows
    df.loc[moved, "series_id"] = "DHR_2"

    return df


def validate_clean(df, max_flat_run = 10):
    """fail loudly if stale data is present after cleaning"""
    # check one: no zero volume rows
    assert (df["volume"] > 0).all(), "zero-volume rows remain"

    # check two: longest run of unchanged closes per ticker
    prev_close = df.groupby("ticker")["close"].shift(1)
    is_flat = df["close"] == prev_close
    run_id = (~is_flat).groupby(df["ticker"]).cumsum()
    run_len = is_flat.groupby([df["ticker"], run_id]).sum()
    worst = run_len.max()
    assert worst <= max_flat_run, f"flat-price run of {worst} days found"



