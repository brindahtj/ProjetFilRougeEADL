# Rapport · Exercice 2 — Installer et configurer NGINX avec un playbook
 
**Module :** BC04-FM02 · Infrastructure as Code
**Projet :** UrbanHub (Smart City IoT)
**Mode :** Mode A · VPS Docker
**Compétence évaluée :** C22 · Automatiser la configuration et la gestion des ressources cloud
 
---
 
## 1. Objectif et adaptation au Mode A
 
L'exercice du support (slide 27) demande d'installer NGINX via un playbook Ansible sur l'instance provisionnée à l'Exercice 1, et de servir une page personnalisée affichant le nom de la ville et l'hôte qui répond.
 
Deux adaptations ont été faites par rapport au support :
 
- **NGINX pré-installé dans la golden image** plutôt qu'installé à la volée par Ansible : le réseau `urbanhub-app` étant `internal: true` (sans sortie Internet), une tâche `apt` avec `update_cache: true` échouerait. NGINX, `python3-apt` et les dépendances nécessaires ont donc été ajoutés au `Dockerfile` de l'image, construite une seule fois en amont — cohérent avec le principe *"une image = un rôle métier unique"* du support BC04.
- **Un seul hôte** (`smart-city-web`) au lieu de `web01`/`web02` : l'inventaire a été simplifié en conséquence.
## 2. Fichiers réalisés
 
### 2.1 Playbook — `ansible/site.yml`
 
```yaml
---
- name: Deployer le frontal web UrbanHub
  hosts: web
  become: true
 
  vars:
    paquet_web: nginx
    port_ecoute: 80
 
  tasks:
    - name: Installer le serveur web
      ansible.builtin.apt:
        name: "{{ paquet_web }}"
        state: present
        # update_cache retire : pas d acces reseau sur urbanhub-app (internal: true)
        # nginx est deja present dans la golden image
 
    - name: Deposer la page d accueil UrbanHub
      ansible.builtin.template:
        src: index.html.j2
        dest: /var/www/html/index.html
        owner: www-data
        mode: "0644"
      notify: Recharger le serveur web
 
    - name: Garantir le service au demarrage
      ansible.builtin.service:
        name: "{{ paquet_web }}"
        state: started
        enabled: true
 
  handlers:
    - name: Recharger le serveur web
      ansible.builtin.service:
        name: "{{ paquet_web }}"
        state: reloaded
```
 
### 2.2 Template de la page d'accueil — `ansible/templates/index.html.j2`
 
```jinja2
<!DOCTYPE html>
<html>
<head><title>UrbanHub</title></head>
<body>
  <h1>UrbanHub — Smart City Platform</h1>
  <p>Servi par : {{ inventory_hostname }}</p>
</body>
</html>
```
 
### 2.3 Inventaire — `ansible/inventory/urbanhub.ini`
 
```ini
[web]
smart-city-web ansible_host=172.25.0.7
 
[web:vars]
ansible_user=root
ansible_ssh_private_key_file=/root/.ssh/id_ed25519
ansible_ssh_common_args='-o StrictHostKeyChecking=accept-new'
```
 
### 2.4 Golden image mise à jour — `../terraform/image/Dockerfile`
 
```dockerfile
FROM debian:12-slim
RUN apt-get update && \
    apt-get install -y --no-install-recommends \
        openssh-server \
        python3 \
        python3-apt \
        nginx \
        sudo && \
    rm -rf /var/lib/apt/lists/* && \
    mkdir -p /var/run/sshd && \
    ssh-keygen -A
 
RUN mkdir -p /root/.ssh
COPY id_ed25519.pub /root/.ssh/authorized_keys
RUN chmod 700 /root/.ssh && chmod 600 /root/.ssh/authorized_keys
RUN sed -i 's/#PermitRootLogin prohibit-password/PermitRootLogin yes/' /etc/ssh/sshd_config
 
EXPOSE 22 80
CMD ["/usr/sbin/sshd", "-D"]
```
 
## 3. Sept erreurs enchaînées — journal de débogage
 
La mise en route a nécessité de résoudre sept problèmes distincts, chacun masquant le suivant. L'ordre ci-dessous reconstitue la chaîne réelle des causes.
 
### 3.1 `Error pinging Docker server`
 
**Cause.** Le service `terraform` montait le socket Docker **système** (`/var/run/docker.sock`), alors que le VPS pédagogique tourne en **Docker rootless** : le vrai démon écoute sur `/run/user/1034/docker.sock`. Le socket système appartient à `root:docker` et apparaît `nobody:nobody` depuis l'espace utilisateur — illisible.
 
**Correctif.**
```yaml
- ${XDG_RUNTIME_DIR:-/run/user/1034}/docker.sock:/var/run/docker.sock
```
 
> Règle retenue : en environnement rootless, ne jamais monter `/var/run/docker.sock` — c'est le socket système, hors de portée.
 
### 3.2 `Saved plan is stale`
 
**Cause.** Le fichier `tfplan` était lié à un état antérieur à un `apply` raté qui avait entre-temps réécrit `terraform.tfstate`.
 
**Correctif.** Régénérer systématiquement le plan juste avant chaque apply :
```bash
docker compose run --rm terraform plan -out=tfplan
docker compose run --rm terraform apply tfplan
```
 
### 3.3 Conteneur bloqué en `Created`, `ip_privee` vide
 
**Cause.** `main.tf` référençait `urbanhub-app`, mais Docker Compose préfixait le réseau réel en `projetfilrougeeadl_urbanhub-app`. Docker accepte de créer un conteneur sur un réseau inexistant mais refuse de le démarrer — d'où l'état `Created` figé.
 
**Correctif.** Nom de réseau figé explicitement dans `../terraform/docker-compose.yml` :
```yaml
networks:
  urbanhub-app:
    name: urbanhub-app
    driver: bridge
    internal: true
```
 
### 3.4 `Inconsistent dependency lock file` puis `could not connect to registry.terraform.io`
 
**Cause 1.** L'ajout de la ressource `local_file` (Exercice 3) a introduit un nouveau provider (`hashicorp/local`) absent du fichier de verrouillage, nécessitant un `terraform init -upgrade`.
 
**Cause 2.** Ce `init` échouait à son tour car le service `terraform` avait été rattaché au réseau `urbanhub-app`, déclaré `internal: true` — donc sans sortie vers Internet, impossible de joindre le registre Terraform.
 
**Correctif.** Le conteneur Terraform pilote Docker via le **socket**, pas via le réseau applicatif : la ligne de réseau a été retirée du service `terraform` dans `../terraform/docker-compose.yml`.
 
> Règle retenue : un réseau `internal: true` isole des services entre eux (base de données, bus de messages) — jamais un outil qui doit télécharger quelque chose.
 
### 3.5 Template introuvable — `inventory.tfpl` vs `inventory.tftpl`
 
**Cause.** Coquille dans le nom de fichier : le template s'appelait `inventory.tfpl` alors que `main.tf` référençait `inventory.tftpl` (un `t` manquant).
 
**Correctif.** Renommage du fichier, contenu conservé à l'identique.
 
### 3.6 `container exited immediately` — la cause racine
 
**Symptôme.** L'image se construisait sans erreur, mais le conteneur mourait instantanément au démarrage. Le provider (`must_run = true` par défaut) le supprimait aussitôt, ne laissant aucune trace dans `docker ps -a`.
 
**Cause réelle.** L'image taguée `urbanhub-golden-web:v1` n'était pas l'image Debian+sshd attendue, mais **l'image `hashicorp/terraform` elle-même, retaguée par erreur**. Vérification :
```bash
docker image inspect urbanhub-golden-web:v1 --format '{{.Config.Entrypoint}}'
# [/bin/terraform]
```
Son point d'entrée `/bin/terraform`, lancé sans sous-commande, affiche l'aide et sort avec le code 127 — d'où la "mort" instantanée du conteneur.
 
**Explication technique.** Le provider `kreuzwerker/docker` résout l'attribut `dockerfile` (valeur par défaut `"Dockerfile"`) **depuis le répertoire de travail du provider**, pas depuis `context`. Avec seulement `context = "./image"`, le build utilisait en réalité `/terraform/Dockerfile` — celui du service Compose (`FROM hashicorp/terraform:latest`) — au lieu de `image/Dockerfile`.
 
**Correctif.** Chemin du Dockerfile précisé explicitement :
```hcl
build {
  context    = "${path.module}/image"
  dockerfile = "${path.module}/image/Dockerfile"
  no_cache   = true
}
```
Et suppression du tag pollué avant reconstruction, sinon Terraform réutilise l'image déjà présente :
```bash
docker rmi urbanhub-golden-web:v1
```
 
> Réflexe retenu : quand un conteneur meurt immédiatement, inspecter d'abord l'image directement (`docker run --rm <image>`) avant de chercher du côté de Terraform — ici, deux secondes ont suffi pour identifier que ce n'était pas la bonne image.
 
### 3.7 Inventaire Ansible généré dans le vide
 
**Cause.** `local_file.inventaire` écrivait vers `${path.module}/../ansible/inventory/urbanhub.ini`, soit `/ansible/...` **vu depuis le conteneur Terraform** — qui ne montait alors que `./terraform`. Le fichier était donc créé puis détruit avec le conteneur (`--rm`), sans jamais atteindre le disque du VPS.
 
**Correctif.** Montage du dossier `ansible/` ajouté au service `terraform` :
```yaml
- ./ansible:/ansible
```
 
## 4. Fichiers modifiés — récapitulatif
 
| Fichier | Modification |
|---|---|
| `../terraform/docker-compose.yml` | Socket Docker rootless · montage `./ansible` sur le service `terraform` · réseau `urbanhub-app` retiré du service `terraform` |
| `terraform/main.tf` | Ajout explicite de `dockerfile = ...` dans le bloc `build` |
| `terraform/templates/inventory.tfpl` | Renommé en `inventory.tftpl` (contenu inchangé) |
| `../terraform/image/Dockerfile` | Ajout de `nginx` et `python3-apt` |
 
## 5. État vérifié après correction
 
```
terraform apply  → succès
ip_privee        = 172.25.0.7
conteneur        smart-city-web en cours d'exécution
inventaire       ansible/inventory/urbanhub.ini généré automatiquement
```
 
## 6. Point restant à traiter
 
Le service `ansible` du `../terraform/docker-compose.yml` n'a pas de réseau déclaré : il se retrouve sur le réseau `default` du projet, alors que `smart-city-web` vit sur `urbanhub-app`. Un `ansible -m ping` échouera donc par timeout — problème de réseau, pas de clé SSH.
 
