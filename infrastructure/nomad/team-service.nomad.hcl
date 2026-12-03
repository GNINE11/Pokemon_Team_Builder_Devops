variable "image_prefix" {
  type        = string
  default     = "pokemon-team-builder"
  description = "Prefixo/registry da imagem Docker (ex.: pokemon-team-builder ou ghcr.io/<owner>)."
}

variable "image_tag" {
  type        = string
  description = "Tag imutável da imagem Docker (nunca usar latest)."
}

variable "postgres_password" {
  type        = string
  description = "Senha do PostgreSQL injetada no deploy via NOMAD_VAR_postgres_password (sem valor padrão hardcoded)."
}

variable "postgres_port" {
  type        = number
  default     = 5432
  description = "Porta no host onde o PostgreSQL do Nomad está acessível."
}

job "team-service" {
  datacenters = ["dc1"]
  type        = "service"

  group "team-service" {
    count = 1

    network {
      mode = "host"

      port "http" {
        static = 8002
      }
    }

    restart {
      attempts = 3
      interval = "5m"
      delay    = "15s"
      mode     = "delay"
    }

    service {
      name     = "team-service"
      port     = "http"
      provider = "nomad"

      check {
        name     = "team-service-ready"
        type     = "http"
        path     = "/health/ready"
        interval = "10s"
        timeout  = "3s"
      }
    }

    task "team-service" {
      driver = "docker"

      config {
        image        = "${var.image_prefix}/team-service:${var.image_tag}"
        network_mode = "host"
        ports        = ["http"]
      }

      env {
        POKEMON_SERVICE_URL = "http://127.0.0.1:8001"
        DATABASE_HOST       = "127.0.0.1"
        DATABASE_PORT       = "${var.postgres_port}"
        POSTGRES_DB         = "teams"
        POSTGRES_USER       = "team_app"
        POSTGRES_PASSWORD   = var.postgres_password
        LOG_LEVEL           = "INFO"
      }

      resources {
        cpu    = 300
        memory = 256
      }
    }
  }
}
