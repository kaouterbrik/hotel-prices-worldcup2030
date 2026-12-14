from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]

prices = pd.read_csv(ROOT / "data/raw/prices_raw.csv")
agg = prices.groupby("hotel_url").agg(
    hotel_name=("hotel_name", "first"),
    neighborhood=("neighborhood", "first"),
    category=("category", "first"),
    rating=("rating", "first"),
    median_price_mad=("price_mad", "median"),
    n_prices=("price_mad", "size"),
).reset_index()

geo = pd.read_csv(ROOT / "data/processed/hotels_geo.csv")
out = geo.merge(agg, on="hotel_url", how="inner")
out.to_csv(ROOT / "data/processed/hotels_map.csv", index=False, encoding="utf-8-sig")
print(len(out), "hotels ->", ROOT / "data/processed/hotels_map.csv")