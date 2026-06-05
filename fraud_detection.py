"""
Défi — Détection de fraude financière.

Vous devez implémenter la fonction `detect_fraud`.
La fonction `load_transactions` vous est FOURNIE (ne la modifiez pas).
"""

import csv
from datetime import datetime, timezone
from math import asin, cos, radians, sin, sqrt


def load_transactions(path):
    """Lit un fichier CSV de transactions et renvoie une liste de dicts."""
    transactions = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            transactions.append(_clean_row(row))
    return transactions


def _clean_row(row):
    def get(key):
        v = row.get(key)
        return v.strip() if isinstance(v, str) and v.strip() != "" else None

    amount_raw = get("amount")
    try:
        amount = float(amount_raw) if amount_raw is not None else None
    except ValueError:
        amount = None

    card_raw = get("card_present")
    if card_raw is None:
        card_present = None
    else:
        card_present = card_raw.lower() in ("true", "1", "yes", "oui")

    return {
        "transaction_id": get("transaction_id"),
        "timestamp": get("timestamp"),
        "user_id": get("user_id"),
        "amount": amount,
        "currency": get("currency"),
        "merchant": get("merchant"),
        "country": get("country"),
        "card_present": card_present,
    }


# ---------------------------------------------------------------------------
# Paramètres de détection (réglages métier centralisés et documentés).
# ---------------------------------------------------------------------------

# Champs sans lesquels une transaction ne peut pas être validée.
REQUIRED_FIELDS = ("amount", "user_id", "country")

# Un montant doit dépasser ce multiple de l'habitude du client pour alerter.
AMOUNT_FACTOR = 5.0
# Nombre minimum d'autres transactions du client pour juger une habitude fiable.
MIN_HISTORY = 3

# Vitesse de déplacement maximale plausible (avion de ligne ~900 km/h).
MAX_TRAVEL_KMH = 1000.0
# Si la distance entre deux pays est inconnue, on alerte en dessous de ce délai.
UNKNOWN_TRAVEL_MIN_HOURS = 2.0

# Rafale de transactions: trop d'opérations d'un même client en très peu de temps.
BURST_COUNT = 3
BURST_WINDOW_SECONDS = 60

# Scores associés à chaque règle (sert aussi de priorité: le plus haut l'emporte).
SCORE_NEGATIVE = 0.9
SCORE_AMOUNT_HIGH = 0.9
SCORE_GEO = 0.88
SCORE_MISSING = 0.85
SCORE_BURST = 0.7

# Centroïdes (lat, lon) de pays pour estimer une distance. Codes ISO-2.
# Couverture large afin que le contrôle de "voyage impossible" généralise.
_COUNTRY_COORDS = {
    # Europe
    "FR": (46.6, 2.4), "DE": (51.2, 10.4), "ES": (40.0, -4.0), "IT": (42.8, 12.8),
    "GB": (54.0, -2.0), "UK": (54.0, -2.0), "BE": (50.6, 4.6), "NL": (52.2, 5.3),
    "PT": (39.6, -8.0), "CH": (46.8, 8.2), "IE": (53.2, -8.0), "SE": (62.0, 15.0),
    "NO": (61.0, 8.0), "FI": (64.0, 26.0), "DK": (56.0, 9.5), "PL": (52.0, 19.0),
    "AT": (47.5, 14.5), "CZ": (49.8, 15.5), "SK": (48.7, 19.7), "HU": (47.2, 19.5),
    "RO": (45.9, 25.0), "BG": (42.7, 25.5), "GR": (39.1, 22.0), "HR": (45.1, 15.5),
    "RS": (44.0, 21.0), "SI": (46.1, 14.8), "UA": (49.0, 32.0), "BY": (53.7, 28.0),
    "LT": (55.2, 23.9), "LV": (56.9, 24.6), "EE": (58.6, 25.0), "IS": (64.9, -19.0),
    "LU": (49.8, 6.1), "RU": (61.5, 105.0), "TR": (39.0, 35.0), "CY": (35.1, 33.4),
    "MT": (35.9, 14.4), "AL": (41.2, 20.0), "MK": (41.6, 21.7), "BA": (44.0, 18.0),
    # Amériques
    "US": (39.8, -98.6), "CA": (56.1, -106.3), "MX": (23.6, -102.5),
    "BR": (-14.2, -51.9), "AR": (-38.4, -63.6), "CL": (-35.7, -71.5),
    "CO": (4.6, -74.3), "PE": (-9.2, -75.0), "VE": (6.4, -66.6), "EC": (-1.8, -78.2),
    "BO": (-16.3, -63.6), "PY": (-23.4, -58.4), "UY": (-32.5, -55.8),
    "CU": (21.5, -77.8), "DO": (18.7, -70.2), "GT": (15.8, -90.2), "CR": (9.7, -83.8),
    "PA": (8.5, -80.8), "JM": (18.1, -77.3),
    # Asie
    "CN": (35.9, 104.2), "JP": (36.2, 138.3), "KR": (36.5, 127.9), "KP": (40.3, 127.5),
    "IN": (21.0, 78.0), "PK": (30.4, 69.3), "BD": (23.7, 90.4), "LK": (7.9, 80.8),
    "ID": (-0.8, 113.9), "MY": (4.2, 101.9), "TH": (15.9, 100.9), "VN": (14.1, 108.3),
    "PH": (12.9, 121.8), "SG": (1.35, 103.8), "HK": (22.3, 114.2), "TW": (23.7, 121.0),
    "KH": (12.6, 104.9), "LA": (19.9, 102.5), "MM": (21.9, 95.9), "NP": (28.4, 84.1),
    "KZ": (48.0, 67.0), "UZ": (41.4, 64.6), "AF": (33.9, 67.7), "IR": (32.4, 53.7),
    "IQ": (33.2, 43.7), "SY": (35.0, 38.0), "IL": (31.0, 35.0), "JO": (30.6, 36.2),
    "LB": (33.9, 35.9), "SA": (23.9, 45.1), "AE": (23.4, 53.8), "QA": (25.3, 51.2),
    "KW": (29.3, 47.6), "OM": (21.5, 55.9), "YE": (15.6, 48.0), "GE": (42.3, 43.4),
    "AM": (40.1, 45.0), "AZ": (40.4, 47.6),
    # Afrique
    "ZA": (-30.6, 22.9), "EG": (26.8, 30.8), "MA": (31.8, -7.1), "DZ": (28.0, 1.7),
    "TN": (33.9, 9.6), "LY": (26.3, 17.2), "NG": (9.1, 8.7), "GH": (7.9, -1.0),
    "CI": (7.5, -5.5), "SN": (14.5, -14.5), "TG": (8.6, 0.8), "BJ": (9.3, 2.3),
    "BF": (12.2, -1.6), "ML": (17.6, -4.0), "NE": (17.6, 8.1), "CM": (7.4, 12.4),
    "KE": (-0.0, 37.9), "ET": (9.1, 40.5), "TZ": (-6.4, 34.9), "UG": (1.4, 32.3),
    "RW": (-1.9, 29.9), "CD": (-4.0, 21.8), "CG": (-0.2, 15.8), "GA": (-0.8, 11.6),
    "AO": (-11.2, 17.9), "MZ": (-18.7, 35.5), "ZW": (-19.0, 29.9), "ZM": (-13.1, 27.8),
    "GN": (9.9, -9.7), "GM": (13.4, -15.3), "MR": (21.0, -10.9), "SD": (12.9, 30.2),
    # Océanie
    "AU": (-25.3, 133.8), "NZ": (-41.0, 174.0), "FJ": (-17.7, 178.0), "PG": (-6.3, 143.9),
}


def _parse_amount(value):
    """Renvoie un float si le montant est exploitable, sinon None."""
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _parse_time(value):
    """Convertit un horodatage ISO 8601 en datetime UTC, sinon None."""
    if not value or not isinstance(value, str):
        return None
    text = value.strip().replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(text)
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _median(values):
    """Médiane d'une liste de nombres (robuste aux valeurs aberrantes)."""
    ordered = sorted(values)
    n = len(ordered)
    if n == 0:
        return None
    mid = n // 2
    if n % 2:
        return ordered[mid]
    return (ordered[mid - 1] + ordered[mid]) / 2.0


def _distance_km(country_a, country_b):
    """Distance approximative (km) entre deux pays via leurs centroïdes."""
    a = _COUNTRY_COORDS.get(country_a)
    b = _COUNTRY_COORDS.get(country_b)
    if a is None or b is None:
        return None
    lat1, lon1, lat2, lon2 = map(radians, (a[0], a[1], b[0], b[1]))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    h = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
    return 2 * 6371.0 * asin(sqrt(min(1.0, h)))


def detect_fraud(transactions):
    """Analyse une liste de transactions et renvoie un verdict pour chacune.

    Retour : list[dict] avec transaction_id, fraud_score (0-1),
    is_suspicious (bool), reason (str) — un résultat par transaction, même ordre.
    """
    if not transactions:
        return []

    # Index des règles déclenchées par transaction : {position: [(score, reason)]}
    flags = {i: [] for i in range(len(transactions))}

    # Regroupement par client pour analyser l'historique, la géo et la fréquence.
    by_user = {}
    for i, t in enumerate(transactions):
        t = t if isinstance(t, dict) else {}
        user = t.get("user_id")
        by_user.setdefault(user, []).append(i)

    # --- Niveau 1 : anomalies évidentes (par transaction, indépendantes) ---
    for i, t in enumerate(transactions):
        t = t if isinstance(t, dict) else {}
        amount = _parse_amount(t.get("amount"))

        missing = [f for f in REQUIRED_FIELDS if t.get(f) in (None, "")]
        if missing:
            flags[i].append(
                (SCORE_MISSING, "Champs obligatoires manquants: " + ", ".join(missing))
            )
        if amount is not None and amount <= 0:
            flags[i].append((SCORE_NEGATIVE, "Montant nul ou négatif"))

    # --- Niveaux 2 & 3 : logique métier par client ---
    for user, indices in by_user.items():
        amounts = [
            _parse_amount(transactions[i].get("amount")) for i in indices
        ]
        positive = [a for a in amounts if a is not None and a > 0]

        # Montant anormal par rapport à l'habitude du client.
        for i in indices:
            amount = _parse_amount(transactions[i].get("amount"))
            if amount is None or amount <= 0:
                continue
            others = list(positive)
            if amount in others:
                others.remove(amount)
            if len(others) >= MIN_HISTORY:
                baseline = _median(others)
                if baseline and amount > baseline * AMOUNT_FACTOR:
                    flags[i].append(
                        (SCORE_AMOUNT_HIGH,
                         "Montant très supérieur à l'habitude du client")
                    )

        # Incohérence géographique : voyage trop rapide entre deux pays.
        timed = []
        for i in indices:
            dt = _parse_time(transactions[i].get("timestamp"))
            country = transactions[i].get("country")
            if dt is not None and country:
                timed.append((dt, country, i))
        timed.sort(key=lambda x: x[0])
        for (dt1, c1, i1), (dt2, c2, i2) in zip(timed, timed[1:]):
            if c1 == c2:
                continue
            hours = (dt2 - dt1).total_seconds() / 3600.0
            dist = _distance_km(c1, c2)
            impossible = False
            if dist is not None:
                if hours <= 0 or dist / hours > MAX_TRAVEL_KMH:
                    impossible = True
            elif hours < UNKNOWN_TRAVEL_MIN_HOURS:
                impossible = True
            if impossible:
                reason = "Deux pays différents en trop peu de temps"
                flags[i1].append((SCORE_GEO, reason))
                flags[i2].append((SCORE_GEO, reason))

        # Fréquence anormale : rafale d'opérations dans une courte fenêtre.
        # Fenêtre glissante en O(n) : toute transaction appartenant à un groupe
        # d'au moins BURST_COUNT opérations en BURST_WINDOW_SECONDS est signalée.
        times = sorted(
            (dt, i) for i in indices
            if (dt := _parse_time(transactions[i].get("timestamp"))) is not None
        )
        left = 0
        for right in range(len(times)):
            while (times[right][0] - times[left][0]).total_seconds() > BURST_WINDOW_SECONDS:
                left += 1
            if right - left + 1 >= BURST_COUNT:
                for _, idx in times[left:right + 1]:
                    flags[idx].append(
                        (SCORE_BURST, "Fréquence de transactions anormale")
                    )

    # --- Agrégation : pour chaque transaction, on retient la règle la plus grave ---
    results = []
    for i, t in enumerate(transactions):
        t = t if isinstance(t, dict) else {}
        tid = t.get("transaction_id")
        triggered = flags[i]
        if triggered:
            score, reason = max(triggered, key=lambda x: x[0])
            results.append({
                "transaction_id": tid,
                "fraud_score": round(float(score), 2),
                "is_suspicious": True,
                "reason": reason,
            })
        else:
            results.append({
                "transaction_id": tid,
                "fraud_score": 0.0,
                "is_suspicious": False,
                "reason": "Transaction conforme au profil du client",
            })
    return results
