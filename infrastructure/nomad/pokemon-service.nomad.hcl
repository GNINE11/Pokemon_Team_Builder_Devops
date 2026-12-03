variable "image_prefix" {
  type        = string
  default     = "pokemon-team-builder"
  description = "Prefixo/registry da imagem Docker (ex.: pokemon-team-builder ou ghcr.io/<owner>)."
}

variable "image_tag" {
  type        = string
  description = "Tag imutável da imagem Docker (nunca usar latest)."
}

job "pokemon-service" {
  datacenters = ["dc1"]
  type        = "service"

  group "pokemon-service" {
    count = 1

    network {
      mode = "host"

      port "http" {
        static = 8001
      }
    }

    restart {
      attempts = 3
      interval = "5m"
      delay    = "15s"
      mode     = "delay"
    }

    service {
      name     = "pokemon-service"
      port     = "http"
      provider = "nomad"

      check {
        name     = "pokemon-service-ready"
        type     = "http"
        path     = "/health/ready"
        interval = "10s"
        timeout  = "3s"
      }
    }

    task "pokemon-service" {
      driver = "docker"

      config {
        image        = "${var.image_prefix}/pokemon-service:${var.image_tag}"
        network_mode = "host"
        ports        = ["http"]
      }

      env {
        POKEAPI_BASE_URL  = "https://pokeapi.co/api/v2"
        CACHE_TTL_SECONDS = "21600"
        LOG_LEVEL         = "INFO"
      }

      resources {
        cpu    = 300
        memory = 256
      }
    }
  }
}
