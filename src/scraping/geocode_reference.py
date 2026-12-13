import time
import pandas as pd
from geopy.geocoders import Nominatim

geo = Nominatim(user_agent="ehtp-gis-capstone-hotels", timeout=15)

# city -> (stadium name used in the file, search query)
STADIUMS = {
    "Casablanca": ("Grand Stade Hassan II", "Grand Stade Hassan II, Benslimane, Maroc"),
    "Rabat": ("Prince Moulay Abdellah", "Complexe sportif Prince Moulay Abdellah, Rabat, Maroc"),
    "Marrakech": ("Grand Stade de Marrakech", "Grand Stade de Marrakech, Maroc"),
    "Tangier": ("Grand Stade de Tanger", "Grand Stade de Tanger, Maroc"),
    "Agadir": ("Grand Stade d'Agadir", "Grand Stade d'Agadir, Maroc"),
    "Fes": ("Complexe sportif de Fes", "Complexe sportif de Fès, Maroc"),
}

# city -> (center name, search query)
CENTERS = {
    "Casablanca": ("Place des Nations Unies", "Place des Nations Unies, Casablanca, Maroc"),
    "Rabat": ("Gare Rabat-Ville", "Gare de Rabat-Ville, Rabat, Maroc"),
    "Marrakech": ("Place Jemaa el-Fna", "Jemaa el-Fna, Marrakech, Maroc"),
    "Tangier": ("Place du 9 Avril 1947", "Place du 9 avril 1947, Tanger, Maroc"),
    "Agadir": ("Place Prince Heritier", "Place du Prince Héritier, Agadir, Maroc"),
    "Fes": ("Place R'cif", "Place R'cif, Fès, Maroc"),
}


def lookup(query):
    time.sleep(1.2)  # Nominatim allows 1 request per second
    loc = geo.geocode(query, country_codes="ma")
    if loc is None:
        return None, None, None
    return loc.latitude, loc.longitude, loc.address


def build(table, kind, name_col):
    rows = []
    for city, (name, query) in table.items():
        lat, lon, addr = lookup(query)
        print(f"{kind:8} {city:11} lat={lat} lon={lon}")
        print(f"         found: {addr}")
        if lat is not None:
            print(f"         check: https://www.google.com/maps?q={lat},{lon}")
        rows.append({"city": city, name_col: name, "lat": lat, "lon": lon,
                     "source": "Nominatim/OSM"})
    return pd.DataFrame(rows)


stadiums = build(STADIUMS, "stadium", "stadium")
centers = build(CENTERS, "center", "center_name")

stadiums.to_csv("data/external/stadiums.csv", index=False, encoding="utf-8-sig")
centers.to_csv("data/external/city_centers.csv", index=False, encoding="utf-8-sig")
print("\nMissing:", stadiums[stadiums.lat.isna()].city.tolist(), centers[centers.lat.isna()].city.tolist())