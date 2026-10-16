# Exercice A · Risques et politiques d'accès

**Module** : BC04-FM04 · Stratégies de sécurité Cloud (format 1 jour) · Compétence C25
**Projet** : UrbanHub Smart City IoT
**Note** : 40 pts (4 étapes × 10 pts)

---

## Étape 1 · Cinq risques et leur spécificité Cloud (10 pts)

| # | Risque | Spécificité Cloud |
|---|---|---|
| 1 | Exposition par erreur de configuration | Tout est joignable depuis Internet par défaut ; une base ou un port mal isolé est immédiatement scannable, sans intrusion physique nécessaire. |
| 2 | Identités et comptes trop permissifs | L'identité remplace le mur : un compte de service mal scopé donne un accès total à distance, sans présence physique requise. |
| 3 | Secrets qui fuient (clés, mots de passe, tokens) | Une clé Cloud volée équivaut à un accès physique au datacenter, mais elle est copiable et oubliable dans un `.env` ou un historique Git — un `git clone` suffit là où il fallait une intrusion. |
| 4 | Absence ou insuffisance de journalisation | L'élasticité du Cloud (conteneurs éphémères, redéploiements fréquents) fait disparaître la preuve avec la ressource, sauf export vers un système de logs externe. |
| 5 | Dérive de configuration (drift) | La promesse code = réalité peut être cassée par une seule intervention manuelle, et se propager avant détection vu la vitesse de recréation des ressources Cloud. |

---

## Étape 2 · Stratégie de mitigation et responsabilité (10 pts)

| Risque | Stratégie principale | Responsable |
|---|---|---|
| Exposition par erreur | Deny-by-default + scan statique (tfsec/checkov) en CI | Client |
| Identités permissives | IAM au moindre privilège + rôles temporaires (STS AssumeRole) | Client |
| Fuite de secrets | Vault/KMS + rotation régulière + gitleaks en pre-commit | Client (outillage parfois fourni par le provider) |
| Absence de logs | Centralisation dans un compte séparé + immutabilité + rétention longue | Partagé (le provider fournit la capacité, le client l'active et la configure) |
| Dérive de config | Interdiction du manuel + `terraform plan` régulier + revue à deux | Client |

**Justification du modèle partagé** : dans un modèle IaaS (celui du projet UrbanHub sur VPS Docker), le fournisseur sécurise l'infrastructure physique et l'hyperviseur ; tout ce qui est configuration, identités et données reste de la responsabilité du client — conformément au chapitre 1.2 du support.

---

## Étape 3 · Trois politiques IAM au moindre privilège (10 pts)

Fichiers : `iam/policy-admin.json`, `iam/policy-developpeur.json`, `iam/policy-analyste.json`

| Rôle | Portée | Points clés |
|---|---|---|
| Administrateur | Gestion large des ressources taguées `Group=urbanhub` | Actions destructives conditionnées au MFA ; suppression totale de bucket interdite (Deny explicite) ; Deny global si MFA absent |
| Développeur | Déploiement et lecture sur les ressources `Environnement=dev` | IAM et suppression interdits en `prod` (Deny explicite par condition de tag) |
| Analyste | Lecture seule sur les données et les dashboards | Toute écriture et suppression refusée explicitement |

**Principes appliqués** (cf. chapitre 2.2) :
- **Deny explicite** systématique : l'emporte toujours sur un Allow, même accordé en amont.
- **Refus par défaut** : rien n'est accordé implicitement, chaque droit est listé.
- **Conditions par tag** (`Group`, `Environnement`) : empêche un Développeur de toucher à la production par erreur.
- **Resource précise** : pas de `*` générique sur les ressources sensibles.

---

## Étape 4 · MFA et procédure de départ (10 pts)

### MFA
- Deny global si `aws:MultiFactorAuthPresent = false`, intégré dans `policy-admin.json` (Statement `ExigerMFAPourConnexionConsole`) : bloque **toute** action sans session MFA active, pas seulement les actions destructives.
- MFA obligatoire dès la création du compte, aucune exception de dépannage.
- Sessions limitées dans le temps via `AssumeRole` (ex. 1h).

### Procédure de départ d'un employé

Applicable dès notification RH d'un départ (démission, licenciement, fin de mission). Version complète disponible dans `procedures/depart-employe.md` ; détail ci-dessous pour la lecture du rapport.

**Principe directeur** : désactivation immédiate et automatisable ≠ suppression définitive, volontairement différée — même logique que la révocation d'une clé KMS compromise (chapitre 3.2) : on coupe l'usage tout de suite, on ne détruit pas tout de suite.

#### Étape 1 · Révocation immédiate des accès
Dès la notification, on **désactive** (pas supprime) :
- tous les comptes IAM de la personne,
- toutes ses clés d'accès actives,
- toutes ses sessions en cours (expiration forcée des tokens STS).

*Pourquoi désactiver et non supprimer tout de suite* : une suppression immédiate est irréversible — si le départ est contesté, annulé, ou si on découvre après coup qu'un processus automatisé dépendait encore de ce compte, la désactivation permet de revenir en arrière sans rien reconstruire. L'objectif est une action déclenchable en quelques minutes, idéalement automatisée (webhook RH → IAM), pour fermer la fenêtre de risque le plus vite possible.

#### Étape 2 · Rotation des secrets partagés
Si la personne avait accès à des identifiants **partagés** (mot de passe base PostgreSQL, RabbitMQ, clés d'API, clés SSH déployées sur les VM/conteneurs), on les considère comme potentiellement compromis, même sans preuve de malveillance :
- rotation immédiate des mots de passe partagés,
- régénération des clés d'API partagées,
- invalidation des clés SSH déployées.

*Pourquoi c'est nécessaire même en cas de départ "normal"* : contrairement à un compte individuel qu'on peut simplement couper, un secret partagé reste valide pour tout le monde tant qu'il n'est pas changé — la personne partie continue techniquement d'y avoir accès si personne ne le change.

#### Étape 3 · Audit des dernières actions
Avant toute autre opération, on consulte les journaux centralisés (CloudTrail ou logs applicatifs) :
- dernières actions effectuées par le compte,
- ressources consultées ou modifiées récemment,
- toute anomalie précédant le départ.

*Pourquoi avant les étapes suivantes* : c'est la seule fenêtre où l'état du compte est encore celui du jour du départ. Réassigner ou supprimer des ressources avant d'avoir consulté les logs risque de faire disparaître le contexte nécessaire à l'audit (ex. un rôle réassigné change les traces d'attribution).

#### Étape 4 · Transfert de propriété
On réassigne à un autre membre de l'équipe :
- les rôles IAM dont la personne était seule titulaire,
- les clés ou secrets qu'elle avait créés,
- la propriété des ressources (buckets, dépôts, pipelines) qui lui étaient attribuées nommément.

*Pourquoi c'est une étape à part* : sans elle, des ressources actives (pipelines CI/CD, buckets de production) peuvent se retrouver orphelines — personne n'a plus le droit de les administrer alors même qu'elles continuent de tourner et de coûter.

#### Étape 5 · Suppression différée
Après un délai de grâce documenté (7 à 30 jours, aligné sur le délai de suppression KMS vu au chapitre 3.2) :
- on confirme qu'aucun processus automatisé ne dépend encore du compte,
- on supprime définitivement le compte IAM et ses clés,
- on archive la procédure complétée (qui, quand, quelles actions) pour audit.

*Pourquoi un délai plutôt qu'une suppression immédiate* : un compte de service peut être référencé dans des endroits non évidents (un cron, un webhook, un rôle assumé par une automatisation) qui ne se révèlent qu'à l'usage. Le délai de grâce donne le temps de détecter ces dépendances cachées avant une action irréversible.

#### Traçabilité
Chaque étape doit être horodatée et attribuée à un responsable — la procédure elle-même doit pouvoir être auditée a posteriori, au même titre que n'importe quelle action de sécurité sensible.

---

## Arborescence

```
security/
├── README.md                      
├── iam/
│   ├── policy-admin.json
│   ├── policy-developpeur.json
│   └── policy-analyste.json
└── procedures/
    └── depart-employe.md
```