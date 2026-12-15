
import pandas as pd
import numpy as np


def clean_data(df):
    """
    Clean the hotel price dataset.
    """

    # Remove duplicate rows
    df = df.drop_duplicates().copy()

    # Convert price to numeric
    df["price_mad"] = pd.to_numeric(
        df["price_mad"], errors="coerce"
    )

    # Remove rows with missing or invalid target
    df = df.dropna(subset=["price_mad"])
    df = df[df["price_mad"] > 0]

    return df
NUMERIC_FEATURES = [
    "rating",
    "distance_stadium_km",
    "distance_ref_center_km",
    "days_before_booking",
    "stay_month",
    "stay_day_of_week",
    "is_weekend",
    "is_school_vacation",
    "is_ramadan",
    "is_public_holiday",
    "is_sports_event",
]

CATEGORICAL_FEATURES = [
    "city",
    "neighborhood",
    "category",
]

FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
