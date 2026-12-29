#!/usr/bin/env python3
"""Nettoie les mesures UrbanHub et prépare les lignes au grain zone/date/polluant.

Entrée : data/mesures_brutes.jsonl (produit par generer_mesures.py)
Sorties :
  data/mesures_nettoyees.csv
  data/rejets.jsonl

Le trafic est calculé comme la moyenne des valeurs q valides des sections
d'une même zone au même horodatage, puis associé à chaque mesure de pollution.
"""

import csv
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

INPUT = Path("data/mesures_brutes.jsonl")
OUTPUT = Path("data/mesures_nettoyees.csv")
REJECTS = Path("data/rejets.jsonl")

# Contrôles de qualité adaptés aux valeurs simulées du générateur.
TRAFFIC_MIN, TRAFFIC_MAX = 0, 10_000
POLLUTION_MIN, POLLUTION_MAX = 0, 1_000

POLLUTANTS = {
    "no2": {"unit": "µg/m3", "warning": 40, "critical": 90},
    "pm10": {"unit": "µg/m3", "warning": 45, "critical": 90},
    "pm25": {"unit": "µg/m3", "warning": 22, "critical": 50},
}


def parse_timestamp(value):
    """Convertit le timestamp ISO 8601 en datetime UTC."""
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def reject(rejections, row, reason):
    rejections.append({"ligne": row, "motif": reason})


def main():
    if not INPUT.exists():
        raise FileNotFoundError(
            f"{INPUT} introuvable. Lancez d'abord : python generer_mesures.py"
        )

    traffic_values = defaultdict(list)
    pollution_rows = []
    rejections = []

    with INPUT.open(encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                key = (row["city"], row["zone"], row["timestamp"])

                if row.get("type") == "traffic":
                    q = row.get("q")
                    if q is None:
                        reject(rejections, line_number, "trafic manquant")
                    elif not TRAFFIC_MIN <= float(q) <= TRAFFIC_MAX:
                        reject(rejections, line_number, "trafic aberrant hors plage")
                    else:
                        traffic_values[key].append(float(q))

                elif row.get("type") == "pollution":
                    value = row.get("value")
                    if value is None:
                        reject(rejections, line_number, "concentration manquante")
                    elif not POLLUTION_MIN <= float(value) <= POLLUTION_MAX:
                        reject(
                            rejections,
                            line_number,
                            "concentration aberrante hors plage",
                        )
                    elif row.get("pollutant") not in POLLUTANTS:
                        reject(rejections, line_number, "polluant inconnu")
                    else:
                        pollution_rows.append((line_number, row))
                else:
                    reject(rejections, line_number, "type de mesure inconnu")
            except (json.JSONDecodeError, KeyError, TypeError, ValueError) as exc:
                reject(rejections, line_number, f"ligne invalide : {exc}")

    fields = [
        "city",
        "zone",
        "latitude",
        "longitude",
        "timestamp",
        "pollutant",
        "unit",
        "concentration",
        "traffic_mean",
        "somme_concentration",
        "nb_mesures",
        "valeur_max",
        "seuil_warning",
        "seuil_critical",
    ]

    rows_written = 0
    with OUTPUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()

        for line_number, row in pollution_rows:
            key = (row["city"], row["zone"], row["timestamp"])
            q_values = traffic_values.get(key, [])
            traffic_mean = sum(q_values) / len(q_values) if q_values else None
            pollutant = row["pollutant"]
            p = POLLUTANTS[pollutant]
            concentration = float(row["value"])

            writer.writerow(
                {
                    "city": row["city"],
                    "zone": row["zone"],
                    "latitude": row.get("latitude"),
                    "longitude": row.get("longitude"),
                    "timestamp": parse_timestamp(row["timestamp"]).isoformat(),
                    "pollutant": pollutant,
                    "unit": row.get("unit", p["unit"]),
                    "concentration": concentration,
                    "traffic_mean": round(traffic_mean, 2)
                    if traffic_mean is not None
                    else "",
                    # Au grain choisi, une mesure de pollution correspond à une ligne.
                    "somme_concentration": concentration,
                    "nb_mesures": 1,
                    "valeur_max": concentration,
                    "seuil_warning": p["warning"],
                    "seuil_critical": p["critical"],
                }
            )
            rows_written += 1

    with REJECTS.open("w", encoding="utf-8") as f:
        for item in rejections:
            f.write(json.dumps(item, ensure_ascii=False) + "\n")

    print(f"{rows_written} lignes préparées dans {OUTPUT}")
    print(f"{len(rejections)} rejets enregistrés dans {REJECTS}")
    print("Les lignes sans trafic associé sont conservées avec traffic_mean vide.")


if __name__ == "__main__":
    main()
