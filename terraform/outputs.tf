locals {
  # Selection par nom : l'ordre des reseaux n'est pas garanti.
  app_ip = one([
    for n in docker_container.web.network_data : n.ip_address
    if n.network_name == var.app_network
  ])
}

output "ip_privee" {
  value       = local.app_ip
  description = "IP Docker interne (Ansible uniquement, pas le navigateur)"
}

output "url" {
  value       = "http://${var.public_host}:${var.web_port}/"
  description = "Adresse a tester depuis le navigateur"
}

output "inventory" {
  description = "Inventaire Ansible genere a partir du conteneur reel"
  value = templatefile("${path.module}/inventory.tftpl", {
    name        = docker_container.web.name
    ip          = local.app_ip
    environment = var.environment
  })
}
