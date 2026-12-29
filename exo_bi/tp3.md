# TP3 – Modélisation et alimentation de l’entrepôt de données

## 1. Objectif du TP

L’objectif de ce TP est de concevoir et de mettre en place un entrepôt de données décisionnel pour le projet UrbanHub.

Cet entrepôt doit permettre d’analyser les mesures de pollution en fonction des zones géographiques, du temps et du trafic routier.

La problématique principale est la suivante :

**Existe-t-il une relation entre le trafic routier et le niveau de pollution dans les différentes zones de la ville ?**

Pour répondre à cette question, nous avons choisi de construire un modèle en étoile avec une table de faits consacrée à la pollution et plusieurs dimensions descriptives.

## 2. Questions décisionnelles

L’entrepôt doit permettre de répondre aux questions suivantes :

1. Quelle est la concentration moyenne des polluants dans chaque zone de la ville ?
2. Comment évolue la pollution au cours du temps selon les différents polluants ?
3. Existe-t-il une relation entre le trafic routier moyen et les concentrations de pollution ?

Ces questions permettent d'étudier les différences géographiques, les évolutions temporelles et le lien potentiel entre circulation et pollution.

## 3. Modélisation dimensionnelle

### 3.1. Choix du modèle

Nous avons retenu un **schéma en étoile**.

Il est composé de :

- Une table de faits : `fait_pollution`.
- Une dimension temporelle : `dim_temps`.
- Une dimension géographique : `dim_zone`.
- Une dimension des polluants : `dim_polluant`.

La table de faits est au centre du modèle et contient les mesures numériques ainsi que les clés étrangères vers les dimensions.

### 3.2. Grain de la table de faits

Le grain retenu est :

**Une ligne représente une mesure agrégée pour un polluant, une zone géographique et un horodatage donné.**

La clé composée de la table de faits est donc constituée de :

- `temps_key`
- `zone_key`
- `polluant_key`

Ce grain permet d'analyser les concentrations par période, par zone et par type de polluant.

### 3.3. Description des dimensions

| Dimension | Clé primaire | Attributs principaux |
|---|---|---|
| `dim_temps` | `temps_key` | horodatage, date_jour, heure, jour_semaine, mois, annee, weekend |
| `dim_zone` | `zone_key` | code_zone, ville, latitude, longitude |
| `dim_polluant` | `polluant_key` | code_polluant, unite, seuil_warning, seuil_critical |

Les clés primaires sont des clés techniques générées automatiquement. Les codes métier sont conservés afin de pouvoir identifier les données d'origine.

### 3.4. Description de la table de faits

| Attribut | Description |
|---|---|
| `temps_key` | Référence vers la dimension temporelle |
| `zone_key` | Référence vers la dimension géographique |
| `polluant_key` | Référence vers la dimension des polluants |
| `concentration` | Concentration mesurée |
| `somme_concentration` | Somme des concentrations prises en compte |
| `nb_mesures` | Nombre de mesures prises en compte |
| `valeur_max` | Valeur maximale observée |
| `trafic_moyen` | Trafic moyen associé à la zone et à l'horodatage |

La présence de `somme_concentration` et `nb_mesures` permet de calculer une moyenne pondérée correcte lors des regroupements.

## 4. Création du schéma SQL

Le schéma suivant permet de créer les dimensions et la table de faits dans PostgreSQL.

```sql
-- Grain : une ligne par polluant, zone et horodatage.

CREATE TABLE IF NOT EXISTS dim_temps (
    temps_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    horodatage TIMESTAMP NOT NULL UNIQUE,
    date_jour DATE NOT NULL,
    heure TIME NOT NULL,
    jour_semaine VARCHAR(20),
    mois INTEGER,
    annee INTEGER,
    weekend BOOLEAN
);

CREATE TABLE IF NOT EXISTS dim_zone (
    zone_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_zone VARCHAR(50) NOT NULL UNIQUE,
    ville VARCHAR(100),
    latitude NUMERIC(10, 6),
    longitude NUMERIC(10, 6)
);

CREATE TABLE IF NOT EXISTS dim_polluant (
    polluant_key BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code_polluant VARCHAR(20) NOT NULL UNIQUE,
    unite VARCHAR(20),
    seuil_warning NUMERIC(10, 2),
    seuil_critical NUMERIC(10, 2)
);

CREATE TABLE IF NOT EXISTS fait_pollution (
    temps_key BIGINT NOT NULL,
    zone_key BIGINT NOT NULL,
    polluant_key BIGINT NOT NULL,

    concentration NUMERIC(12, 3),
    somme_concentration NUMERIC(14, 3),
    nb_mesures INTEGER NOT NULL DEFAULT 0,
    valeur_max NUMERIC(12, 3),
    trafic_moyen NUMERIC(12, 3),

    PRIMARY KEY (temps_key, zone_key, polluant_key),

    FOREIGN KEY (temps_key)
        REFERENCES dim_temps(temps_key),

    FOREIGN KEY (zone_key)
        REFERENCES dim_zone(zone_key),

    FOREIGN KEY (polluant_key)
        REFERENCES dim_polluant(polluant_key),

    CHECK (nb_mesures >= 0)
);
```

Les clés étrangères garantissent la cohérence entre les mesures et les dimensions.

## 5. Génération et préparation des données

### 5.1. Génération des mesures

Le script `generer_mesures.py` permet de produire des données simulées pour UrbanHub.

Les données générées couvrent :

- Une période de sept jours à partir du 2 novembre 2026.
- Cinq zones : nord, sud, est, ouest et centre.
- Trois polluants : NO2, PM10 et PM2.5.
- Deux sections de circulation par zone.
- Des mesures à intervalles de quinze minutes.

Le générateur produit notamment les fichiers suivants :

| Fichier | Description |
|---|---|
| `data/mesures_brutes.jsonl` | Mesures brutes de pollution et de trafic |
| `alertes.jsonl` | Alertes associées aux données |
| `seuils.json` | Seuils utilisés pour les polluants |

Les données sont simulées afin de pouvoir tester le fonctionnement de l'entrepôt sans dépendre de capteurs réels.

### 5.2. Transformation et nettoyage

Le script `transformer.py` permet de préparer les données avant leur chargement.

Les principales opérations sont :

1. Lecture des mesures JSONL.
2. Vérification des valeurs manquantes.
3. Détection des valeurs aberrantes.
4. Élimination des mesures invalides.
5. Calcul du trafic moyen par zone et par horodatage.
6. Association du trafic moyen aux mesures de pollution.
7. Export des données nettoyées au format CSV.

Le fichier produit est :

`data/mesures_nettoyees.csv`

Les données rejetées sont conservées dans :

`data/rejets.jsonl`

Cette séparation permet de distinguer les données exploitables des données qui nécessitent une vérification.

### 5.3. Chargement dans PostgreSQL

Le script `charger.py` permet d'insérer les données préparées dans l'entrepôt.

Il réalise les opérations suivantes :

- Insertion des dates dans `dim_temps`.
- Insertion des zones dans `dim_zone`.
- Insertion des polluants dans `dim_polluant`.
- Récupération des clés techniques.
- Insertion des mesures dans `fait_pollution`.

Le chargement utilise les clés des dimensions pour relier correctement les mesures.

Les commandes d'exécution sont :

```bash
pip install -r requirements.txt

python generer_mesures.py

python transformer.py

python charger.py
```
![img_6.png](img_6.png)
Avant le chargement, le schéma SQL doit être exécuté dans la base `entrepot`.

Exemple avec le conteneur PostgreSQL source utilisé dans notre configuration :

```bash
docker exec -i urbanhub_postgres_dw \
psql -U dw_user -d entrepot < schema.sql
```

Le script de chargement doit utiliser les identifiants d'un utilisateur autorisé à écrire dans l'entrepôt.

## 6. Requêtes analytiques SQL

### 6.1. Concentration moyenne par zone et par polluant

Cette requête permet de comparer les niveaux moyens de pollution entre les zones.

```sql
SELECT
    z.code_zone,
    p.code_polluant,
    ROUND(
        SUM(f.somme_concentration)
        / NULLIF(SUM(f.nb_mesures), 0),
        2
    ) AS concentration_moyenne
FROM fait_pollution f
JOIN dim_zone z
    ON f.zone_key = z.zone_key
JOIN dim_polluant p
    ON f.polluant_key = p.polluant_key
GROUP BY
    z.code_zone,
    p.code_polluant
ORDER BY
    z.code_zone,
    p.code_polluant;
```

Cette requête utilise une moyenne pondérée calculée à partir de la somme des concentrations et du nombre de mesures.


## 7. Conclusion du TP3

Ce TP nous a permis de concevoir un entrepôt de données décisionnel pour UrbanHub.

Le modèle en étoile repose sur une table de faits dédiée à la pollution et trois dimensions permettant d'analyser les mesures selon le temps, les zones et les polluants.

La chaîne de traitement comprend la génération des données, leur nettoyage, leur transformation et leur chargement dans PostgreSQL.

L'entrepôt constitue ainsi une base pour analyser les niveaux de pollution et étudier leur relation avec le trafic routier.

---
