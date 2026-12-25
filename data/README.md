# Documentation des données

Projet : prix des hôtels dans les villes hôtes de la Coupe du Monde 2030 (EHTP GIS, Capstone Data Science, sujet 12).

## Vue d'ensemble

| Fichier | Une ligne = | Lignes | Rôle |
|---|---|---|---|
| `data/processed/booking_prices.csv` | un hôtel × une date de séjour | 121 399 | Jeu de données principal (prix) |
| `data/external/hotels_coords.csv` | un hôtel | 8 243 | Coordonnées GPS lues sur Booking |
| `data/processed/hotels_geo.csv` | un hôtel | 8 243 | Coordonnées et distances géographiques |
| `data/processed/hotels_map.csv` | un hôtel | environ 8 200 | Table utilisée par l'application (prix médian par hôtel) |
| `data/external/stadiums.csv` | une ville | 6 | Stade de référence de chaque ville |
| `data/external/city_centers.csv` | une ville | 6 | Centre-ville de référence |
| `data/external/events.csv` | un événement | 10 | Calendrier : Ramadan, vacances, jours fériés |

Le fichier `booking_prices.csv` est une copie de `data/raw/prices_raw.csv` (dossier `data/raw/` ignoré par Git).

## 1. booking_prices.csv

Volumes : 121 399 lignes, 8 662 hôtels, 34 dates de séjour, 6 villes.

| Colonne | Type | Description |
|---|---|---|
| `hotel_name` | texte | Nom affiché sur Booking |
| `hotel_url` | texte | URL de la page de l'hôtel : **identifiant de l'hôtel** |
| `city` | texte | Ville de la recherche : Casablanca, Rabat, Marrakech, Tangier, Agadir, Fes |
| `neighborhood` | texte | Quartier lu sur la carte de l'hôtel (ex. Maârif). Peut être vide |
| `category` | nombre | Nombre d'étoiles. Vide pour les logements sans étoiles (appartements, etc.) |
| `rating` | nombre | Note des voyageurs sur 10. Vide s'il n'y a pas d'avis |
| `distance_center_km` | nombre | Distance au centre-ville **telle qu'affichée par Booking** (les mètres sont convertis en km) |
| `price_mad` | nombre | **Variable cible.** Prix affiché pour 1 nuit, 2 adultes, 1 chambre, en MAD, hors « taxes et frais ». Si une réduction est affichée, la valeur peut être le prix réduit ou le prix barré : à contrôler lors du nettoyage |
| `nights` | entier | Durée du séjour (toujours 1) |
| `stay_date` | date | Date d'arrivée (AAAA-MM-JJ), de décembre 2026 à mars 2027 |
| `collection_date` | date | Date de la collecte (13 ou 14 décembre 2026) |

Remarques :
- Le même hôtel apparaît à chaque date de séjour. Pour la validation croisée, découper **par hôtel** (GroupKFold sur `hotel_url`).
- Un hôtel peut apparaître dans les résultats de deux villes voisines.
- Les prix sont des instantanés collectés en quelques heures, pas un suivi dans le temps.

## 2. hotels_coords.csv

| Colonne | Description |
|---|---|
| `hotel_url` | Identifiant de l'hôtel |
| `lat`, `lon` | Latitude et longitude lues sur la page de l'hôtel (Booking) |

8 243 hôtels sur 8 662 ont des coordonnées (95 %). Les autres n'en ont pas sur leur page.

## 3. hotels_geo.csv

Produit par `src/build_geo_table.py`.

| Colonne | Description |
|---|---|
| `hotel_url` | Identifiant de l'hôtel |
| `city` | Ville dans laquelle l'hôtel apparaît le plus souvent |
| `lat`, `lon` | Coordonnées de l'hôtel |
| `distance_stadium_km` | Distance à vol d'oiseau (haversine) au stade de référence de sa ville |
| `distance_ref_center_km` | Distance à vol d'oiseau au centre-ville de référence (`city_centers.csv`), différente de `distance_center_km` de Booking |
| `distance_nearest_stadium_km` | Distance au stade le plus proche parmi les six |
| `nearest_stadium_city` | Ville de ce stade le plus proche (contrôle des hôtels listés dans une autre ville) |

## 4. hotels_map.csv

Produit par `src/build_app_data.py` pour l'application. Contient les colonnes de `hotels_geo.csv` plus : `hotel_name`, `neighborhood`, `category`, `rating`, `median_price_mad` (prix médian de l'hôtel sur toutes les dates collectées) et `n_prices` (nombre de relevés).

## 5. stadiums.csv et city_centers.csv

| Fichier | Colonnes |
|---|---|
| `stadiums.csv` | `city`, `stadium`, `lat`, `lon`, `source` |
| `city_centers.csv` | `city`, `center_name`, `lat`, `lon`, `source` |

Stades de référence : Casablanca (Stade Mohammed V, dans la ville, car le Grand Stade Hassan II est à environ 40 km et pas encore livré) et Rabat (Prince Moulay Abdellah) d'après Wikipédia ; les autres villes d'après OpenStreetMap (Nominatim). Les points sont à vérifier sur une carte.

## 6. events.csv

| Colonne | Description |
|---|---|
| `city` | Ville concernée, ou `all` pour les six villes |
| `start_date`, `end_date` | Période, bornes incluses |
| `event_type` | `school_vacation`, `public_holiday`, `ramadan` ou `sports_event` |
| `event_name` | Nom de l'événement |

Les dates du Ramadan et de l'Aïd sont **provisoires** (en attente de l'annonce officielle). La date du marathon de Marrakech est à vérifier.

## 7. Exemples de jointures

    import pandas as pd

    prices = pd.read_csv("data/processed/booking_prices.csv")
    geo = pd.read_csv("data/processed/hotels_geo.csv")
    df = prices.merge(geo.drop(columns="city"), on="hotel_url", how="left")

    ev = pd.read_csv("data/external/events.csv", parse_dates=["start_date", "end_date"])
    df["stay_date"] = pd.to_datetime(df["stay_date"])
    for t in ev.event_type.unique():
        flag = pd.Series(False, index=df.index)
        for r in ev[ev.event_type == t].itertuples():
            in_dates = (df.stay_date >= r.start_date) & (df.stay_date <= r.end_date)
            in_city = (df.city == r.city) if r.city != "all" else True
            flag |= in_dates & in_city
        df[f"is_{t}"] = flag.astype(int)

Les hôtels sans coordonnées ont `NaN` pour les distances après la jointure.

## 8. Méthode de collecte

- **Prix et coordonnées :** scraping de Booking avec Playwright (`src/scraping/`), à des fins académiques, avec des délais entre les requêtes, sur des informations publiques uniquement. Le scraping automatisé peut aller à l'encontre des conditions d'utilisation de Booking.
- **Stades et centres :** OpenStreetMap (API Nominatim) et Wikipédia.
- **Calendrier :** sources publiques (calendrier scolaire officiel, jours fériés, presse marocaine).

## 9. Limites

- Données de décembre 2026 à mars 2027 : aucun effet de la Coupe du Monde 2030 ne peut être mesuré.
- Environ 5 % des hôtels n'ont pas de coordonnées.
- Les distances sont à vol d'oiseau, pas des temps de trajet.