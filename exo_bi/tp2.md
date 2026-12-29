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

Service	Technologie / source	Utilité décisionnelle
Simulator	Python	Génération des mesures de trafic et pollution
Ingestion	RabbitMQ	Réception et acheminement des mesures
Validation	RabbitMQ	Validation des mesures
Referential	PostgreSQL	Référentiels et seuils
Analyse	PostgreSQL	Données exploitées pour les analyses
Detection	RabbitMQ / Referential	Détection des dépassements de seuil
Notification	RabbitMQ	Notifications et alertes
Association	RabbitMQ	Traitement des événements

Architecture de stockage :
- Base source : urbanhub.
- Moteur source : PostgreSQL 16.
- Base cible : entrepot.
- Moteur cible : PostgreSQL 16.
- Migration : homogène, car le moteur reste PostgreSQL.
- Outil de migration envisagé : Python avec psycopg2 ou psycopg.
## 2. Trois questions de décision

#### Question 1 — Corrélation
Existe-t-il une corrélation entre le volume de trafic routier et la concentration de polluants (NO2, PM10 et PM2.5) dans les différentes zones de Paris ?
#### Question 2 — Analyse temporelle
Quelles sont les zones et les périodes horaires qui enregistrent les concentrations de pollution les plus élevées, notamment pendant les heures de pointe ?
#### Question 3 — Identification des zones à risque
Quelles zones dépassent les seuils d'alerte de pollution et ces dépassements sont-ils associés à un trafic routier important ?

## 3. Migration vers PostgreSQL
Notre architecture utilise PostgreSQL comme système de gestion de bases de données pour les services UrbanHub. 
Les données sont centralisées dans une base source commune appelée urbanhub. 
Nous créons une base décisionnelle distincte appelée entrepot, également sous PostgreSQL 16.
La migration est donc homogène, puisque le moteur de stockage reste identique. 
Les données utiles sont extraites de la base source, transformées afin de respecter le modèle dimensionnel, puis chargées dans l'entrepôt. 
Cette architecture permet de séparer les opérations applicatives des analyses décisionnelles.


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

Notre architecture est orientée données, car elle centralise les informations utiles aux analyses décisionnelles dans un entrepôt dédié. Les services UrbanHub conservent leur rôle opérationnel et continuent de produire et traiter les mesures. La migration est homogène puisque les bases source et cible utilisent PostgreSQL. Le Data Lake S3 permet de conserver les données brutes et les données transformées. Enfin, l'entrepôt PostgreSQL fournit un modèle structuré et optimisé pour Power BI et Excel, afin d'étudier la relation entre trafic et pollution.