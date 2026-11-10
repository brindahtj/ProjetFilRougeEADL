# Exercice B · Durcissement et réponse à incident

**Module** : BC04-FM04 · Stratégies de sécurité Cloud (format 1 jour) · Compétence C25
**Projet** : UrbanHub Smart City IoT
**Environnement d'exécution** : AWS Academy Learner Lab (Mode C), via conteneur `aws-cli` (service Docker Compose, credentials chargés depuis `.env`)

---

## Étape 1 · Clés et rotation 

### Choix du service de gestion des clés

Pour les **données capteurs brutes** (services `ingestion` et `validation` — flux MQTT haute fréquence, avant tout traitement), le service retenu est **AWS KMS**.

**Justification** :
- Le volume et la fréquence des données capteurs rendent une gestion manuelle des clés intenable et risquée.
- KMS s'intègre nativement avec les autres services AWS déjà en jeu (S3 pour le stockage, potentiellement RDS pour le référentiel).
- Un HSM dédié (~1 500 $/mois) n'est pas justifié pour des données capteurs — réservé aux données ultra-sensibles réglementées.

### Chiffrement par enveloppe

Principe appliqué : une **clé de données** chiffre les mesures brutes ; cette clé de données est elle-même chiffrée par une **clé maîtresse** conservée dans KMS et jamais extraite en clair. Seule la clé maîtresse est vraiment protégée.

### Preuve d'exécution · Création de la clé maîtresse

```bash
docker compose run --rm aws-cli kms create-key \
  --description "urbanhub-ingestion-capteurs-bruts" \
  --key-usage ENCRYPT_DECRYPT
```

**Résultat obtenu (AWS Academy, us-east-1)** :

```json
{
    "KeyMetadata": {
        "AWSAccountId": "133137153050",
        "KeyId": "0ad09aa8-a184-4481-a6ec-168c100b2a41",
        "Arn": "arn:aws:kms:us-east-1:133137153050:key/0ad09aa8-a184-4481-a6ec-168c100b2a41",
        "CreationDate": "2026-09-14T14:12:06.608000+00:00",
        "Enabled": true,
        "Description": "urbanhub-ingestion-capteurs-bruts",
        "KeyUsage": "ENCRYPT_DECRYPT",
        "KeyState": "Enabled",
        "Origin": "AWS_KMS",
        "KeyManager": "CUSTOMER",
        "CustomerMasterKeySpec": "SYMMETRIC_DEFAULT",
        "KeySpec": "SYMMETRIC_DEFAULT",
        "EncryptionAlgorithms": ["SYMMETRIC_DEFAULT"],
        "MultiRegion": false,
      
    }
}
```

Clé créée avec succès : `KeyState = Enabled`, gérée par le client (`KeyManager = CUSTOMER`), usage chiffrement/déchiffrement symétrique.

### Alias et rotation automatique

```bash
docker compose run --rm aws-cli kms create-alias \
  --alias-name alias/urbanhub-ingestion \
  --target-key-id 0ad09aa8-a184-4481-a6ec-168c100b2a41

docker compose run --rm aws-cli kms enable-key-rotation \
  --key-id 0ad09aa8-a184-4481-a6ec-168c100b2a41
```

**Résultat** : les deux commandes se sont exécutées sans erreur (absence de sortie = comportement normal en cas de succès pour `create-alias` et `enable-key-rotation`).

**Vérification** :

```bash
docker compose run --rm aws-cli kms list-aliases --key-id 0ad09aa8-a184-4481-a6ec-168c100b2a41
docker compose run --rm aws-cli kms get-key-rotation-status --key-id 0ad09aa8-a184-4481-a6ec-168c100b2a41
```

**Résultat — alias confirmé** :
```json
{
    "Aliases": [
        {
            "AliasName": "alias/urbanhub-ingestion",
            "AliasArn": "arn:aws:kms:us-east-1:133137153050:alias/urbanhub-ingestion",
            "TargetKeyId": "0ad09aa8-a184-4481-a6ec-168c100b2a41",
            "CreationDate": "2026-09-14T14:22:37.087000+00:00",
            "LastUpdatedDate": "2026-09-14T14:22:37.087000+00:00"
        }
    ]
}
```

**Résultat — rotation confirmée** :
```json
{
    "KeyRotationEnabled": true,
    "KeyId": "arn:aws:kms:us-east-1:133137153050:key/0ad09aa8-a184-4481-a6ec-168c100b2a41",
    "RotationPeriodInDays": 365,
    "NextRotationDate": "2027-09-14T14:22:40.893000+00:00"
}
```

Rotation automatique active sur 365 jours, prochaine échéance confirmée au 14/09/2027 — conforme à la stratégie annuelle justifiée plus haut.

**Justification du choix annuel** : les données capteurs brutes ont une durée de vie utile limitée (transit vers `analyse`/`détection` puis archivage). Une rotation annuelle suffit à limiter la fenêtre d'exposition sans complexifier la gestion opérationnelle.

### Stratégie de révocation (clé compromise)

Procédure en cas de compromission suspectée — ordre strict **désactiver → rechiffrer → supprimer** :

```bash
# 1. Couper l'usage immédiatement (réversible)
aws kms disable-key --key-id 0ad09aa8-a184-4481-a6ec-168c100b2a41

# 2. Rechiffrer les données AVANT toute suppression
aws kms re-encrypt \
  --destination-key-id <nouvelle-cle> \
  --ciphertext-blob fileb://donnee-ingestion.enc

# 3. Suppression programmée, avec délai de grâce
aws kms schedule-key-deletion \
  --key-id 0ad09aa8-a184-4481-a6ec-168c100b2a41 --pending-window-in-days 7
```

**Pourquoi cet ordre est non négociable** :
- `disable-key` est réversible — si la suspicion s'avère infondée, réactivation possible sans dommage.
- Rechiffrer avant de supprimer est impératif : supprimer une clé encore utilisée rend les données déjà chiffrées définitivement illisibles.
- Le délai de grâce (7 jours, minimum AWS) est le dernier filet avant une suppression irréversible.

---

## Étape 2 · Classifier et chiffrer 
### Stratégie de classification

Classification à 3 niveaux, cohérente avec le pipeline `ingestion → validation → analyse` :

| Niveau | Type de donnée | Exemple UrbanHub | Exigence |
|---|---|---|---|
| **Public** | Agrégats déjà anonymisés, destinés au dashboard citoyen | Moyenne PM2.5 horaire par quartier | Chiffrement au repos standard |
| **Interne** | Données capteurs brutes, avant agrégation | Flux MQTT brut (capteur → ingestion) | Chiffrement au repos + en transit, accès restreint par IAM |
| **Sensible** | Données géolocalisées ou couplées à un identifiant (capteurs mobiles/véhicules) | Position d'un capteur trafic individuel | Chiffrement renforcé (clé dédiée), accès MFA, traçabilité CloudTrail |

**Justification** : la majorité des données UrbanHub (PM2.5, pH, dB) ne sont pas nominatives, donc pas de RGPD au sens strict pour ces flux. Le niveau "Sensible" anticipe les capteurs trafic/énergie qui, couplés à une géolocalisation précise ou un identifiant bâtiment, peuvent redevenir des données à caractère personnel indirect.

### Chiffrement en transit

Déjà en place dans l'architecture (cf. C4 du projet) : capteurs → ingestion via **MQTT/TLS**. Le chiffrement au repos ci-dessous complète cette protection pour le stockage.

### Chiffrement au repos — mise en œuvre

Réutilisation de la clé KMS créée à l'Étape 1 (`alias/urbanhub-ingestion`) pour chiffrer le bucket de données brutes (niveau "Interne").

```bash
# 1. Créer le bucket destiné aux données capteurs brutes
docker compose run --rm aws-cli s3api create-bucket \
  --bucket urbanhub-raw-data \
  --region us-east-1

# 2. Appliquer le chiffrement par défaut avec la clé KMS dédiée
docker compose run --rm aws-cli s3api put-bucket-encryption \
  --bucket urbanhub-raw-data \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "aws:kms",
        "KMSMasterKeyID": "alias/urbanhub-ingestion"
      }
    }]
  }'
```

**Résultat — bucket créé** :
```json
{
    "Location": "/urbanhub-raw-data",
    "BucketArn": "arn:aws:s3:::urbanhub-raw-data"
}
```

`put-bucket-encryption` n'a renvoyé aucune erreur (absence de sortie = succès, cohérent avec le comportement observé sur les commandes KMS de l'Étape 1).

**Vérification** :
```bash
docker compose run --rm aws-cli s3api get-bucket-encryption --bucket urbanhub-raw-data
```

**Résultat — chiffrement confirmé actif** :
```json
{
    "ServerSideEncryptionConfiguration": {
        "Rules": [
            {
                "ApplyServerSideEncryptionByDefault": {
                    "SSEAlgorithm": "aws:kms",
                    "KMSMasterKeyID": "alias/urbanhub-ingestion"
                },
                "BucketKeyEnabled": false,
                "BlockedEncryptionTypes": {
                    "EncryptionType": ["SSE-C"]
                }
            }
        ]
    }
}
```

Le bucket `urbanhub-raw-data` chiffre désormais tout objet déposé par défaut avec la clé maîtresse créée à l'Étape 1 — transparent pour les microservices `ingestion`/`validation`.

**Pourquoi SSE-KMS plutôt que SSE-S3** : SSE-KMS donne une traçabilité complète via CloudTrail (qui a déchiffré quoi, quand) et permet de révoquer l'accès en désactivant la clé — impossible avec SSE-S3, qui ne donne pas ce contrôle fin.

**Point d'amélioration identifié** : `BucketKeyEnabled: false` — activer le S3 Bucket Key (chapitre 2.4 du support complet) réduirait les appels KMS de ~99 % et le coût associé, sans changer le niveau de sécurité :
```bash
docker compose run --rm aws-cli s3api put-bucket-encryption \
  --bucket urbanhub-raw-data \
  --server-side-encryption-configuration '{
    "Rules": [{
      "ApplyServerSideEncryptionByDefault": {
        "SSEAlgorithm": "aws:kms",
        "KMSMasterKeyID": "alias/urbanhub-ingestion"
      },
      "BucketKeyEnabled": true
    }]
  }'
```

---

## Étape 3 · Durcir le stockage 

Ordre appliqué conformément au support (chapitre 5.2) : **bloquer le public d'abord → chiffrer (fait à l'Étape 2) → refuser le clair → versionner enfin**.

### 1. Bloquer tout accès public (niveau bucket)

```bash
docker compose run --rm aws-cli s3api put-public-access-block \
  --bucket urbanhub-raw-data \
  --public-access-block-configuration \
    BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

**Vérification** :
```bash
docker compose run --rm aws-cli s3api get-public-access-block --bucket urbanhub-raw-data
```

**Résultat confirmé** :
```json
{
    "PublicAccessBlockConfiguration": {
        "BlockPublicAcls": true,
        "IgnorePublicAcls": true,
        "BlockPublicPolicy": true,
        "RestrictPublicBuckets": true
    }
}
```

Les 4 protections sont actives — aucune exception d'accès public possible, même via une future bucket policy mal écrite.

### 2. Imposer TLS — refuser explicitement les connexions non chiffrées

```bash
docker compose run --rm aws-cli s3api put-bucket-policy \
  --bucket urbanhub-raw-data \
  --policy '{
    "Version": "2012-10-17",
    "Statement": [
      {
        "Sid": "ForceHTTPSOnly",
        "Effect": "Deny",
        "Principal": "*",
        "Action": "s3:*",
        "Resource": [
          "arn:aws:s3:::urbanhub-raw-data",
          "arn:aws:s3:::urbanhub-raw-data/*"
        ],
        "Condition": {
          "Bool": { "aws:SecureTransport": "false" }
        }
      }
    ]
  }'
```

**Vérification** :
```bash
docker compose run --rm aws-cli s3api get-bucket-policy --bucket urbanhub-raw-data
```

**Résultat confirmé** :
```json
{
    "Policy": "{\"Version\":\"2012-10-17\",\"Statement\":[{\"Sid\":\"ForceHTTPSOnly\",\"Effect\":\"Deny\",\"Principal\":\"*\",\"Action\":\"s3:*\",\"Resource\":[\"arn:aws:s3:::urbanhub-raw-data\",\"arn:aws:s3:::urbanhub-raw-data/*\"],\"Condition\":{\"Bool\":{\"aws:SecureTransport\":\"false\"}}}]}"
}
```

**Pourquoi un Deny plutôt qu'un simple "autoriser HTTPS"** : autoriser HTTPS n'empêche pas HTTP de fonctionner aussi. Seul un Deny explicite sur `aws:SecureTransport: false` ferme réellement la porte au trafic en clair — cohérent avec la règle "Deny gagne toujours" (chapitre 2.2).

### 3. Activer le versionnement

```bash
docker compose run --rm aws-cli s3api put-bucket-versioning \
  --bucket urbanhub-raw-data \
  --versioning-configuration Status=Enabled
```

**Vérification** :
```bash
docker compose run --rm aws-cli s3api get-bucket-versioning --bucket urbanhub-raw-data
```

**Résultat confirmé** :
```json
{
    "Status": "Enabled"
}
```

**Pourquoi en dernier** : le versionnement protège contre une suppression accidentelle ou malveillante — dernière ligne de défense, une fois l'accès et le chiffrement déjà verrouillés.

### Bilan du durcissement

Le bucket `urbanhub-raw-data` cumule désormais 4 couches de protection actives et vérifiées : accès public bloqué, chiffrement KMS au repos, TLS imposé en transit, versionnement contre la suppression — couvrant l'intégralité de la checklist du chapitre 5.2.

---

## Étape 4 · Répondre à l'incident 

### Scénario retenu

Une clé d'accès (access key) du compte `ingestion` d'UrbanHub apparaît dans un commit Git accidentellement poussé sur un dépôt public — scénario cohérent avec le risque #3 identifié à l'Exo A ("secrets qui fuient").

### Cycle NIST IR appliqué (4 phases, chapitre 5.4 du support complet)

#### Phase 1 · Containment (isoler)

Objectif : couper l'accès compromis en minutes, sans attendre l'investigation complète.

```bash
# Désactiver immédiatement la clé compromise (réversible)
docker compose run --rm aws-cli iam update-access-key \
  --user-name ingestion-service \
  --access-key-id <clé-compromise> \
  --status Inactive

# Détacher les policies trop larges en attendant l'analyse
docker compose run --rm aws-cli iam list-attached-user-policies \
  --user-name ingestion-service
```

**Pourquoi désactiver plutôt que supprimer immédiatement** : cohérent avec le principe déjà appliqué au KMS (Étape 1) — une désactivation réversible permet de revenir en arrière si l'analyse conclut à une fausse alerte, une suppression ne le permet pas.

#### Phase 2 · Eradication (supprimer la menace)

```bash
# Si un objet compromis identifié : snapshot forensique avant toute suppression
docker compose run --rm aws-cli s3api get-object \
  --bucket urbanhub-raw-data \
  --key <objet-suspect> \
  forensic-copy.bin
```

#### Phase 3 · Investigation — outils utilisés

```bash
docker compose run --rm aws-cli cloudtrail lookup-events \
  --lookup-attributes AttributeKey=AccessKeyId,AttributeValue=<clé-compromise> \
  --max-results 50
```

**Ce que cette commande révèle** : chronologie complète des actions effectuées avec la clé compromise (quelles ressources, quand, depuis quelle source) — indispensable pour mesurer la portée réelle de l'incident avant de décider des actions correctives.


#### Phase 4 · Lessons Learned

- Post-mortem documenté : cause racine (clé committée), délai de détection, délai de containment.
- Mise à jour de la CI (`gitleaks`, déjà en place dans le pipeline UrbanHub) pour vérifier qu'un scan pre-push aurait dû intercepter ce cas.
- Révision de la policy `policy-developpeur.json` (Exo A) si le compte compromis avait des droits plus larges que nécessaire.

### Plan de notification

| Délai | Action | Destinataire |
|---|---|---|
| Immédiat | Alerte interne | Équipe technique via canal dédié |
| < 15 min sans réponse | Escalade | Responsable projet / formateur référent |
| Si données personnelles concernées | Notification réglementaire | CNIL, sous 72h (obligation RGPD) |
| Pendant la crise | Statut | Mise à jour toutes les 30 min si impact utilisateur |

**Justification du critère RGPD** : les données capteurs UrbanHub (PM2.5, pH, trafic) ne sont pas nominatives dans la majorité des cas (cf. classification Étape 2), donc l'obligation des 72h ne s'applique pas systématiquement — mais elle doit être évaluée à chaque incident selon les données réellement exposées, pas présumée absente par défaut.