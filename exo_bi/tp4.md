
# TP4 – Exploitation de l'entrepôt avec Power BI et Excel

## 1. Objectif du TP

L'objectif de ce TP est de connecter les outils de visualisation à l'entrepôt PostgreSQL créé lors du TP3.

Nous utilisons :

- Power BI pour créer des indicateurs et des visualisations interactives.
- Excel et Power Pivot pour réaliser une analyse complémentaire à partir du même modèle de données.

Le but est de faciliter l'analyse des concentrations de pollution par zone, par période et par polluant.

## 2. Connexion de Power BI à PostgreSQL

### 2.1. Paramètres de connexion

Dans Power BI Desktop :

1. Cliquer sur **Obtenir les données**.
2. Sélectionner **Base de données PostgreSQL**.
3. Renseigner les paramètres de connexion.
4. Choisir le mode Importer.
5. S'authentifier avec le compte analyste.
6. Sélectionner les tables à importer.

Paramètres correspondant à notre configuration TP1 :

| Paramètre | Valeur |
|---|---|
| Serveur | `127.0.0.1:5438` |
| Base de données | `entrepot` |
| Utilisateur | `analyste` |
| Mot de passe | Celui défini lors du TP1 |
| Mode | Importer |

**Remarque :** le port `5438` correspond à l'instance `urbanhub_postgres` dans notre configuration Docker, où la base `entrepot` a été créée lors du TP1. Si les tables ont été chargées dans l'instance `postgres_dw`, il faut utiliser le port `5439` et vérifier les identifiants associés à cette instance.

### 2.2. Tables à importer

Les quatre tables suivantes doivent être importées :

- `fait_pollution`
- `dim_temps`
- `dim_zone`
- `dim_polluant`

La table de faits contient les indicateurs numériques. Les dimensions apportent les informations nécessaires pour filtrer et regrouper les données.

## 3. Création des relations dans Power BI

Dans la vue Modèle, il faut créer les relations suivantes :

| Table de dimension | Table de faits | Cardinalité |
|---|---|---|
| `dim_temps` | `fait_pollution` | Un-à-plusieurs |
| `dim_zone` | `fait_pollution` | Un-à-plusieurs |
| `dim_polluant` | `fait_pollution` | Un-à-plusieurs |

Les relations doivent respecter les règles suivantes :

- La clé primaire de chaque dimension est reliée à la clé étrangère correspondante de la table de faits.
- La cardinalité est de type un-à-plusieurs (1:*).
- Le filtrage est à sens unique, de la dimension vers la table de faits.
- Les relations doivent être actives.

Les clés utilisées sont :

- `dim_temps[temps_key]` vers `fait_pollution[temps_key]`.
- `dim_zone[zone_key]` vers `fait_pollution[zone_key]`.
- `dim_polluant[polluant_key]` vers `fait_pollution[polluant_key]`.

Les clés techniques peuvent être masquées dans la vue Rapport afin de simplifier l'utilisation du modèle.
![img_9.png](img_9.png)

## 4. Création des mesures DAX

Les mesures DAX permettent de calculer les indicateurs utilisés dans les visualisations.
![img_8.png](img_8.png)
### 4.1. Mesure 1 – Nombre de mesures

```dax
Nombre de mesures =
SUM(fait_pollution[nb_mesures])
```

Cette mesure calcule le nombre total de mesures disponibles selon les filtres appliqués.

### 4.2. Mesure 2 – Concentration moyenne

```dax
Concentration moyenne =
DIVIDE(
    SUM(fait_pollution[somme_concentration]),
    SUM(fait_pollution[nb_mesures])
)
```

Cette mesure calcule la concentration moyenne en tenant compte du nombre de mesures.

L'utilisation de `DIVIDE` permet d'éviter une erreur en cas de division par zéro.

### 4.3. Mesure 3 – Concentration maximale

```dax
Concentration maximale =
MAX(fait_pollution[valeur_max])
```

Cette mesure retourne la valeur maximale observée dans le contexte de filtre courant.

### 4.4. Mesure supplémentaire – Moyenne du NO2

```dax
Moyenne NO2 =
CALCULATE(
    [Concentration moyenne],
    dim_polluant[code_polluant] = "no2"
)
```

Cette mesure permet de suivre uniquement les concentrations de dioxyde d'azote (NO2).

Elle constitue un indicateur complémentaire pour l'analyse de la pollution atmosphérique.


### 5.4. Filtre – Zone et polluant

Ajouter des segments :

- Un segment basé sur `dim_zone[code_zone]`.
- Un segment basé sur `dim_polluant[code_polluant]`.
- Un segment basé sur `dim_temps[date_jour]`.

Ces filtres permettent à l'utilisateur de sélectionner une zone, un polluant ou une période.

## 6. Résultats avec PostgreSQL

Pour vérifier les résultats de Power BI, nous pouvons comparer la mesure `Concentration moyenne` avec une requête SQL exécutée directement dans PostgreSQL.

Exemple pour une zone et une journée :

```sql
SELECT
    z.code_zone,
    t.date_jour,
    ROUND(
        SUM(f.somme_concentration)
        / NULLIF(SUM(f.nb_mesures), 0),
        2
    ) AS concentration_moyenne
FROM fait_pollution f
JOIN dim_zone z
    ON f.zone_key = z.zone_key
JOIN dim_temps t
    ON f.temps_key = t.temps_key
WHERE z.code_zone = 'nord'
  AND t.date_jour = DATE '2026-11-02'
GROUP BY
    z.code_zone,
    t.date_jour;
```
![img_7.png](img_7.png)
Voici le résultat de la requête SQL correspondant à la zone `nord` et à la date `2026-11-02`. La valeur obtenue doit correspondre à celle affichée dans Power BI pour la même zone et la même date.
![img_5.png](img_5.png)



Je n'ai réussi à lier power bi à excel via power pivot donc je ne vais pas faire cette façon qui est d'ailleurs optionnelle.
## 7. Conclusion du TP4

Ce TP nous a permis d'exploiter l'entrepôt de données UrbanHub avec Power BI et Excel.

Les données de PostgreSQL ont été importées dans Power BI, puis organisées selon un modèle en étoile grâce aux relations entre les dimensions et la table de faits.

Quatre mesures DAX ont été créées afin de calculer le nombre de mesures, la concentration moyenne, la concentration maximale et la moyenne du NO2.



