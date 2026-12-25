"""Isochrones voiture (10, 20, 30 min) autour des stades, via OpenRouteService."""
import json
import os
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
stadiums = pd.read_csv(ROOT / "data/external/stadiums.csv")
features = []
for s in stadiums.itertuples():
    r = requests.post(
        "https://api.heigit.org/openrouteservice/v2/isochrones/driving-car",
        headers={"Authorization": os.environ["ORS_API_KEY"]},
        json={"locations": [[s.lon, s.lat]], "range": [600, 1200, 1800]},
        timeout=60,
    )
    r.raise_for_status()
    # grandes zones d'abord, pour que les petites restent visibles
    for f in sorted(r.json()["features"], key=lambda f: -f["properties"]["value"]):
        f["properties"]["city"] = s.city
        features.append(f)

out = ROOT / "data/external/isochrones.geojson"
out.write_text(json.dumps({"type": "FeatureCollection", "features": features}), encoding="utf-8")
print(len(features), "isochrones ->", out)
