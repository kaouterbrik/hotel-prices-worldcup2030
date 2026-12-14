from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def haversine_km(lat1, lon1, lat2, lon2):
    R = 6371.0
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dphi = p2 - p1
    dlmb = np.radians(lon2) - np.radians(lon1)
    a = np.sin(dphi / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dlmb / 2) ** 2
    return 2 * R * np.arcsin(np.sqrt(a))


def main():
    prices = pd.read_csv(ROOT / "data/raw/prices_raw.csv", usecols=["hotel_url", "city"])
    coords = pd.read_csv(ROOT / "data/external/hotels_coords.csv")
    stadiums = pd.read_csv(ROOT / "data/external/stadiums.csv")
    centers = pd.read_csv(ROOT / "data/external/city_centers.csv")

    print("Stadiums used (check them on Google Maps):")
    print(stadiums[["city", "stadium", "lat", "lon"]].to_string(index=False))

    # one city per hotel = the city of the search where it appears most often
    hotel_city = (
        prices.groupby("hotel_url")["city"]
        .agg(city=lambda s: s.value_counts().index[0], n_cities="nunique")
        .reset_index()
    )
    print(f"\nHotels appearing in more than one city search: {(hotel_city.n_cities > 1).sum()}")

    h = hotel_city.merge(coords, on="hotel_url", how="inner")
    h = h.merge(stadiums[["city", "stadium", "lat", "lon"]].rename(
        columns={"lat": "st_lat", "lon": "st_lon"}), on="city", how="left")
    h = h.merge(centers[["city", "lat", "lon"]].rename(
        columns={"lat": "c_lat", "lon": "c_lon"}), on="city", how="left")

    h["distance_stadium_km"] = haversine_km(h.lat, h.lon, h.st_lat, h.st_lon).round(3)
    h["distance_ref_center_km"] = haversine_km(h.lat, h.lon, h.c_lat, h.c_lon).round(3)

    # distance to the nearest of the 6 stadiums (useful to spot hotels listed in the wrong city)
    all_d = np.column_stack([
        haversine_km(h.lat.values, h.lon.values, r.lat, r.lon) for r in stadiums.itertuples()
    ])
    h["distance_nearest_stadium_km"] = all_d.min(axis=1).round(3)
    h["nearest_stadium_city"] = stadiums["city"].values[all_d.argmin(axis=1)]

    out = h[["hotel_url", "city", "lat", "lon", "distance_stadium_km",
             "distance_ref_center_km", "distance_nearest_stadium_km", "nearest_stadium_city"]]
    out_path = ROOT / "data/processed/hotels_geo.csv"
    out.to_csv(out_path, index=False, encoding="utf-8-sig")

    print(f"\nSaved {len(out)} hotels -> {out_path}")
    print("\nMedian distance to the stadium (km), by city:")
    print(out.groupby("city")["distance_stadium_km"].describe()[["count", "min", "50%", "max"]].round(1))
    far = out[out.distance_stadium_km > 60]
    print(f"\nHotels more than 60 km from their city's stadium: {len(far)}")
    print(far.groupby("city").size())
    mismatch = out[out.city != out.nearest_stadium_city]
    print(f"Hotels whose nearest stadium is in another city: {len(mismatch)}")


if __name__ == "__main__":
    main()