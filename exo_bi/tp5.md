
# TP5

## Objectif du TP
1.
## 1. Estimation du volume

Hypothèse retenue : 1 capteur par zone et par polluant, 2 sections de trafic par zone.

| Source | Calcul par jour | Calcul sur 7 jours |
|---|---|---|
| Pollution | 5 zones × 3 polluants × (86 400 ÷ 900) = 5 × 3 × 96 = 1 440 | 1 440 × 7 = 10 080 |
| Trafic | 5 zones × 2 sections × (86 400 ÷ 1 800) = 5 × 2 × 48 = 480 | 480 × 7 = 3 360 |
| **Total** | **1 920** (soit 80 par heure) | **13 440** |

Après nettoyage, le CSV de pollution compte 9 905 lignes pour 871 ko, soit 871 000 ÷ 9 905 ≈ 88 octets par ligne. Il y a donc 10 080 − 9 905 = 175 lignes écartées (≈ 1,7 %). Le trafic est intégré dans la colonne `traffic_mean`.

Extrapolation à l'échelle d'une ville : 1 000 capteurs × 1 relevé par minute = 1 000 × 1 440 = 1,44 million de relevés par jour, soit environ 525 millions par an.

2.

## Relationnel (PostgreSQL) contre NoSQL document (MongoDB)

| Critère | Relationnel (PostgreSQL) | NoSQL document (MongoDB) | Pour UrbanHub |
|---|---|---|---|
| **Forme des données** | Idéal pour du structuré : `thresholds`, `correlations`, dimensions de l'entrepôt. JSON possible avec `jsonb`, mais moins naturel. | Idéal pour du semi-structuré : les événements pollution, trafic et alerte n'ont pas les mêmes champs (`meteo`, `section_id`, `level`). | Les deux : relationnel pour le référentiel, document pour les événements bruts. |
| **Volume et croissance** | Largement suffisant à 16 800 lignes. Au-delà de quelques centaines de millions de lignes, un seul serveur devient limitant. | Se répartit sur plusieurs machines (sharding), inutile à notre volume actuel. | Aucun des deux n'est contraint aujourd'hui. À l'échelle d'une ville (≈ 1,4 M relevés/jour), la question se poserait. |
| **Rythme d'écriture** | Bon pour quelques écritures. Des milliers par seconde demandent un réglage (lots, index limités). | Écritures rapides, sans schéma à valider ni jointure. | Le simulateur écrit ~100 mesures par heure : ce n'est pas un critère décisif. |
| **Type de requêtes** | Très fort en agrégations et jointures (moyenne par zone, corrélation trafic/pollution), ce que demande Power BI. | Excellent pour lire un document entier. Jointures et agrégations plus lourdes. | Le tableau de bord agrège et joint : avantage au relationnel. |
| **Cohérence** | ACID complet : transactions et contraintes (clés étrangères, `CHECK`). | Cohérence plus souple à l'échelle. Transactions multi-documents possibles mais coûteuses. | Les seuils d'alerte exigent de la cohérence (relationnel). Une mesure légèrement périmée reste acceptable. |
| **Compétences et coût** | SQL connu de l'équipe, outil gratuit, déjà déployé. | Nouveau langage de requête, un système de plus à exploiter. | Avantage au relationnel : un outil connu avant un outil à la mode. |
| **Conformité** | Contrôle fin des accès (rôle `analyste` en lecture seule), hébergement maîtrisé. | Droits possibles mais à configurer. Mêmes exigences de localisation et de durée de conservation. | Égalité : données de capteurs sans données personnelles. Chiffrement et rétention à documenter. |

**Critère décisif :** le type de requêtes (agrégations, jointures) et la cohérence attendue. Le relationnel est retenu pour le référentiel et l'entrepôt. Les événements bruts, de formes variables, sont stockés en JSON/Parquet dans le bronze sur S3, avec le schéma appliqué à la lecture.




Le relationnel est retenu pour le référentiel et l’entrepôt, car le type de requêtes (agrégations, jointures) et la cohérence attendue pèsent le plus.
Pour les événements bruts, la famille document est plus naturelle. Comme tu n’as pas besoin d’une base à part à ce volume, tu les stockes en JSON/Parquet dans le bronze sur S3 et tu lis le schéma à la lecture (étape 5).
Le coût d’un système de plus à exploiter n’est pas justifié tant que le volume reste faible.
3/4.
après avoir fait la commande `python lac.py`
j'ai bien les dossier bronze et argent dans le lac s3 s3://brinda1
![img_10.png](img_10.png)
5.
après avoir créé documents.py et fait la commande `python documents.py` 
J'ai bien ce que on pense , donc le résultat de la requete suivante 
```
print(base.execute("""
    SELECT json_extract(charge, '$.zone') AS zone, json_extract(charge, '$.level') AS niveau
    FROM evenements
    WHERE json_extract(charge, '$.level') IS NOT NULL""").fetchall())
```

affiche des None (NULL) là où le champ n’existe pas.

![img_11.png](img_11.png)

- les trois événements n’ont pas la même forme, et la base les accepte tous ;
- la lecture ne plante pas quand un champ manque (NULL) ;
- c’est à la lecture que l’on interprète l’absence, contrairement à une table relationnelle où le schéma est imposé à l’écriture

## Recommandation de stockage par couche

| Couche | Stockage recommandé | Pourquoi | Ce qui ferait changer d'avis |
|---|---|---|---|
| **Référentiel** (`thresholds`, capteurs, zones) | PostgreSQL | Peu de lignes, des clés, des contraintes, besoin d'ACID : les seuils pilotent les alertes. | Un besoin de lecture à très faible latence (< 1 ms) pour la détection : ajout d'un cache en mémoire (type Redis) devant PostgreSQL. |
| **Bronze** (mesures et événements bruts) | Fichiers Parquet/JSON sur S3, rangés par jour (`jour=AAAA-MM-JJ`) | Brut rejouable, très bon marché, schéma lu à la lecture, formes d'événements variables. | Un besoin de requêtes temps réel sur le brut : passage à une base de documents ou à un journal d'événements (type Kafka). |
| **Argent** (données typées, rejets avec motif) | Fichiers Parquet sur S3, rangés par jour | Colonnaire et compressé, lisible par DuckDB, Athena ou Spark, lecture partielle par partition. | Des mises à jour fréquentes de lignes existantes : format de table (Delta Lake ou Iceberg), car un objet S3 se remplace entièrement. |
| **Entrepôt** (étoile `fait_pollution` + dimensions) | PostgreSQL | Jointures et agrégations pour Power BI, modèle en étoile, rôle `analyste` en lecture seule. | Un volume au-delà de quelques centaines de millions de lignes (≈ 1 000 capteurs à 1 relevé/min = 1,44 M lignes/jour, soit ≈ 500 M par an) : entrepôt colonnaire (Redshift, BigQuery) ou fichiers colonnaires. |

**Volume actuel :** 13 400 relevés par semaine (≈ 1,5 Mo), donc PostgreSQL suffirait seul. Le lac est justifié par le brut rejouable, les événements JSON et la croissance prévue, et non par le volume d'aujourd'hui.
