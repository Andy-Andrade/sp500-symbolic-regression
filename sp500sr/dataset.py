from sp500sr.data import (
    clean_volume,
    validate_clean,
    add_series_id,
)

from sp500sr.features import (
    add_momentum,
    add_volatility,
    add_volume_ratio,
    add_rsi,
    zscore_features,
)

from sp500sr.targets import add_forward_return

def build_dataset(prices, horizon = 5):
    df = clean_volume(prices)
    validate_clean(df)

    df = add_series_id(df)
    df = add_momentum(df)
    df = add_volatility(df)
    df = add_volume_ratio(df)
    df = add_volume_ratio(df)
    df = add_rsi(df)

    raw_cols = [
        "mom_21", "vol_21",
        "vol_ratio_21", "rsi_14",
    ]
    df = zscore_features(df, raw_cols)

    df = add_forward_return(df, horizon=horizon)

    z_cols = [c + "_z" for c in raw_cols]
    data = df.dropna(
        subset=z_cols + ["fwd_return"]
    )

    day_avg = (
        data.groupby("date")["fwd_return"]
        .transform("mean")
    )
    data["target"] = data["fwd_return"] - day_avg


    keep = ['date', 'ticker'] + z_cols + ['fwd_return', 'target']
    data = data[keep]
    return data



