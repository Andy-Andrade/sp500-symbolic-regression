def gap_start(data, cutoff, gap = 5):
    days = (
        data["date"]
        .drop_duplicates()
        .sort_values()
    )
    days = days[days <= cutoff]
    return days.iloc[-gap]

def split_data(data, train_end, val_end, gap=5):
    train_gap = gap_start(data, train_end, gap)
    val_gap = gap_start(data, val_end, gap)

    train = data[data["date"] < train_gap]
    val = data[
        (data["date"] > train_end)
        & (data["date"] < val_gap)
    ]
    test = data[data["date"] > val_end]
    return train, val, test
    