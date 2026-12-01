# Pokémon Team Builder

Plataforma para montagem e análise de equipes Pokémon, desenvolvida utilizando uma arquitetura de microsserviços e integrando informações da [PokéAPI](https://pokeapi.co/).

O projeto tem como objetivo aplicar conceitos de **DevOps, microsserviços, containerização, CI/CD e orquestração de containers**, utilizando Docker, Kubernetes e HashiCorp Nomad.

## Arquitetura

A aplicação será composta por dois microsserviços independentes, um API Gateway e uma API externa.

```mermaid
flowchart TD
    C[Cliente] --> G[API Gateway - Nginx]

    G --> PS[Pokémon Service]
    G --> TS[Team Service]

    PS --> P[PokéAPI]

    TS --> PS
    TS --> DB[(PostgreSQL)]
```

### Microsserviços

| Serviço | Responsabilidade | Tecnologia |
|---|---|---|
| Pokémon Service | Consultar informações dos Pokémon, tipos, habilidades e atributos através da PokéAPI. | Python / FastAPI |
| Team Service | Gerenciar equipes, integrantes e realizar análises de composição. | Python / FastAPI |
| API Gateway | Centralizar as requisições e encaminhá-las aos serviços correspondentes. | Nginx |

### Funcionalidades

- Consulta de Pokémon por nome ou identificador.
- Consulta de tipos, habilidades e atributos.
- Criação e gerenciamento de equipes.
- Adição e remoção de Pokémon das equipes.
- Limite de seis integrantes por equipe.
- Análise de fraquezas, resistências e imunidades.
- Análise da distribuição de atributos das equipes.

## Tecnologias

| Categoria | Tecnologia |
|---|---|
| Linguagem | Python 3.12 |
| Framework | FastAPI |
| Cliente HTTP | HTTPX |
| Validação | Pydantic |
| ORM | SQLAlchemy |
| Migrações | Alembic |
| Banco de dados | PostgreSQL |
| API externa | PokéAPI |
| API Gateway | Nginx |
| Containerização | Docker |
| Ambiente local | Docker Compose |
| CI/CD | GitHub Actions |
| Container Registry | GitHub Container Registry (GHCR) |
| Orquestração | Kubernetes |
| Orquestração adicional | HashiCorp Nomad |
| Testes | Pytest |
| Qualidade de código | Ruff |

## Estrutura do projeto

```text
pokemon-team-builder/
│
├── pokemon-service/
│   ├── app/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── team-service/
│   ├── app/
│   ├── migrations/
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── gateway/
│   ├── Dockerfile
│   └── templates/
│
├── infrastructure/
│   ├── compose/
│   ├── kubernetes/
│   └── nomad/
│
├── scripts/
│
├── .github/
│   └── workflows/
│
├── .env.example
├── .gitignore
└── README.md
```

## Infraestrutura e DevOps

O projeto utilizará diferentes ferramentas para demonstrar o ciclo de desenvolvimento e implantação de uma aplicação baseada em microsserviços.

### Docker e Docker Compose

Os serviços serão containerizados individualmente e poderão ser executados em conjunto utilizando Docker Compose.

O PostgreSQL utilizará volume persistente, enquanto os serviços se comunicarão através de uma rede interna.

### CI/CD — GitHub Actions

O pipeline automatizará as seguintes etapas:

1. Execução de verificações de qualidade.
2. Execução dos testes automatizados.
3. Construção das imagens Docker.
4. Publicação das imagens no GitHub Container Registry.
5. Implantação da aplicação em ambiente Kubernetes.
6. Verificação da disponibilidade dos serviços.

As imagens serão identificadas por tags imutáveis, permitindo rastrear versões e realizar rollback.

### Kubernetes

A aplicação será implantada em um cluster Kubernetes utilizando manifestos declarativos.

Serão utilizados:

- Deployments.
- Services.
- StatefulSet.
- PersistentVolumeClaims.
- ConfigMaps.
- Secrets.
- Health probes.
- Requests e limits de recursos.

### HashiCorp Nomad

Também serão desenvolvidos arquivos de configuração em HCL para implantação dos mesmos microsserviços utilizando o Nomad e seu Docker Driver.

O objetivo é comparar as abordagens de implantação e gerenciamento de containers dos dois orquestradores.

## Execução local

A execução completa utilizando Docker Compose será documentada após a implementação dos serviços.

As instruções de configuração, variáveis de ambiente e inicialização estarão disponíveis nesta seção.

## Documentação

- [PokéAPI — Documentação oficial](https://pokeapi.co/docs/v2)
- [FastAPI — Documentação oficial](https://fastapi.tiangolo.com/)
- [Docker — Documentação oficial](https://docs.docker.com/)
- [Kubernetes — Documentação oficial](https://kubernetes.io/docs/)
- [Nomad — Documentação oficial](https://developer.hashicorp.com/nomad/docs)

## Status

🚧 Projeto em desenvolvimento.

---

**Disciplina:** DevOps na Prática — UFLA  
**Projeto:** Pokémon Team Builder