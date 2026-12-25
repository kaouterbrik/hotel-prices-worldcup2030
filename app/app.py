import json
from datetime import date, timedelta
from pathlib import Path

import folium
import joblib
import pandas as pd
import streamlit as st
from branca.colormap import LinearColormap
from streamlit_folium import st_folium

ROOT = Path(__file__).resolve().parents[1]
@st.cache_resource
def load_model():
    model_path = ROOT / "models" / "best_hotel_price_model.joblib"
    return joblib.load(model_path)


model = load_model()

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

tab_map, tab_analysis, tab_about, tab_prediction = st.tabs([
    "Map",
    "Analysis",
    "About the data",
    "Price Prediction"
])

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

        # isochrones voiture 10, 20 et 30 min autour du stade
        iso_path = ROOT / "data/external/isochrones.geojson"
        if iso_path.exists():
            iso = json.loads(iso_path.read_text(encoding="utf-8"))
            iso["features"] = [f for f in iso["features"] if f["properties"]["city"] == city]
            folium.GeoJson(iso, style_function=lambda f: {"weight": 1, "fillOpacity": 0.08}).add_to(m)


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
- Shaded areas on the map: 10, 20 and 30 minute driving isochrones (openrouteservice).
- The scraping was done for academic purposes, at a low request rate, on public listing information only.

### Reference stadium by city
"""
    )
    st.dataframe(stadiums[["city", "stadium"]], hide_index=True)

# ---- tab 4: price prediction ----
with tab_prediction:
    st.subheader("Estimate a hotel room price")

    @st.cache_data
    def load_prediction_data():
        booking = pd.read_csv(ROOT / "data/processed/booking_prices.csv")
        events = pd.read_csv(ROOT / "data/external/events.csv")
        return booking, events

    booking, events = load_prediction_data()

    city_options = sorted(booking["city"].dropna().unique())
    selected_city = st.selectbox("City", city_options)

    neighborhoods = sorted(
        booking.loc[
            booking["city"] == selected_city, "neighborhood"
        ].dropna().unique()
    )

    with st.form("prediction_form"):
        neighborhood = st.selectbox("Neighborhood", neighborhoods)

        category_options = ["Unknown", 1, 2, 3, 4, 5]
        category_choice = st.selectbox(
            "Booking category", category_options
        )

        rating = st.slider("Hotel rating (out of 10)", 1.0, 10.0, 8.0)
        distance_stadium = st.number_input(
            "Distance to stadium (km)", min_value=0.0, value=5.0
        )
        distance_center = st.number_input(
            "Distance to city center (km)", min_value=0.0, value=3.0
        )

        booking_date = st.date_input("Booking date", value=date.today())
        stay_date = st.date_input("Stay date", value=date.today() + timedelta(days=30))

        submitted = st.form_submit_button("Predict price")

    if submitted:
        if stay_date <= booking_date:
            st.error("The stay date must be after the booking date.")
        else:
            stay = pd.Timestamp(stay_date)
            booking_day = pd.Timestamp(booking_date)

            matching_events = events[
                (
                    (events["city"] == selected_city)
                    | (events["city"] == "all")
                )
                & (pd.to_datetime(events["start_date"]) <= stay)
                & (pd.to_datetime(events["end_date"]) >= stay)
            ]

            event_types = matching_events["event_type"].tolist()

            input_data = pd.DataFrame([{
                "rating": rating,
                "distance_stadium_km": distance_stadium,
                "distance_ref_center_km": distance_center,
                "days_before_booking": (stay - booking_day).days,
                "stay_month": stay.month,
                "stay_day_of_week": stay.dayofweek,
                "is_weekend": int(stay.dayofweek >= 5),
                "is_school_vacation": int("school_vacation" in event_types),
                "is_ramadan": int("ramadan" in event_types),
                "is_public_holiday": int("public_holiday" in event_types),
                "is_sports_event": int("sports_event" in event_types),
                "city": selected_city,
                "neighborhood": neighborhood,
                "category": (
                    float(category_choice)
                    if category_choice != "Unknown"
                    else float("nan")
                )
            }])

            prediction = model.predict(input_data)[0]

            st.success(
                f"Estimated price: {prediction:,.0f} MAD per night"
            )
            st.caption(
                "This is a model estimate, not a guaranteed Booking price."
            )
