# TP 2 - De mes services à l'architecture décisionnelle d'UrbanHub

## 1. Inventaire des sources

| Source | Moteur | Contenu utile aux décideurs | Volume | Mise à jour |
|---|---|---|---|---|
| `thresholds` (service référentiel) | PostgreSQL 16, base `urbanhub` | clé, valeur, polluant, métrique, unité, version, actif | à mesurer (`count(*)`) | rare |
| `correlations` (service analyse) | PostgreSQL 16, base `urbanhub` | city, zone, pollution_avg, traffic_avg, correlation_value, sample_size, time_window | à mesurer | à chaque fenêtre calculée |
| Mesures de pollution | événements RabbitMQ 3.13 | city, zone, pollutant, value, unit, lat/long, timestamp | `MEASUREMENTS_PER_SECOND` | au fil de l'eau |
| Mesures de trafic | événements RabbitMQ 3.13 | city, zone, street, section_id, q (véhicules/h), timestamp | idem | au fil de l'eau |
| Résultats de validation | événements RabbitMQ 3.13 | state NORMAL/CRITICAL, aberrant, errors | idem | au fil de l'eau |
| Alertes | événements RabbitMQ 3.13 | type, level WARNING/CRITICAL, zone, valeur, seuil | à l'événement | à l'événement |


## 2. Trois questions de décision

1. Quelles zones dépassent les seuils de pollution, pour quel polluant, et à quelles heures ?
2. Le trafic est-il corrélé aux pics de pollution, par zone et par fenêtre horaire ?
3. Combien d'alertes WARNING et CRITICAL par type et par zone, et quelle part des mesures est rejetée à la validation ?

## 3. Migration vers PostgreSQL

| Source | Type | Outil pressenti |
|---|---|---|
| `thresholds`, `correlations` | **Homogène** (PostgreSQL vers PostgreSQL) | `COPY` / `pg_dump` |
| Mesures, validations, alertes (RabbitMQ) | **Hétérogène** (messages vers fichiers puis tables) | consommateur Python (file dédiée) vers S3 bronze, puis SQL |


```mermaid
flowchart TB
  CAP["Capteurs air et trafic"]

  subgraph APP["Plateforme UrbanHub - réseau urbanhub-app"]
    ING["API ingestion"]
    VAL["Service validation"]
    RMQ["RabbitMQ 3.13 : mesures, validations, alertes"]
    ASSO["Service association"]
    ANA["Service analyse"]
    DET["Service detection"]
    REF["Service referentiel"]
    NOTIF["Service notification"]
    PG[("PostgreSQL 16 urbanhub : thresholds, correlations")]
  end

  subgraph LAC["Lac S3 AWS"]
    BRZ["Bronze : JSON et CSV bruts"]
    SLV["Argent : données nettoyées et typées"]
  end

  DW[("PostgreSQL 16 entrepôt : schéma en étoile")]
  PBI["Power BI Desktop"]
  XLS["Excel"]
  CSU["CSU externe"]

  CAP -- "mesures JSON, HTTP" --> ING
  ING -- "mesures brutes, AMQP" --> RMQ
  RMQ -- "mesures à valider" --> VAL
  VAL -- "validées ou rejetées, AMQP" --> RMQ
  RMQ -- "mesures validées" --> ASSO
  ASSO -- "agrégats par zone et fenêtre" --> ANA
  ANA -- "corrélations, SQL" --> PG
  REF -- "seuils, SQL" --> PG
  DET -- "seuils, HTTP" --> REF
  RMQ -- "mesures validées" --> DET
  DET -- "alertes, AMQP" --> RMQ
  RMQ -- "alertes" --> NOTIF
  NOTIF -- "alertes, HTTPS" --> CSU

  RMQ -- "copie des événements, au fil de l'eau, consommateur Python" --> BRZ
  PG -- "tables, quotidien, COPY CSV" --> BRZ
  BRZ -- "nettoyage et typage, quotidien, Python" --> SLV
  SLV -- "faits et dimensions, quotidien, SQL" --> DW
  DW -- "lecture seule, rôle analyste, import" --> PBI
  DW -- "lecture seule, rôle analyste, Power Query" --> XLS

  Q1(["Qualité : validation à l'entrée, contrôles de schéma bronze vers argent, tests de non-nullité et d'unicité sur l'entrepôt"])
  S1(["Sécurité : réseaux internal, rôle analyste en lecture seule, secrets dans .env, accès S3 limité au bucket et chiffré"])
  VAL -.-> Q1
  SLV -.-> Q1
  DW -.-> S1
  BRZ -.-> S1
```

## 5. Qualité et sécurité

- **Qualité** : validation à l'entrée (service validation, état NORMAL/CRITICAL), contrôles de schéma entre bronze et argent, tests de non-nullité et d'unicité sur l'entrepôt.
- **Sécurité** : réseaux Docker `internal` pour les services et les bases, rôle `analyste` en lecture seule, secrets dans un `.env` ignoré par Git, accès S3 limité au bucket et chiffré.

## 6. Pourquoi cette architecture

1. L'organisation est **centrée sur les données** : une seule base `urbanhub` partagée (seuils et corrélations), sans base par service.
2. Elle est complétée par de l'**événementiel** : RabbitMQ porte toutes les mesures, validations et alertes, et n'en garde aucune trace.
3. Ce qu'imposent mes services : ces événements disparaissent à la consommation, donc il faut les copier en bronze S3 pour conserver un historique.
4. Le lac garde le brut rejouable, l'argent nettoie, l'entrepôt modélise (faits : pollution, trafic, alerte, corrélation ; dimensions : zone, polluant, section, seuil, temps) pour répondre aux trois questions.
5. L'entrepôt est un PostgreSQL séparé : même moteur que la source (migration homogène simple) et lecture seule pour Power BI et Excel.