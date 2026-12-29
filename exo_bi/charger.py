#!/usr/bin/env python3
"""Charge data/mesures_nettoyees.csv dans PostgreSQL entrepot.

Dépendance : pip install "psycopg2-binary"
Par défaut, connexion à la base entrepot créée sur le serveur PostgreSQL UrbanHub
(port 5438 dans le docker-compose fourni). Le compte de chargement doit avoir
les droits INSERT/UPDATE ; n'utilisez pas le compte analyste en lecture seule.
"""

import csv
import os
from datetime import date, time
from decimal import Decimal
from pathlib import Path

import psycopg2
from dotenv import load_dotenv
from psycopg2.extras import execute_values

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
INPUT = Path("data/mesures_nettoyees.csv")

DB = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5439")),
    "dbname": os.getenv("POSTGRES_DB", "entrepot"),
    "user": os.getenv("DW_USER", "dw_user"),
    "password": os.getenv("DW_PASSWORD", ""),
}


def main():
    if not INPUT.exists():
        raise FileNotFoundError(
            f"{INPUT} introuvable. Lancez d'abord : python transformer.py"
        )

    with INPUT.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        print("Aucune ligne à charger.")
        return

    conn = psycopg2.connect(**DB)
    try:
        with conn:
            with conn.cursor() as cur:
                # Dimensions d'abord : insertion idempotente, puis récupération des clés.
                for r in rows:
                    cur.execute(
                        """
                        INSERT INTO dim_temps
                            (horodatage, date_jour, heure, jour_semaine, mois, annee, weekend)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (horodatage) DO NOTHING
                    """,
                        (
                            r["timestamp"],
                            date.fromisoformat(r["timestamp"][:10]),
                            time.fromisoformat(r["timestamp"][11:19]),
                            date.fromisoformat(r["timestamp"][:10]).isoweekday(),
                            int(r["timestamp"][5:7]),
                            int(r["timestamp"][:4]),
                            date.fromisoformat(r["timestamp"][:10]).weekday() >= 5,
                        ),
                    )

                    cur.execute(
                        """
                        INSERT INTO dim_zone (code_zone, ville, latitude, longitude)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (code_zone) DO UPDATE SET
                            ville = EXCLUDED.ville,
                            latitude = EXCLUDED.latitude,
                            longitude = EXCLUDED.longitude
                    """,
                        (
                            r["zone"],
                            r["city"],
                            r["latitude"] or None,
                            r["longitude"] or None,
                        ),
                    )

                    cur.execute(
                        """
                        INSERT INTO dim_polluant
                            (code_polluant, unite, seuil_warning, seuil_critical)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (code_polluant) DO UPDATE SET
                            unite = EXCLUDED.unite,
                            seuil_warning = EXCLUDED.seuil_warning,
                            seuil_critical = EXCLUDED.seuil_critical
                    """,
                        (
                            r["pollutant"],
                            r["unit"],
                            r["seuil_warning"],
                            r["seuil_critical"],
                        ),
                    )

                fact_values = []
                for r in rows:
                    cur.execute(
                        "SELECT temps_key FROM dim_temps WHERE horodatage = %s",
                        (r["timestamp"],),
                    )
                    temps_key = cur.fetchone()[0]
                    cur.execute(
                        "SELECT zone_key FROM dim_zone WHERE code_zone = %s",
                        (r["zone"],),
                    )
                    zone_key = cur.fetchone()[0]
                    cur.execute(
                        "SELECT polluant_key FROM dim_polluant WHERE code_polluant = %s",
                        (r["pollutant"],),
                    )
                    polluant_key = cur.fetchone()[0]

                    fact_values.append(
                        (
                            temps_key,
                            zone_key,
                            polluant_key,
                            Decimal(r["concentration"]),
                            Decimal(r["somme_concentration"]),
                            int(r["nb_mesures"]),
                            Decimal(r["valeur_max"]),
                            Decimal(r["traffic_mean"]) if r["traffic_mean"] else None,
                        )
                    )

                execute_values(
                    cur,
                    """
                    INSERT INTO fait_pollution
                        (temps_key, zone_key, polluant_key, concentration,
                         somme_concentration, nb_mesures, valeur_max, trafic_moyen)
                    VALUES %s
                    ON CONFLICT (temps_key, zone_key, polluant_key) DO UPDATE SET
                        concentration = EXCLUDED.concentration,
                        somme_concentration = EXCLUDED.somme_concentration,
                        nb_mesures = EXCLUDED.nb_mesures,
                        valeur_max = EXCLUDED.valeur_max,
                        trafic_moyen = EXCLUDED.trafic_moyen
                """,
                    fact_values,
                )

                cur.execute("SELECT COUNT(*) FROM fait_pollution")
                total = cur.fetchone()[0]
        print(
            f"Chargement terminé : {len(rows)} lignes traitées ; {total} lignes dans fait_pollution."
        )
    finally:
        conn.close()


if __name__ == "__main__":
    main()
