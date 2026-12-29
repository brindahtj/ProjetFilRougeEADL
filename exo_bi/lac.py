import os
from pathlib import Path

import duckdb
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")
LAC = os.environ.get("LAC", "s3://brinda1")  # ou LAC=./lac pour tester en local

aws_access_id = os.getenv("AWS_ACCESS_ID_KEY")
aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
aws_session_key = os.getenv("AWS_SESSION_TOKEN")
aws_default_region = os.getenv("AWS_DEFAULT_REGION")
base = duckdb.connect()
if LAC.startswith("s3://"):
    base.execute("INSTALL aws; LOAD aws; INSTALL httpfs; LOAD httpfs;")
    base.execute(
        "CREATE SECRET lac (TYPE s3, PROVIDER credential_chain, REGION 'us-east-1')"
    )
else:
    os.makedirs(f"{LAC}/bronze", exist_ok=True)
    os.makedirs(f"{LAC}/argent", exist_ok=True)

COLS = [
    "type",
    "city",
    "zone",
    "street",
    "section_id",
    "pollutant",
    "q",
    "value",
    "unit",
    "traffic_mean",
    "latitude",
    "longitude",
    "timestamp",
]
cols = ", ".join(f"'{c}': 'VARCHAR'" for c in COLS)

# BRONZE : brut, tout en texte, rangé par jour
base.execute(f"""
    COPY (SELECT *, left(timestamp, 10) AS jour
          FROM read_json('data/mesures_brutes.jsonl', format='newline_delimited',
                         columns={{{cols}}}))
    TO '{LAC}/bronze/mesures' (FORMAT parquet, PARTITION_BY (jour), OVERWRITE_OR_IGNORE)""")

# ARGENT : typage, motifs de rejet, Parquet propre
base.execute(f"""
    CREATE TEMP TABLE m AS
    WITH t AS (
      SELECT type, city, zone, street, section_id, pollutant, unit,
             TRY_CAST(q AS DOUBLE) AS q, TRY_CAST(value AS DOUBLE) AS value,
             TRY_CAST(traffic_mean AS DOUBLE) AS traffic_mean,
             TRY_CAST(latitude AS DOUBLE) AS latitude, TRY_CAST(longitude AS DOUBLE) AS longitude,
             TRY_CAST(timestamp AS TIMESTAMP) AS horodatage, CAST(jour AS VARCHAR) AS jour,
             row_number() OVER (PARTITION BY type, zone, pollutant, section_id, timestamp
                                ORDER BY timestamp) AS rang
      FROM read_parquet('{LAC}/bronze/mesures/*/*.parquet', hive_partitioning = true))
    SELECT *, CASE
        WHEN horodatage IS NULL THEN 'horodatage invalide'
        WHEN type='pollution' AND value IS NULL THEN 'valeur manquante'
        WHEN type='pollution' AND value < 0 THEN 'valeur négative'
        WHEN type='pollution' AND pollutant NOT IN ('no2','pm10','pm25') THEN 'polluant inconnu'
        WHEN type='traffic' AND (q IS NULL OR q < 0) THEN 'trafic invalide'
        WHEN rang > 1 THEN 'doublon'
      END AS motif
    FROM t""")

base.execute(f"""COPY (SELECT * EXCLUDE (rang, motif) FROM m WHERE motif IS NULL)
    TO '{LAC}/argent/mesures' (FORMAT parquet, PARTITION_BY (jour), OVERWRITE_OR_IGNORE)""")
base.execute(f"""COPY (SELECT * EXCLUDE (rang) FROM m WHERE motif IS NOT NULL)
    TO '{LAC}/argent/rejets' (FORMAT parquet, PARTITION_BY (jour), OVERWRITE_OR_IGNORE)""")

print(
    base.sql(
        "SELECT type, COALESCE(motif,'OK') AS statut, count(*) FROM m GROUP BY ALL ORDER BY 1,2"
    ).fetchall()
)
