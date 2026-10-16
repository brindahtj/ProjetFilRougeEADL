# ====================================================
# Makefile - UrbanHub IaC, Mode A VPS Docker
# Garantit l'ordre des etapes : personne ne lance
# ansible-playbook avant que l'infra Terraform existe.
# ====================================================

.PHONY: deploy destroy plan status

# Provisionne l'infra puis configure le serveur web,
# en une seule commande.
deploy:
    docker compose run --rm terraform init
    docker compose run --rm terraform plan -out=tfplan
    docker compose run --rm terraform apply tfplan
    docker compose run --rm ansible ansible-playbook -i inventory/urbanhub.ini site.yml

# Affiche le plan sans rien appliquer (verification avant deploy).
plan:
    docker compose run --rm terraform plan

# Detruit toute l'infra creee par Terraform.
destroy:
    docker compose run --rm terraform destroy -auto-approve

# Verifie rapidement l'etat courant : IP et connectivite SSH.
status:
    @echo "--- IP privee actuelle ---"
    docker compose run --rm terraform output -raw ip_privee
    @echo ""
    @echo "--- Test de connexion Ansible ---"
    docker compose run --rm ansible ansible -i inventory/urbanhub.ini -m ping all