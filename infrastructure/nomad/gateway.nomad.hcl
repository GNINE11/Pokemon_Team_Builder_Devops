variable "image_prefix" {
  type        = string
  default     = "pokemon-team-builder"
  description = "Prefixo/registry da imagem Docker (ex.: pokemon-team-builder ou ghcr.io/<owner>)."
}

variable "image_tag" {
  type        = string
  description = "Tag imutável da imagem Docker (nunca usar latest)."
}

job "gateway" {
  datacenters = ["dc1"]
  type        = "service"

  group "gateway" {
    count = 1

    network {
      port "http" {
        static = 8080
        to     = 80
      }
    }

    restart {
      attempts = 3
      interval = "5m"
      delay    = "15s"
      mode     = "delay"
    }

    service {
      name     = "gateway"
      port     = "http"
      provider = "nomad"

      check {
        name     = "gateway-health"
        type     = "http"
        path     = "/health"
        interval = "10s"
        timeout  = "3s"
      }
    }

    task "gateway" {
      driver = "docker"

      config {
        image       = "${var.image_prefix}/gateway:${var.image_tag}"
        ports       = ["http"]
        extra_hosts = ["host.docker.internal:host-gateway"]
      }

      env {
        POKEMON_UPSTREAM = "host.docker.internal:8001"
        TEAM_UPSTREAM    = "host.docker.internal:8002"
      }

      resources {
        cpu    = 200
        memory = 128
      }
    }
  }
}
