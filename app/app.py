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

# ---- sidebar filters ----
city = st.sidebar.selectbox("City", sorted(hotels.city.unique()))
pmin = int(hotels.median_price_mad.min())
pmax = int(hotels.median_price_mad.quantile(0.99))
price_range = st.sidebar.slider("Median price per night (MAD)", pmin, pmax, (pmin, pmax))
st.sidebar.caption("Prices are the median over all collected stay dates (Dec 2026 - Mar 2027).")

tab_map, tab_analysis, tab_about = st.tabs(["Map", "Analysis", "About the data"])

# ---- tab 1: map ----
with tab_map:
    d = hotels[(hotels.city == city) & hotels.median_price_mad.between(*price_range)]
    st.write(f"{len(d)} hotels shown")
    st_row = stadiums[stadiums.city == city].iloc[0]

    if pd.isna(st_row.lat) or pd.isna(st_row.lon):
        st.warning("The stadium coordinates are missing for this city.")
    elif d.empty:
        st.info("No hotel in this price range.")
    else:
        m = folium.Map(location=[st_row.lat, st_row.lon], zoom_start=11, tiles="OpenStreetMap")

        lo, hi = d.median_price_mad.quantile(0.05), d.median_price_mad.quantile(0.95)
        if lo == hi:
            hi = lo + 1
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

        m.fit_bounds([
            [min(d.lat.quantile(0.02), st_row.lat), min(d.lon.quantile(0.02), st_row.lon)],
            [max(d.lat.quantile(0.98), st_row.lat), max(d.lon.quantile(0.98), st_row.lon)],
        ])
        st_folium(m, width=1100, height=600, returned_objects=[])

# ---- tab 2: analysis ----
with tab_analysis:
    st.subheader("Median hotel price by city")
    by_city = hotels.groupby("city").median_price_mad.median().sort_values()
    st.bar_chart(by_city)
    st.caption("Median of each hotel's median nightly price (MAD).")

    st.subheader(f"Price versus distance to the stadium: {city}")
    s_all = hotels[hotels.city == city]
    cap = s_all.median_price_mad.quantile(0.99)
    s = s_all[s_all.median_price_mad <= cap]
    st.scatter_chart(s, x="distance_stadium_km", y="median_price_mad")
    st.caption(
        f"One point per hotel ({len(s)} hotels). The most expensive 1% are hidden so the chart stays readable. "
        "x axis: distance to the stadium (km), y axis: median nightly price (MAD)."
    )

    st.subheader(f"Neighborhoods in {city}")
    nb = (
        s_all.dropna(subset=["neighborhood"])
        .groupby("neighborhood")
        .agg(
            hotels=("hotel_url", "size"),
            median_price_mad=("median_price_mad", "median"),
            median_distance_stadium_km=("distance_stadium_km", "median"),
        )
        .query("hotels >= 5")
        .sort_values("hotels", ascending=False)
        .round(1)
        .head(20)
    )
    if nb.empty:
        st.info("Not enough hotels per neighborhood to summarize.")
    else:
        st.dataframe(nb, use_container_width=True)
        st.caption("Neighborhoods with at least 5 hotels, 20 largest shown.")

# ---- tab 3: about ----
with tab_about:
    n_rows = int(hotels.n_prices.sum())
    st.markdown(
        f"""
### Project
Prediction of hotel room prices (MAD per night) in the six Moroccan cities that will host
2030 World Cup matches: Casablanca, Rabat, Marrakech, Tangier, Agadir and Fès.
EHTP GIS, Data Science capstone (subject 12).

### Data on this page
- **{len(hotels):,} hotels** with coordinates and **{n_rows:,} price records**.
- **Prices:** scraped from Booking (1 night, 2 adults, 1 room, MAD), for stay dates from
  December 2026 to March 2027, collected on 13-14 December 2026.
- **Hotel coordinates:** read from each hotel's Booking page (about 95% of hotels have them).
- **Stadiums:** OpenStreetMap and Wikipedia. The distance to the stadium is a straight-line
  (haversine) distance to the reference stadium of the hotel's city.

### Limits
- All prices were collected within about 15 hours. They are snapshots for different stay dates,
  not a follow-up of prices over time.
- The data covers 2026-2027, so it cannot show a World Cup effect.
- The map shows each hotel's median price over the collected stay dates. It is a description of the data,
  not a model prediction.
- Hotels without coordinates are not shown.
- The scraping was done for academic purposes, at a low request rate, on public listing information only.

### Reference stadium by city
"""
    )
    st.dataframe(stadiums[["city", "stadium"]], hide_index=True)