# TP1-BI

## Etape 1 
Pour avoir les dbase de données postgres , j'ai d'abord fait cette commande :
`docker exec -it urbanhub_postgres_dw psql -U $DW_USER -d entrepot`
![img.png](img.png)
 ensuite j'ai créé une database `entrepot` avec un rôle analyste et crée un table de test pour être sur que l'analyste ne peut que lire mais pas écrire.
CREATE DATABASE entrepot;
\c entrepot

CREATE ROLE analyste LOGIN PASSWORD 'mot_de_passe_analyste';
GRANT CONNECT ON DATABASE entrepot TO analyste;
GRANT USAGE ON SCHEMA public TO analyste;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO analyste;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO analyste;

-- table de test 
CREATE TABLE test_entrepot (id serial PRIMARY KEY, libelle text, valeur numeric);
INSERT INTO test_entrepot (libelle, valeur) VALUES ('a', 1), ('b', 2);
GRANT SELECT ON test_entrepot TO analyste;
docker exec -it urbanhub_postgres_dw psql -U analyste -d entrepot \
  -c "select * from test_entrepot;" \
  -c "insert into test_entrepot (libelle) values ('x');"


![img_2.png](img_2.png)

J'ai créé un compartiment aws s3 pour stocker les données de l'entrepot de données. J'ai utilisé la commande suivante :

![img_4.png](img_4.png)

J'ai ensuite fait la configuration de Power b desktop pour se connecter à la base de données postgres:
Dans Power BI : Obtenir les données > Base de données PostgreSQL.
Serveur : 127.0.0.1:5439.
Base : entrepot, identifiants : analyste, et mot de passe : mot_de_passe_analyste.

![img_3.png](img_3.png)


