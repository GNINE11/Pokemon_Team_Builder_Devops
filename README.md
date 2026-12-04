# Pokémon Team Builder

Plataforma backend para consulta de Pokémon e montagem/análise de equipes de batalha, desenvolvida em arquitetura de microsserviços com **FastAPI**, **Nginx**, **PostgreSQL 16**, **Docker**, **Kubernetes (Kind)**, **HashiCorp Nomad** e **GitHub Actions**.

## Arquitetura

```mermaid
flowchart TD
    C[Cliente :8080] --> G[API Gateway — Nginx :80]

    G -->|/api/pokemon, /api/types| PS[Pokémon Service :8001]
    G -->|/api/teams| TS[Team Service :8002]

    PS --> P[PokéAPI externa]
    TS --> PS
    TS --> DB[(PostgreSQL 16 :5432)]
```

| Componente | Tecnologia | Porta interna | Responsabilidade |
|---|---|---:|---|
| **Gateway** | Nginx 1.28 Alpine | `80` (host `8080`) | Ponto único de entrada, healthcheck `/health` e roteamento preservando `/api/*`. |
| **Pokémon Service** | Python 3.12 / FastAPI / HTTPX | `8001` | Integração com a PokéAPI e cache em memória (TTL 6h). |
| **Team Service** | Python 3.12 / FastAPI / SQLAlchemy 2 / Alembic | `8002` | CRUD de equipes, limite transacional de 6 Pokémon e análise de atributos/tipos. |
| **PostgreSQL** | `postgres:16-alpine` | `5432` | Persistência exclusiva das equipes e integrantes (`teams`, `team_pokemon`). |

Documentação detalhada de cada serviço:
- [pokemon-service/README.md](pokemon-service/README.md)
- [team-service/README.md](team-service/README.md)

## Pré-requisitos

- **Docker** e **Docker Compose v2**
- **Python 3.12** (para rodar `ruff` e `pytest` localmente)
- **Kind** e **kubectl** (para execução local em Kubernetes)
- **HashiCorp Nomad** (para execução local em Nomad)

## Execução local (Docker Compose)

1. Copie o arquivo de variáveis de ambiente de exemplo (opcional; o Compose já possui valores padrão para desenvolvimento local):

```bash
cp .env.example .env
```

2. Suba todos os serviços:

```bash
docker compose -f infrastructure/compose/compose.yaml up -d --build
```

3. Verifique se todos os containers estão saudáveis (apenas a porta `8080` do Gateway fica exposta no host):

```bash
docker compose -f infrastructure/compose/compose.yaml ps
```

4. Execute o smoke test ponta a ponta:

```bash
./scripts/smoke-test.sh http://localhost:8080
```

5. Para encerrar preservando os dados do PostgreSQL no volume nomeado `postgres-data`:

```bash
docker compose -f infrastructure/compose/compose.yaml down
```

## Testes automatizados e qualidade

Com Python 3.12 e as dependências instaladas (`pokemon-service/requirements-dev.txt` e `team-service/requirements.txt`):

```bash
# Verificação de estilo e lint (Ruff)
ruff check .

# Testes do Pokémon Service (mocks da PokéAPI)
PYTHONPATH=pokemon-service pytest -v pokemon-service/tests

# Testes do Team Service (SQLite em memória por padrão, ou PostgreSQL via TEST_DATABASE_URL)
pytest -v team-service/tests
```

O script reutilizável `scripts/smoke-test.sh` valida `/health`, `/api/pokemon/charizard`, `/api/types/fire`, criação de equipe, adição por nome e ID, bloqueio de duplicado (`409`), análise de atributos/tipos e exclusão em cascata (`204`/`404`) em qualquer ambiente (`Compose`, `Kubernetes` ou `Nomad`):

```bash
./scripts/smoke-test.sh http://localhost:8080
```

## Implantação no Kubernetes (Kind)

1. Crie o cluster Kind com mapeamento `NodePort 30080 -> host 8080`:

```bash
kind create cluster --name pokemon-dev --config infrastructure/kubernetes/kind-config.yaml
```

2. Construa as 3 imagens com tag imutável e carregue no cluster Kind:

```bash
IMAGE_TAG="local-$(git rev-parse --short HEAD)"
docker build --provenance=false -t "pokemon-team-builder/pokemon-service:${IMAGE_TAG}" ./pokemon-service
docker build --provenance=false -t "pokemon-team-builder/team-service:${IMAGE_TAG}" ./team-service
docker build --provenance=false -t "pokemon-team-builder/gateway:${IMAGE_TAG}" ./gateway

kind load docker-image \
  "pokemon-team-builder/pokemon-service:${IMAGE_TAG}" \
  "pokemon-team-builder/team-service:${IMAGE_TAG}" \
  "pokemon-team-builder/gateway:${IMAGE_TAG}" \
  --name pokemon-dev
```

3. Execute o deploy idempotente (cria `Namespace`, `ConfigMap`, `Secret`, `StatefulSet` do PostgreSQL com PVC de `1Gi`, `Deployments` com probes/resources e `Services`, aguardando todos os rollouts):

```bash
POSTGRES_PASSWORD="sua-senha-local" ./scripts/deploy-k8s.sh
```

4. Verifique os recursos e valide via smoke test:

```bash
kubectl get all,pvc -n pokemon-team-builder
./scripts/smoke-test.sh http://localhost:8080
```

Para rollback para uma tag anterior publicada no GHCR:

```bash
IMAGE_PREFIX="ghcr.io/<owner>" IMAGE_TAG="sha-<commit-anterior>" POSTGRES_PASSWORD="sua-senha" ./scripts/deploy-k8s.sh
```

## Implantação no HashiCorp Nomad

1. Construa as 3 imagens com tag imutável (caso ainda não existam localmente):

```bash
IMAGE_TAG="local-$(git rev-parse --short HEAD)"
docker build --provenance=false -t "pokemon-team-builder/pokemon-service:${IMAGE_TAG}" ./pokemon-service
docker build --provenance=false -t "pokemon-team-builder/team-service:${IMAGE_TAG}" ./team-service
docker build --provenance=false -t "pokemon-team-builder/gateway:${IMAGE_TAG}" ./gateway
```

2. Inicie o agente Nomad em modo de desenvolvimento (em outro terminal):

```bash
sudo nomad agent -dev -bind=0.0.0.0
```

3. Execute o script de deploy idempotente (valida todos os `.nomad.hcl` e implanta na ordem `postgres` → `pokemon-service` → `team-service` → `gateway`):

```bash
POSTGRES_PASSWORD="sua-senha-local" ./scripts/deploy-nomad.sh
```

4. Valide o ambiente:

```bash
nomad job status
./scripts/smoke-test.sh http://localhost:8080
```

## Pipeline CI/CD (GitHub Actions)

O workflow [.github/workflows/ci-cd.yaml](.github/workflows/ci-cd.yaml) executa automaticamente em `pull_request` e `push` para `main`, `master` e `develop`, com permissões mínimas e sem `|| true`:

1. **Testes em paralelo:**
   - `test-pokemon`: Ruff + Pytest do `pokemon-service`.
   - `test-team`: Ruff + Pytest do `team-service` contra um serviço real `postgres:16-alpine` com healthcheck `pg_isready`.
   - `test-gateway`: build do Nginx + renderização do template + `nginx -t`.
2. **Build & Push (`build-and-push`):**
   - Constrói as 3 imagens (`pokemon-service`, `team-service`, `gateway`) com cache GHA e tag imutável `sha-<commit>` (nunca `latest`).
   - Em eventos `push`, autentica com `GITHUB_TOKEN` efêmero (`packages: write`) e publica no **GitHub Container Registry (GHCR)**.
3. **Deploy e validação (`deploy-k8s`):**
   - Sobe um cluster **Kind** usando `infrastructure/kubernetes/kind-config.yaml`, carrega as imagens da build/GHCR, executa `./scripts/deploy-k8s.sh` e valida ponta a ponta com `./scripts/smoke-test.sh http://localhost:8080`.

## Estrutura do repositório

```text
pokemon-team-builder/
├── .github/workflows/ci-cd.yaml
├── gateway/
│   ├── Dockerfile
│   └── templates/default.conf.template
├── pokemon-service/
├── team-service/
├── infrastructure/
│   ├── compose/compose.yaml
│   ├── kubernetes/
│   │   ├── namespace.yaml
│   │   ├── configmap.yaml
│   │   ├── postgres.yaml
│   │   ├── pokemon-service.yaml
│   │   ├── team-service.yaml
│   │   ├── gateway.yaml
│   │   └── kind-config.yaml
│   └── nomad/
│       ├── postgres.nomad.hcl
│       ├── pokemon-service.nomad.hcl
│       ├── team-service.nomad.hcl
│       └── gateway.nomad.hcl
├── scripts/
│   ├── deploy-k8s.sh
│   ├── deploy-nomad.sh
│   └── smoke-test.sh
├── .env.example
├── pyproject.toml
└── README.md
```

---

**Disciplina:** DevOps na Prática — UFLA
**Projeto:** Pokémon Team Builder
**Link di vídeo:** [Pokémon Team Builder](https://youtu.be/se_zdRryYsQ)
