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

# Une image taguee par environnement : detruire dev ne touche pas a prod.
resource "docker_image" "urbanhub_base" {
  name = "urbanhub-web-base:${var.environment}"
  build {
    context = "${path.module}/image"
  }
}

resource "docker_container" "web" {
  name  = "${var.name_prefix}-${var.environment}"
  image = docker_image.urbanhub_base.image_id
  env   = ["ENVIRONMENT=${var.environment}"]

  # Port 80 du conteneur publie sur le VPS.
  ports {
    internal = 80
    external = var.web_port
  }

  # La cle publique est deposee a la creation : sa partie privee
  # est celle qu'Ansible utilisera.
  upload {
    file    = "/root/.ssh/authorized_keys"
    content = file(var.ssh_public_key_path)
  }

  # app : reseau interne du projet
  networks_advanced {
    name = var.app_network
  }
  # front : indispensable si "app" est internal (port publie, apt)
  networks_advanced {
    name = var.front_network
  }

  labels {
    label = "Projet"
    value = "UrbanHub-IaC"
  }
  labels {
    label = "Environnement"
    value = var.environment
  }
  labels {
    label = "housekeeping"
    value = "destroy-en-fin-de-seance"
  }

  lifecycle {
    # Empeche d'appliquer prod.tfvars dans le workspace dev.
    precondition {
      condition     = terraform.workspace == var.environment
      error_message = "Le workspace Terraform ne correspond pas a la variable environment."
    }
  }
}
