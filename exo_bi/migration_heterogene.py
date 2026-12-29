import os
from pathlib import Path

import duckdb
import psycopg
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

LAC = os.environ.get("LAC", "./lac")
d = duckdb.connect()
aws_access_id = os.getenv("AWS_ACCESS_ID_KEY")
aws_secret_access_key = os.getenv("AWS_SECRET_ACCESS_KEY")
aws_session_key = os.getenv("AWS_SESSION_TOKEN")
aws_default_region = os.getenv("AWS_DEFAULT_REGION")
base = duckdb.connect()
lignes = d.sql(f"""
  SELECT md5(concat_ws('|', type, zone, coalesce(pollutant,''), coalesce(section_id,''), horodatage)),
         type, zone, city, pollutant, section_id, q, value, traffic_mean, unit,
         latitude, longitude, horodatage
  FROM read_parquet('{LAC}/argent/mesures/*/*.parquet', hive_partitioning = true)""").fetchall()

with psycopg.connect(os.environ["ENTREPOT_URL"]) as c:
    c.cursor().executemany(
        "INSERT INTO stg_mesure VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON CONFLICT (mesure_id) DO NOTHING",
        lignes,
    )
print(len(lignes), "lignes lues")
