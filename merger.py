"""Combine several cleaned datasets into one."""
import pandas as pd


def merge_frames(frames, mode="concat", key=None):
    """
    concat: stack the datasets (same kind of data, e.g. monthly sales files).
    join:   outer-join the datasets on a shared key column (e.g. customer_id).
    """
    if len(frames) == 1:
        return next(iter(frames.values())).reset_index(drop=True)
    if mode == "join":
        if not key:
            raise ValueError("--key is required when --mode join")
        missing = [n for n, f in frames.items() if key not in f.columns]
        if missing:
            raise ValueError(f"key column '{key}' not found in: {', '.join(missing)}")
        items = iter(frames.items())
        _, merged = next(items)
        for name, f in items:
            merged = merged.merge(f, on=key, how="outer", suffixes=("", f"_{name}"))
        return merged
    return pd.concat(frames.values(), ignore_index=True, sort=False)
