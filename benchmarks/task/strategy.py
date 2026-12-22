def positions(df):
    """Baseline: 1-day momentum."""
    px = df.pivot(index="t", columns="asset", values="close")
    return px.pct_change().clip(-.01, .01).fillna(0) * 10
