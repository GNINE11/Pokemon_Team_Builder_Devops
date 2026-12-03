# Team Service — Pokémon Team Builder

Microsserviço responsável pelo gerenciamento de equipes Pokémon, controle das regras de composição e análise defensiva/estatística das equipes.

## Responsabilidade

- Criar, listar, consultar e excluir equipes Pokémon.
- Adicionar e remover integrantes das equipes, validando duplicidade e o limite máximo de 6 Pokémon de forma transacional (`SELECT ... FOR UPDATE`).
- Consultar dados de Pokémon e relações de dano via `pokemon-service` (sem acessar a PokéAPI diretamente).
- Calcular médias dos 6 atributos base e o perfil defensivo (`weaknesses`, `resistances`, `immunities` e `matchups` dos 18 tipos) multiplicando tipos duplos.
- Gerenciar com exclusividade a persistência das equipes no PostgreSQL 16.

## Tecnologias utilizadas

- **Python 3.12**
- **FastAPI** e **Uvicorn** (porta `8002`)
- **SQLAlchemy 2** e **psycopg[binary]**
- **Alembic** (migrações de banco de dados)
- **HTTPX** (comunicação HTTP síncrona com timeout de 3s)
- **Pydantic v2**
- **Pytest** / **pytest-cov** e **Ruff**
- **PostgreSQL 16**

## Dependências

As dependências Python estão declaradas em `team-service/requirements.txt`:

- Aplicação: `fastapi`, `uvicorn`, `httpx`, `pydantic`, `sqlalchemy`, `alembic`, `psycopg[binary]`
- Qualidade e testes: `pytest`, `pytest-cov`, `ruff`

Serviços externos dos quais o `team-service` depende em execução:

- **PostgreSQL 16** (persistência das tabelas `teams` e `team_pokemon`)
- **Pokémon Service** (validação de Pokémon e consulta de atributos/tipos/relações de dano)

## Variáveis de ambiente

Toda a configuração é fornecida via variáveis de ambiente (nenhum segredo hardcoded):

| Variável | Obrigatória | Padrão | Descrição |
|---|---|---|---|
| `DATABASE_URL` | Condicional* | — | URL SQLAlchemy completa (ex.: `postgresql+psycopg://team_app:senha@localhost:5432/teams`). Tem precedência sobre `DATABASE_*`/`POSTGRES_*`. |
| `DATABASE_HOST` / `POSTGRES_HOST` | Condicional* | — | Host do PostgreSQL (`DATABASE_HOST` tem precedência sobre `POSTGRES_HOST`). |
| `DATABASE_PORT` / `POSTGRES_PORT` | Não | `5432` | Porta do PostgreSQL. |
| `POSTGRES_DB` | Condicional* | — | Nome do banco de dados (ex.: `teams`). |
| `POSTGRES_USER` | Condicional* | — | Usuário do PostgreSQL (ex.: `team_app`). |
| `POSTGRES_PASSWORD` | Condicional* | — | Senha do PostgreSQL (obrigatória quando `DATABASE_URL` não é informada). |
| `POKEMON_SERVICE_URL` | Não | `http://pokemon-service:8001` | URL base do Pokémon Service. |
| `POKEMON_SERVICE_TIMEOUT` | Não | `3.0` | Timeout em segundos das chamadas HTTP ao Pokémon Service. |
| `MAX_TEAM_SIZE` | Não | `6` | Limite máximo de integrantes por equipe. |
| `LOG_LEVEL` | Não | `INFO` | Nível de log (`DEBUG`, `INFO`, `WARNING`, `ERROR`) enviado para `stdout`/`stderr`. |
| `TEST_DATABASE_URL` | Não | `sqlite:///:memory:` | Banco utilizado pela suíte de testes (`pytest`). |

\* Informe `DATABASE_URL` **ou** o conjunto `DATABASE_HOST`/`POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER` e `POSTGRES_PASSWORD`.

## Como executar localmente

A partir da raiz do repositório:

```bash
python3.12 -m venv team-service/.venv
source team-service/.venv/bin/activate
pip install -r team-service/requirements.txt
```

Exporte as variáveis de ambiente (exemplo apontando para PostgreSQL e Pokémon Service locais):

```bash
export DATABASE_HOST=127.0.0.1
export DATABASE_PORT=5432
export POSTGRES_DB=teams
export POSTGRES_USER=team_app
export POSTGRES_PASSWORD="<sua-senha>"
export POKEMON_SERVICE_URL=http://127.0.0.1:8001
```

Inicie o servidor Uvicorn a partir do diretório `team-service/`:

```bash
cd team-service
uvicorn app.main:app --host 0.0.0.0 --port 8002 --reload
```

A documentação interativa Swagger estará disponível em `http://localhost:8002/docs`.

## Como executar as migrations

Com o ambiente virtual ativado e as variáveis de conexão definidas, execute a partir de `team-service/`:

```bash
cd team-service
alembic upgrade head
```

Outros comandos úteis:

```bash
alembic current       # verifica a revisão aplicada
alembic downgrade -1  # reverte a última revisão
```

> No container Docker, `entrypoint.sh` executa `alembic upgrade head` antes de iniciar o `uvicorn` via `exec` (PID 1). Para ambientes onde as migrations rodam em um job separado, basta sobrescrever o entrypoint/comando.

## Como executar os testes e lint

A partir da raiz do repositório, com `team-service/.venv` ativado:

```bash
# Lint (Ruff)
ruff check team-service

# Testes com SQLite em memória (padrão)
pytest -v team-service/tests

# Testes de integração com PostgreSQL 16
TEST_DATABASE_URL="postgresql+psycopg://team_app:<senha>@127.0.0.1:5432/teams" \
  pytest -v team-service/tests
```

## Build da imagem Docker

```bash
docker build -t team-service:local ./team-service
```

## Endpoints disponíveis

| Método | Endpoint | Status | Descrição |
|---|---|---|---|
| `POST` | `/api/teams` | `201`, `422` | Cria uma equipe (`name` de 1 a 80 caracteres). |
| `GET` | `/api/teams` | `200`, `422` | Lista equipes paginadas (`limit=20`, `offset=0`) com `count` e `pokemon_count`. |
| `GET` | `/api/teams/{team_id}` | `200`, `404` | Consulta detalhes e integrantes da equipe. |
| `DELETE` | `/api/teams/{team_id}` | `204`, `404` | Exclui uma equipe e seus integrantes em cascata. |
| `POST` | `/api/teams/{team_id}/pokemon` | `201`, `404`, `409`, `422`, `502`, `503` | Adiciona um Pokémon por nome ou ID (`{"pokemon": "charizard"}`). |
| `DELETE` | `/api/teams/{team_id}/pokemon/{pokemon_id}` | `204`, `404` | Remove um integrante da equipe pelo `pokemon_id`. |
| `GET` | `/api/teams/{team_id}/analysis` | `200`, `404`, `502`, `503` | Retorna médias de atributos, fraquezas, resistências, imunidades e matchups dos 18 tipos. |
| `GET` | `/health/live` | `200` | Liveness probe (não consulta banco nem `pokemon-service`). |
| `GET` | `/health/ready` | `200`, `503` | Readiness probe (valida conectividade com o banco via `SELECT 1`). |

### Formato padronizado de erros

Todas as respostas de erro seguem a estrutura:

```json
{
  "error": {
    "code": "TEAM_NOT_FOUND",
    "message": "Equipe não encontrada."
  }
}
```

Principais códigos: `TEAM_NOT_FOUND` (404), `POKEMON_NOT_FOUND` (404), `TEAM_POKEMON_NOT_FOUND` (404), `DUPLICATE_POKEMON` (409), `TEAM_FULL` (409), `VALIDATION_ERROR` (422), `POKEMON_SERVICE_BAD_GATEWAY` (502), `POKEMON_SERVICE_UNAVAILABLE` (503) e `DATABASE_UNAVAILABLE` (503).

## Comunicação com o Pokémon Service

Toda comunicação externa é concentrada em `app/clients/pokemon_client.py` usando `httpx.Client` com timeout padrão de 3 segundos e URL base definida por `POKEMON_SERVICE_URL`:

- `GET /api/pokemon/{identifier}` — valida existência do Pokémon ao adicionar à equipe e obtém `types` e `stats` durante a análise.
- `GET /api/types` — consulta a listagem de tipos disponíveis.
- `GET /api/types/{type_name}` — obtém `damage_relations` (`double_damage_from`, `half_damage_from`, `no_damage_from`) para cálculo dos multiplicadores defensivos, deduplicando consultas repetidas do mesmo tipo dentro de uma mesma análise.

Tratamento de falhas:
- `404` no `pokemon-service` -> `404` (`POKEMON_NOT_FOUND`) ao adicionar Pokémon.
- `502` ou payload inválido -> `502` (`POKEMON_SERVICE_BAD_GATEWAY`).
- Timeout, erro de conexão ou `503`/`5xx` -> `503` (`POKEMON_SERVICE_UNAVAILABLE`).
