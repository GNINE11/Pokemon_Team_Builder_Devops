# Informe a senha via variável no deploy, sem credenciais hardcoded:
#   NOMAD_VAR_postgres_password="<senha>" nomad job run infrastructure/nomad/team-service.nomad.hcl
variable "postgres_password" {
  type        = string
  description = "Senha do PostgreSQL injetada no deploy (sem valor padrão hardcoded)."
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
      mode     = "fail"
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
        image        = "ghcr.io/USUARIO/team-service:IMAGE_TAG"
        network_mode = "host"
        ports        = ["http"]
      }

      env {
        POKEMON_SERVICE_URL = "http://127.0.0.1:8001"
        DATABASE_HOST       = "127.0.0.1"
        DATABASE_PORT       = "5432"
        POSTGRES_DB         = "teams"
        POSTGRES_USER       = "team_app"
        POSTGRES_PASSWORD   = var.postgres_password
      }

      resources {
        cpu    = 300
        memory = 256
      }
    }
  }
}
