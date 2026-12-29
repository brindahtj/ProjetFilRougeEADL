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