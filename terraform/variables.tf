variable "environment" {
  type        = string
  description = "Environnement : dev ou prod"
  validation {
    condition     = contains(["dev", "prod"], var.environment)
    error_message = "environment doit valoir dev ou prod."
  }
}

variable "name_prefix" {
  type    = string
  default = "smart-city-web"
}

variable "web_port" {
  type        = number
  description = "Port du VPS redirige vers le port 80 du conteneur"
  validation {
    condition     = var.web_port > 1024 && var.web_port < 65536
    error_message = "Docker rootless : choisir un port entre 1025 et 65535."
  }
}

variable "public_host" {
  type        = string
  default     = "localhost"
  description = "Nom ou IP publique du VPS, pour l'URL affichee"
}

variable "app_network" {
  type    = string
  default = "urbanhub-app"
}

variable "front_network" {
  type    = string
  default = "urbanhub-front"
}

variable "ssh_public_key_path" {
  type    = string
  default = "/secrets/id_ed25519.pub"
}
