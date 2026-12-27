import pandas as pd

def add_momentum(df, window=21):
    df[f"mom_{window}"] = (
        df["close"] / df.groupby("series_id")["close"].shift(window) - 1
    )
    return df

def add_volatility(df,window=21):
    daily_ret = df.groupby("series_id")["close"].pct_change()
    df[f"vol_{window}"] = (
        daily_ret.groupby(df["series_id"]).rolling(window).std().reset_index(0, drop=True)
    )
    return df

def add_volume_ratio(df, window = 21):
    avg_volume = (
        df.groupby("series_id")["volume"].rolling(window).mean().reset_index(0, drop=True)
    )
    df[f"vol_ratio_{window}"] = df["volume"] / avg_volume
    return df

def add_rsi(df, window=14):
    delta = df.groupby("series_id")["close"].diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.groupby(df["series_id"]).rolling(window).mean().reset_index(0, drop=True)
    avg_loss = loss.groupby(df["series_id"]).rolling(window).mean().reset_index(0, drop=True)

    ## rs value
    rs = avg_gain / avg_loss

    ## rsi == 100 - (100/(1+RS))
    df[f"rsi_{window}"] = 100 -(100 / (1+rs))
    return df

def zscore_features(df, feature_cols):
    for col in feature_cols:
        df[f"{col}_z"] = (
            (df[col] - df.groupby("date")[col].transform("mean"))
            / df.groupby("date")[col].transform("std")
        ) 
    return df
