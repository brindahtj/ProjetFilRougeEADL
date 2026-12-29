import json
import sqlite3

base = sqlite3.connect(":memory:")
base.execute(
    "CREATE TABLE evenements (id INTEGER PRIMARY KEY, charge TEXT)"
)  # JSON stocké tel quel

# Trois événements UrbanHub, trois formes : aucun schéma commun imposé à l'écriture
base.executemany(
    "INSERT INTO evenements (charge) VALUES (?)",
    [
        (
            json.dumps(
                {
                    "type": "pollution",
                    "zone": "nord",
                    "pollutant": "no2",
                    "value": 26.8,
                    "unit": "µg/m3",
                    "traffic_mean": 263.8,
                    "meteo": {"vent_kmh": 12},
                    "timestamp": "2026-11-02T00:00:00Z",
                }
            ),
        ),
        (
            json.dumps(
                {
                    "type": "traffic",
                    "zone": "nord",
                    "street": "rue de Clignancourt",
                    "section_id": "N1",
                    "q": 285.1,
                    "timestamp": "2026-11-02T00:00:00Z",
                }
            ),
        ),
        (
            json.dumps(
                {
                    "type": "alerte",
                    "zone": "nord",
                    "level": "CRITICAL",
                    "pollutant": "no2",
                    "value": 52.1,
                    "threshold": 40,
                    "timestamp": "2026-11-02T08:15:00Z",
                }
            ),
        ),
    ],
)

# Le schéma s'applique à la LECTURE : json_extract rend NULL quand le champ manque
for ligne in base.execute("""
    SELECT json_extract(charge, '$.type'),
           json_extract(charge, '$.zone'),
           json_extract(charge, '$.meteo.vent_kmh'),   -- présent dans la pollution seulement
           json_extract(charge, '$.section_id'),       -- présent dans le trafic seulement
           json_extract(charge, '$.level')             -- présent dans l'alerte seulement
    FROM evenements"""):
    print(ligne)

# La requête demandée : lire un champ présent dans un seul événement
print(
    base.execute("""
    SELECT json_extract(charge, '$.zone') AS zone, json_extract(charge, '$.level') AS niveau
    FROM evenements
    WHERE json_extract(charge, '$.level') IS NOT NULL""").fetchall()
)
