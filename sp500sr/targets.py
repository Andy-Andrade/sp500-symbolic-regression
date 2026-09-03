import pandas as pd



def add_forward_return(df, horizon = 1):

    df["fwd_return"] = (
        df.groupby("ticker")["close"].shift(-horizon) / df["close"] - 1
    )
    return df




