-- UrbanHub : entrepôt décisionnel
-- Grain de fait : une ligne par zone, horodatage et polluant.
-- Le trafic moyen est une mesure descriptive associée à la ligne de pollution ;
-- il ne constitue pas une deuxième table de faits.

CREATE TABLE IF NOT EXISTS dim_temps (
    temps_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    horodatage TIMESTAMPTZ NOT NULL UNIQUE,
    date_jour DATE NOT NULL,
    heure TIME NOT NULL,
    jour_semaine SMALLINT NOT NULL,
    mois SMALLINT NOT NULL,
    annee SMALLINT NOT NULL,
    weekend BOOLEAN NOT NULL
);

CREATE TABLE IF NOT EXISTS dim_zone (
    zone_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_zone TEXT NOT NULL UNIQUE,
    ville TEXT NOT NULL,
    latitude NUMERIC(9,6),
    longitude NUMERIC(9,6)
);

CREATE TABLE IF NOT EXISTS dim_polluant (
    polluant_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_polluant TEXT NOT NULL UNIQUE,
    unite TEXT NOT NULL,
    seuil_warning NUMERIC(10,2),
    seuil_critical NUMERIC(10,2)
);

CREATE TABLE IF NOT EXISTS fait_pollution (
    temps_key BIGINT NOT NULL REFERENCES dim_temps(temps_key),
    zone_key BIGINT NOT NULL REFERENCES dim_zone(zone_key),
    polluant_key BIGINT NOT NULL REFERENCES dim_polluant(polluant_key),
    concentration NUMERIC(10,2) NOT NULL CHECK (concentration >= 0),
    somme_concentration NUMERIC(12,2) NOT NULL,
    nb_mesures INTEGER NOT NULL CHECK (nb_mesures > 0),
    valeur_max NUMERIC(10,2) NOT NULL,
    trafic_moyen NUMERIC(12,2),
    PRIMARY KEY (temps_key, zone_key, polluant_key)
);

CREATE INDEX IF NOT EXISTS idx_fait_pollution_temps ON fait_pollution(temps_key);
CREATE INDEX IF NOT EXISTS idx_fait_pollution_zone ON fait_pollution(zone_key);
CREATE INDEX IF NOT EXISTS idx_fait_pollution_polluant ON fait_pollution(polluant_key);
