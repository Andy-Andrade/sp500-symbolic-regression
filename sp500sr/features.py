import pandas as pd

def add_momentum(df, window=21):
    df[f"mom_{window}"] = (
        df["close"] / df.groupby("ticker")["close"].shift(window) - 1
    )
    return df
