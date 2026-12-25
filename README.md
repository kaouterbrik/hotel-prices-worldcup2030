# Prix des hôtels : villes hôtes du Mondial 2030

Projet Capstone Data Science, EHTP GIS (sujet 12).

**Application :** https://hotel-prices-worldcup2030-9ohs5wjcbpc6z8grxz3k9u.streamlit.app/

## Objectif
Prédire le prix d'une nuit d'hôtel à Casablanca, Rabat, Marrakech,
Tanger, Agadir et Fès, et étudier les prix pendant les événements.

## Résultats (validation croisée par hôtel)
| Modèle | MAE (MAD) | RMSE (MAD) | R² |
|---|---|---|---|
| Ridge | 372 | 699 | 0,11 |
| Random Forest | 372 | 692 | 0,13 |
| Gradient Boosting (retenu) | 354 | 676 | 0,17 |

## Limites
- Une seule collecte (13 et 14 décembre 2026), sans suivi sur 2 mois.
- 1 % des prix les plus élevés écartés.
- Pouvoir prédictif modeste.

## Exécution
    pip install -r app/requirements.txt
    streamlit run app/app.py