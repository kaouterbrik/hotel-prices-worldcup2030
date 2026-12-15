import joblib
from pathlib import Path
import pandas as pd
import numpy as np

from sklearn.model_selection import cross_val_score
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from sklearn.linear_model import LinearRegression, Ridge
from sklearn.ensemble import RandomForestRegressor

from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def compare_models(
    X_train,
    X_test,
    y_train,
    y_test,
    numeric_features,
    categorical_features,
    cv=5
):
    """
    Train and compare three regression models.
    """

    # Numerical preprocessing
    num_pipeline = make_pipeline(
        SimpleImputer(strategy="median"),
        StandardScaler()
    )

    # Categorical preprocessing
    cat_pipeline = make_pipeline(
        SimpleImputer(strategy="most_frequent"),
        OneHotEncoder(handle_unknown="ignore")
    )

    # Combine preprocessing steps
    preprocessor = ColumnTransformer([
        ("num", num_pipeline, numeric_features),
        ("cat", cat_pipeline, categorical_features)
    ])

    # Define models
    models = {
        "Linear Regression": LinearRegression(),
        "Ridge Regression": Ridge(alpha=1.0),
        "Random Forest": RandomForestRegressor(
            n_estimators=100,
            random_state=42
        )
    }

    results = []
    trained_models = {}

    for name, model in models.items():

        # Preprocessing + model
        pipeline = make_pipeline(preprocessor, model)

        # Cross-validation on training data
        cv_scores = cross_val_score(
            pipeline,
            X_train,
            y_train,
            cv=cv,
            scoring="neg_root_mean_squared_error"
        )

        # Train model
        pipeline.fit(X_train, y_train)

        # Predictions
        predictions = pipeline.predict(X_test)

        # Evaluation
        mae = mean_absolute_error(y_test, predictions)
        rmse = np.sqrt(mean_squared_error(y_test, predictions))
        r2 = r2_score(y_test, predictions)

        results.append({
            "Model": name,
            "CV_RMSE": -cv_scores.mean(),
            "MAE": mae,
            "RMSE": rmse,
            "R2": r2
        })

        trained_models[name] = pipeline

    results_df = pd.DataFrame(results)

    return results_df.sort_values("RMSE"), trained_models
# Load the final trained model
def load_best_model():
    model_path = (
        Path(__file__).resolve().parent.parent
        / "models"
        / "best_hotel_price_model.joblib"
    )

    return joblib.load(model_path)


# Predict hotel prices
def predict_prices(data):
    model = load_best_model()
    predictions = model.predict(data)
    return predictions