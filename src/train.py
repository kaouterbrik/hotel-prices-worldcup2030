"""Entraînement : 3 modèles, validation croisée par hôtel, SHAP. Lancer depuis la racine du dépôt."""
from pathlib import Path

import joblib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shap
from sklearn.compose import ColumnTransformer, TransformedTargetRegressor
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder, StandardScaler

from features import CATEGORICAL_FEATURES as CAT, FEATURES, NUMERIC_FEATURES as NUM

ROOT = Path(__file__).resolve().parents[1]
(ROOT / "report").mkdir(exist_ok=True)

df = pd.read_csv(ROOT / "data/processed/hotels_prepared.csv")
geo = pd.read_csv(ROOT / "data/processed/hotels_geo.csv").drop(columns="city")
df = df.merge(geo, on="hotel_url", how="left")

stay = pd.to_datetime(df["stay_date"])
events = pd.read_csv(ROOT / "data/external/events.csv", parse_dates=["start_date", "end_date"])
df["is_weekend"] = (stay.dt.dayofweek >= 5).astype(int)
for kind in ["school_vacation", "ramadan", "public_holiday", "sports_event"]:
    flag = pd.Series(False, index=df.index)
    for e in events[events.event_type == kind].itertuples():
        flag |= stay.between(e.start_date, e.end_date) & ((e.city == "all") | (df.city == e.city))
    df[f"is_{kind}"] = flag.astype(int)

# Valeurs aberrantes : 1 % le plus cher écarté (à justifier dans le rapport)
limit = df.price_mad.quantile(0.99)
print(f"Seuil : {limit:.0f} MAD, lignes écartées : {(df.price_mad > limit).sum()}")
df = df[df.price_mad <= limit].reset_index(drop=True)
X, y, groups = df[FEATURES], df.price_mad, df.hotel_url


def build(model, onehot=False):
    encoder = (OneHotEncoder(handle_unknown="ignore") if onehot
               else OrdinalEncoder(handle_unknown="use_encoded_value", unknown_value=-1))
    num = Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())])
    cat = Pipeline([("imp", SimpleImputer(strategy="constant", fill_value=-1, missing_values=np.nan)),
                    ("enc", encoder)])
    pre = ColumnTransformer([("num", num, NUM), ("cat", cat, CAT)])
    pipe = Pipeline([("pre", pre), ("model", model)])
    return TransformedTargetRegressor(pipe, func=np.log1p, inverse_func=np.expm1)


# Catégorielles en texte pour un encodage homogène
X = X.copy()
X["neighborhood"] = X["neighborhood"].fillna("Inconnu")

models = {
    "Ridge": build(Ridge(alpha=10), onehot=True),
    "Random Forest": build(RandomForestRegressor(n_estimators=100, max_depth=15,
                                                 min_samples_leaf=20, n_jobs=-1, random_state=42)),
    "Gradient Boosting": build(HistGradientBoostingRegressor(random_state=42)),
}
rows = []
for name, model in models.items():
    pred = cross_val_predict(model, X, y, groups=groups, cv=GroupKFold(5))
    rows.append({"Modele": name, "MAE": mean_absolute_error(y, pred),
                 "RMSE": np.sqrt(mean_squared_error(y, pred)), "R2": r2_score(y, pred)})
    print(rows[-1])

results = pd.DataFrame(rows).sort_values("MAE")
results.to_csv(ROOT / "report/resultats_modeles.csv", index=False)
best_name = results.iloc[0].Modele
best = models[best_name].fit(X, y)
joblib.dump(best, ROOT / "models/best_hotel_price_model.joblib", compress=3)
print("Meilleur modèle :", best_name)

# SHAP sur le Gradient Boosting (valeurs en log du prix)
gb = models["Gradient Boosting"].fit(X, y).regressor_
sample = X.sample(2000, random_state=42)
Z = pd.DataFrame(gb["pre"].transform(sample), columns=FEATURES)
values = shap.TreeExplainer(gb["model"]).shap_values(Z)
shap.summary_plot(values, Z, show=False)
plt.tight_layout()
plt.savefig(ROOT / "report/shap_summary.png", dpi=150)
