# UrbanHub IaC - Mode A (Docker rootless)
# make deploy ENV=dev|prod [VPS_HOST=ip.du.vps]
SHELL       := /bin/bash
.SHELLFLAGS := -eu -o pipefail -c
.NOTPARALLEL:

ENV      ?= dev
VPS_HOST ?= localhost
ifeq ($(filter $(ENV),dev prod),)
$(error ENV doit valoir dev ou prod)
endif

PORT_dev  := 8081
PORT_prod := 8082
HEALTH_URL ?= http://localhost:$(PORT_$(ENV))/

export DOCKER_SOCK ?= /run/user/$(shell id -u)/docker.sock

COMPOSE   := docker compose -f terraform/docker-compose.yml
TF        := $(COMPOSE) run --rm -T -e TF_VAR_public_host=$(VPS_HOST) terraform
ANS       := $(COMPOSE) run --rm -T ansible
VARS      := -var-file=envs/$(ENV).tfvars
INVENTORY := ansible/inventory/$(ENV).ini

.PHONY: deploy destroy plan status check init keys

check:
	@docker network inspect urbanhub-app urbanhub-front >/dev/null || \
	  { echo "Reseaux absents : demarrer d'abord la pile UrbanHub"; exit 1; }

keys:
	@mkdir -p .secrets && chmod 700 .secrets
	@test -f .secrets/id_ed25519 || ssh-keygen -q -t ed25519 -N "" -f .secrets/id_ed25519

init: check keys
	$(TF) init -input=false
	$(TF) workspace select -or-create $(ENV)

# Une recette s'arrete a la premiere commande en echec.
deploy: init
	$(TF) validate
	$(TF) plan -input=false $(VARS) -out=tfplan-$(ENV)
	$(TF) apply -input=false tfplan-$(ENV)
	@mkdir -p ansible/inventory preuves
	$(TF) output -raw inventory > $(INVENTORY)
	$(ANS) ansible -i inventory/$(ENV).ini web -m wait_for_connection -a "timeout=60"
	$(ANS) ansible-playbook -i inventory/$(ENV).ini site.yml
	curl -fsS -i --retry 10 --retry-delay 2 --retry-all-errors --max-time 5 \
	  -o preuves/http-$(ENV).txt $(HEALTH_URL)
	@date -Is >> preuves/http-$(ENV).txt
	@cat preuves/http-$(ENV).txt
	@echo "OK [$(ENV)] : http://$(VPS_HOST):$(PORT_$(ENV))/"

plan: init
	$(TF) plan -input=false $(VARS)

destroy: init
	$(TF) destroy -input=false -auto-approve $(VARS)
	rm -f $(INVENTORY) terraform/tfplan-$(ENV)

status: init
	$(TF) output url
	$(ANS) ansible -i inventory/$(ENV).ini web -m ping
