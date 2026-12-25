"""Effet des événements : chaque hôtel est comparé à lui-même (avec / sans événement)."""
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
(ROOT / "report").mkdir(exist_ok=True)

prices = pd.read_csv(ROOT / "data/processed/booking_prices.csv", parse_dates=["stay_date"])
events = pd.read_csv(ROOT / "data/external/events.csv", parse_dates=["start_date", "end_date"])

# Une colonne oui/non par type d'événement
kinds = sorted(events.event_type.unique())
for kind in kinds:
    prices[kind] = False
    for e in events[events.event_type == kind].itertuples():
        in_city = (e.city == "all") | (prices.city == e.city)
        prices[kind] |= prices.stay_date.between(e.start_date, e.end_date) & in_city

# Dates sans aucun événement = référence
normal = ~prices[kinds].any(axis=1)
base = prices[normal].groupby(["city", "hotel_url"]).price_mad.median()

rows = []
for kind in kinds:
    during = prices[prices[kind]].groupby(["city", "hotel_url"]).price_mad.median()
    change = ((during / base - 1) * 100).dropna()
    for city, c in change.groupby(level="city"):
        rows.append({"event": kind, "city": city, "hotels": len(c),
                     "median_change_pct": round(c.median(), 1),
                     "share_hotels_higher_pct": round((c > 0).mean() * 100, 1)})

result = pd.DataFrame(rows)
print(result.to_string(index=False))
result.to_csv(ROOT / "report/effet_evenements.csv", index=False)

table = result.pivot(index="city", columns="event", values="median_change_pct")
table.plot.bar(figsize=(10, 5))
plt.axhline(0, color="black", linewidth=0.8)
plt.ylabel("Variation médiane du prix (%)")
plt.title("Prix pendant un événement vs dates sans événement")
plt.tight_layout()
plt.savefig(ROOT / "report/effet_evenements.png", dpi=150)
