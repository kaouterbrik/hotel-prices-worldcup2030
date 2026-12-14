from pathlib import Path

import folium
import pandas as pd
import streamlit as st
from branca.colormap import LinearColormap
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]

st.set_page_config(page_title="Hotel prices - World Cup 2030", layout="wide")
st.title("Hotel prices in the 2030 World Cup host cities")


@st.cache_data
def load():
    hotels = pd.read_csv(ROOT / "data/processed/hotels_map.csv")
    stadiums = pd.read_csv(ROOT / "data/external/stadiums.csv")
    return hotels, stadiums


hotels, stadiums = load()

city = st.sidebar.selectbox("City", sorted(hotels.city.unique()))
pmin, pmax = int(hotels.median_price_mad.min()), int(hotels.median_price_mad.quantile(0.99))
price_range = st.sidebar.slider("Median price per night (MAD)", pmin, pmax, (pmin, pmax))

d = hotels[(hotels.city == city) & hotels.median_price_mad.between(*price_range)]
st.write(f"{len(d)} hotels shown")

st_row = stadiums[stadiums.city == city].iloc[0]
m = folium.Map(location=[st_row.lat, st_row.lon], zoom_start=11, tiles="OpenStreetMap")

lo, hi = d.median_price_mad.quantile(0.05), d.median_price_mad.quantile(0.95)
cmap = LinearColormap(["green", "yellow", "red"], vmin=lo, vmax=hi, caption="Median price (MAD)")
cmap.add_to(m)

for r in d.itertuples():
    folium.CircleMarker(
        [r.lat, r.lon], radius=4, weight=0, fill=True, fill_opacity=0.8,
        color=cmap(min(max(r.median_price_mad, lo), hi)),
        tooltip=f"{r.hotel_name} - {r.median_price_mad:.0f} MAD - {r.distance_stadium_km:.1f} km from stadium",
    ).add_to(m)

folium.Marker([st_row.lat, st_row.lon], tooltip=st_row.stadium,
              icon=folium.Icon(color="black", icon="star")).add_to(m)

if len(d) > 0:
    m.fit_bounds([
        [min(d.lat.quantile(0.02), st_row.lat), min(d.lon.quantile(0.02), st_row.lon)],
        [max(d.lat.quantile(0.98), st_row.lat), max(d.lon.quantile(0.98), st_row.lon)],
    ])
st_folium(m, width=1100, height=600, returned_objects=[])