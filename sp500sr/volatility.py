import pandas as pd

def add_volatility(df,window=21):
    daily_ret = df.groupby("ticker")["close"].pct_change()
    df[f"vol_{window}"] = (
        daily_ret.groupby(df["ticker"]).rolling(window).std().reset_index(0, drop=True)
    )
    return df
