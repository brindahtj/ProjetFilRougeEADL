 Exercice 1 — Provisionner une VM & packager sa golden image
 
**Module :** BC04-FM02 · Infrastructure as Code
**Projet :** UrbanHub (Smart City IoT)
**Mode :** Mode A · VPS Docker (Terraform provider `kreuzwerker/docker`)
**Compétence évaluée :** C22 · Automatiser la configuration et la gestion des ressources cloud
 
---
 
## 1. Contexte et adaptation au Mode A
 
L'exercice du support est conçu pour AWS (`aws_instance`, AMI EC2). En Mode A, sans compte AWS ni capacités Linux élevées (`NET_RAW`/`NET_ADMIN`, pas de `sudo`), l'infrastructure a été entièrement adaptée avec le **provider Docker de Terraform** (`kreuzwerker/docker`) :
 
| Concept AWS (support) | Équivalent Mode A (réalisé) |
|---|---|
| `aws_instance` | `docker_container` |
| AMI (image de base) | `docker_image` construite depuis un `Dockerfile` |
| VPC / Subnet | Réseau Docker `urbanhub-app` (existant, `internal: true`) |
| IP publique (`output ip_publique`) | IP privée interne au réseau Docker (`output ip_privee`) |
| Tags EC2 | `labels` Docker |
 
---
 
## 2. Architecture mise en place
 
### 2.1 Structure des fichiers
 
```
ProjetFilRougeEADL/
├── docker-compose.yml
└── terraform/
    ├── Dockerfile          # image de l'outil Terraform CLI
    ├── main.tf             # configuration IaC
    └── image/
        ├── Dockerfile       # golden image Debian + sshd
        └── id_ed25519.pub   # clé publique injectée pour Ansible
```
 
### 2.2 Services Docker Compose ajoutés
 
Deux services dédiés à l'automatisation ont été ajoutés au `../terraform/docker-compose.yml` du projet fil rouge, rattachés au réseau applicatif existant `urbanhub-app` :
 
```yaml
terraform:
  build:
    context: ./terraform
  volumes:
    - ./terraform:/terraform
    - ~/.ssh/id_ed25519.pub:/root/.ssh/id_ed25519.pub:ro
    - /var/run/docker.sock:/var/run/docker.sock
  working_dir: /terraform
  networks: [urbanhub-app]
 
ansible:
  build:
    context: ./ansible
  volumes:
    - ./ansible:/ansible
    - ~/.ssh:/root/.ssh:ro
  working_dir: /ansible
  networks: [urbanhub-app]
```
 
Les réseaux du projet ont été explicitement nommés pour éviter le préfixage automatique de Compose :
 
```yaml
networks:
  urbanhub-app:
    driver: bridge
    internal: true
    name: urbanhub-app
```
 
### 2.3 Golden image (`../terraform/image/Dockerfile`)
 
Image Debian minimale avec `sshd`, Python 3 (requis par Ansible) et la clé publique injectée en `authorized_keys`, conformément au principe *"une image = un rôle métier unique"* du support :
 
```dockerfile
FROM debian:12-slim
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        openssh-server \
        python3 \
        sudo && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /var/run/sshd && \
    ssh-keygen -A
 
RUN mkdir -p /root/.ssh
COPY id_ed25519.pub /root/.ssh/authorized_keys
RUN chmod 700 /root/.ssh && chmod 600 /root/.ssh/authorized_keys
RUN sed -i 's/#PermitRootLogin prohibit-password/PermitRootLogin yes/' /etc/ssh/sshd_config
 
EXPOSE 22
CMD ["/usr/sbin/sshd", "-D"]
```
 
### 2.4 Configuration Terraform (`main.tf`)
 
```hcl
terraform {
  required_version = ">= 1.6.0"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
  }
}
 
provider "docker" {}
 
resource "docker_image" "urbanhub_base" {
  name = "urbanhub-web-base:v1"
  build {
    context = "${path.module}/image"
  }
}
 
resource "docker_container" "web" {
  name  = "smart-city-web"
  image = docker_image.urbanhub_base.image_id
 
  networks_advanced {
    name = "urbanhub-app"
  }
 
  labels {
    label = "Projet"
    value = "UrbanHub-IaC"
  }
  labels {
    label = "housekeeping"
    value = "destroy-en-fin-de-seance"
  }
}
 
output "ip_privee" {
  value       = docker_container.web.network_data[0].ip_address
  description = "Adresse IP interne du conteneur sur urbanhub-app"
}
```
 
---
 
## 3. Exécution du cycle Terraform
 
### 3.1 Initialisation
 
```bash
docker compose run --rm terraform init
```
→ Téléchargement et installation du provider `kreuzwerker/docker` ~> 3.0.
 
### 3.2 Plan
 
```bash
docker compose run --rm terraform plan -out=tfplan
```
 
Résultat :
```
Plan: 2 to add, 0 to change, 0 to destroy.
 
Changes to Outputs:
  + ip_privee = (known after apply)
 
Saved the plan to: tfplan
```
 
### 3.3 Apply
 
```bash
docker compose run --rm terraform apply tfplan
```
 
Résultat : création réussie des deux ressources.
```
Apply complete! Resources: 2 added, 0 changed, 0 destroyed.
 
Outputs:
ip_privee = "172.25.0.8"
```
 
### 3.4 Vérification de l'accès SSH
 
```bash
docker compose run --rm ansible ansible -i "172.25.0.8," -m ping all -u root --private-key /root/.ssh/id_ed25519
```
 
L'IP du conteneur `smart-city-web` (`172.25.0.8`) est jointe depuis le conteneur `ansible`, tous deux rattachés au même réseau Docker interne `urbanhub-app` — confirmant que l'IP produite par Terraform circule sans copier-coller manuel, conformément à la règle d'or du support (*"Ne jamais recopier une IP à la main"*).
 
---
 
## 4. Points techniques résolus pendant l'exercice
 
| Problème rencontré | Cause | Solution appliquée |
|---|---|---|
| Erreur `permission denied` sur le socket Docker | Environnement Docker rootless du VPS pédagogique | Ajustement du montage du socket et des droits d'accès |
| `network urbanhub-app not found` | Réseaux Compose auto-préfixés par le nom de projet | Ajout du champ `name:` explicite sur chaque réseau |
| Conteneur `smart-city-web` s'arrêtant immédiatement | `sshd` sans clés d'hôte générées | Ajout de `ssh-keygen -A` et activation de `PermitRootLogin` dans le Dockerfile de l'image |
| `Saved plan is stale` | État modifié entre la génération du plan et l'apply | Régénération du plan avant chaque apply |
 
---
 
 
### Destroy — preuve de reproductibilité
 
```bash
docker compose run --rm terraform destroy -auto-approve
```
 
Résultat :
```
Destroy complete! Resources: 2 destroyed.
```
 
Vérification finale que tout a bien été supprimé :
```bash
docker ps -a | grep smart-city-web
```
→ Aucune sortie : le conteneur et l'image ont été détruits proprement. Le cycle complet `init → plan → apply → vérification SSH → destroy` a été exécuté avec succès, prouvant que l'infrastructure décrite en code est intégralement reproductible et jetable, conformément à la modalité du fil rouge (*"Une infra jetable — destroy puis apply doit redonner exactement le même résultat"*).
 
---
 

 
---
---