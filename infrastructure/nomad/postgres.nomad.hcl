variable "postgres_password" {
  type        = string
  description = "Senha do PostgreSQL injetada no deploy via NOMAD_VAR_postgres_password (sem valor padrão hardcoded)."
}

variable "postgres_port" {
  type        = number
  default     = 5432
  description = "Porta no host mapeada para a porta 5432 do container PostgreSQL."
}

job "postgres" {
  datacenters = ["dc1"]
  type        = "service"

  group "postgres" {
    count = 1

    network {
      port "postgres" {
        static = var.postgres_port
        to     = 5432
      }
    }

    restart {
      attempts = 3
      interval = "5m"
      delay    = "15s"
      mode     = "delay"
    }

    service {
      name     = "postgres"
      port     = "postgres"
      provider = "nomad"

      check {
        name     = "postgres-tcp"
        type     = "tcp"
        interval = "10s"
        timeout  = "3s"
      }
    }

    task "postgres" {
      driver = "docker"

      config {
        image = "postgres:16-alpine"
        ports = ["postgres"]

        mount {
          type     = "volume"
          source   = "postgres-nomad-data"
          target   = "/var/lib/postgresql/data"
          readonly = false
        }
      }

      env {
        PGDATA            = "/var/lib/postgresql/data/pgdata"
        POSTGRES_DB       = "teams"
        POSTGRES_USER     = "team_app"
        POSTGRES_PASSWORD = var.postgres_password
      }

      resources {
        cpu    = 300
        memory = 512
      }
    }
  }
}
