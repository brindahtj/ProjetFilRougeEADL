# Déploiement IaC UrbanHub (Mode A)

## VPS et simulation Docker
Le VPS est la machine physique partagée de l’école. Chaque « serveur » déployé est un conteneur Docker rootless qui simule une VM : Terraform le crée, Ansible le configure en SSH. L’IP `172.x` n’existe que dans Docker ; le navigateur passe par le port publié sur le VPS.

## Prérequis
- Docker rootless, Docker Compose, `make`, `curl`, `ssh-keygen`.
- La pile UrbanHub démarrée (réseaux `urbanhub-app` et `urbanhub-front`).
- Ports 8081 et 8082 libres (`ss -ltn`).
- `terraform/image/Dockerfile` installe et lance `sshd`, et contient Python.

## Commandes
    make deploy  ENV=dev  VPS_HOST=<ip-du-vps>
    make deploy  ENV=prod VPS_HOST=<ip-du-vps>
    make status  ENV=dev
    make destroy ENV=dev

| Environnement | Conteneur | Port | Workspace |
|---|---|---|---|
| dev | smart-city-web-dev | 8081 | dev |
| prod | smart-city-web-prod | 8082 | prod |

Si le port 8081 ou 8082 n’est pas joignable de l’extérieur : `ssh -L 8081:localhost:8081 brendah@<ip-du-vps>`, puis ouvrir `http://localhost:8081`.

Changer un port : modifier `terraform/envs/<env>.tfvars` **et** `PORT_<env>` dans le Makefile.

## Preuves
Réponses HTTP : `preuves/http-dev.txt` et `preuves/http-prod.txt` (générées par `make deploy`).

Arrêt sur erreur, puis correction :

    set -o pipefail
    make deploy ENV=dev HEALTH_URL=http://localhost:8099/ 2>&1 | tee preuves/echec-healthcheck.log
    echo "code retour : $?" | tee -a preuves/echec-healthcheck.log
    make deploy ENV=dev 2>&1 | tee preuves/reprise-ok.log

Séparation : `docker ps --filter label=Projet=UrbanHub-IaC`. Après `make destroy ENV=dev`, prod doit toujours répondre.

## Supervision et alertes
Panneaux Grafana (requêtes PromQL) :
- CPU % : `100 * (1 - avg(rate(node_cpu_seconds_total{mode="idle"}[2m])))`
- Mémoire % : `100 * (1 - node_memory_MemAvailable_bytes / node_memory_MemTotal_bytes)`
- Réception : `sum(rate(node_network_receive_bytes_total{device!="lo"}[2m]))`
- Émission : `sum(rate(node_network_transmit_bytes_total{device!="lo"}[2m]))`

Limite rootless : CPU et mémoire sont ceux du VPS (partagé) ; le réseau est celui de l’espace réseau Docker rootless, pas la carte physique.

Prouver le déclenchement, sans saturer le VPS partagé :
1. Abaisser temporairement les seuils dans `alerts-host.yml` (ex. `> 1`).
2. Recharger Prometheus (`docker compose restart prometheus`).
3. Attendre environ 3 min, capturer la page `/alerts` à l’état **Firing**.
4. Rétablir les seuils, recharger, capturer le retour à la normale.
5. `NodeExporterDown` : arrêter `node-exporter`, capturer, redémarrer.

Cette méthode valide la chaîne d’alerte, pas la pertinence des seuils : le préciser dans le rapport.
