# Catálogo de Peças e Ferramentas — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Criar, via Postgres (Docker), o schema relacional que guarda peças
e ferramentas dos veículos já conhecidos pelo projeto (`astra_g`,
`corsa_c`, `vectra_b`), com a relação muitos-para-muitos entre peça e
ferramenta corretamente modelada, e popular a tabela de veículos a partir
do `astra_kline/vehicles.py` existente.

**Architecture:** Pacote Python novo `catalog/`, independente de
`astra_kline/` (só lê `VEHICLE_PROFILES` de lá pra popular `vehicles`).
Postgres roda via `docker-compose.yml` (serviço novo `postgres`), acessado
via `psycopg2` com parâmetros de conexão vindos de variáveis de ambiente
(defaults locais), para que apontar pra um banco remoto no futuro seja só
mudança de configuração. Schema aplicado via SQL puro (`catalog/schema.sql`),
sem framework de migration nesta fase.

**Tech Stack:** Python 3.12, Postgres 16 (Docker), psycopg2-binary, pytest
(testes de integração reais contra o Postgres, sem mocks).

**Spec:** [docs/superpowers/specs/2026-09-13-catalogo-pecas-ferramentas-design.md](../specs/2026-09-13-catalogo-pecas-ferramentas-design.md)

## Global Constraints

- Peça pertence a exatamente um veículo (`parts.vehicle_id NOT NULL`); sem deduplicação entre veículos nesta fase.
- Ferramenta é global/compartilhada (tabela `tools` não tem `vehicle_id`).
- Relação peça↔ferramenta é N:N via tabela `part_tools` com chave primária composta `(part_id, tool_id)`.
- Sem API HTTP, sem RAG, sem chat, sem geração de vídeo nesta fase — só schema + carga inicial de veículos.
- Todos os testes desta fase são de integração real contra Postgres (sem mock de banco) — precisam do container `postgres` do `docker-compose.yml` rodando.

---

### Task 1: Serviço Postgres no Docker Compose + driver Python

**Files:**
- Modify: `docker-compose.yml`
- Modify: `requirements.txt`

**Interfaces:**
- Produces: um Postgres acessível em `localhost:5432`, banco `astra_catalog`, usuário/senha `astra`/`astra` — usado por todas as tasks seguintes.

- [ ] **Step 1: Adicionar o serviço `postgres` ao `docker-compose.yml`**

Conteúdo final do arquivo (adiciona o serviço `postgres` e um volume nomeado ao que já existe):

```yaml
services:
  astra:
    build:
      context: .
      dockerfile: docker/Dockerfile
    volumes:
      - .:/app
    working_dir: /app

  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: astra
      POSTGRES_PASSWORD: astra
      POSTGRES_DB: astra_catalog
    ports:
      - "5432:5432"
    volumes:
      - astra_catalog_data:/var/lib/postgresql/data

volumes:
  astra_catalog_data:
```

- [ ] **Step 2: Adicionar o driver Postgres ao `requirements.txt`**

Conteúdo final do arquivo:

```
pyserial>=3.5
pytest>=8.0
customtkinter>=5.2
psycopg2-binary>=2.9
```

- [ ] **Step 3: Instalar a dependência nova**

Run: `pip install -r requirements.txt`
Expected: `psycopg2-binary` instalado sem erro.

- [ ] **Step 4: Subir o Postgres e verificar que está saudável**

Run: `docker compose up -d postgres`
Run: `docker compose ps`
Expected: serviço `postgres` com status `Up` (ou `running`/`healthy`).

Run (verificação de conexão de verdade):
```bash
docker compose exec postgres psql -U astra -d astra_catalog -c "SELECT 1;"
```
Expected: retorna uma linha com `1`, sem erro de autenticação/conexão.

- [ ] **Step 5: Commit**

```bash
git add docker-compose.yml requirements.txt
git commit -m "feat: adiciona servico Postgres ao docker-compose para o catalogo de pecas"
```

---

### Task 2: Schema do catálogo + aplicação idempotente

**Files:**
- Create: `catalog/__init__.py`
- Create: `catalog/db.py`
- Create: `catalog/schema.sql`
- Create: `catalog/apply_schema.py`
- Modify: `conftest.py`
- Test: `tests/test_catalog_schema.py`

**Interfaces:**
- Consumes: Postgres rodando em `localhost:5432` (Task 1).
- Produces:
  - `catalog.db.get_connection() -> psycopg2.extensions.connection`
  - `catalog.apply_schema.apply_schema(conn) -> None`
  - fixture pytest `db_connection` (session-scoped, em `conftest.py`)
  - fixture pytest `clean_catalog_schema` (function-scoped, em `conftest.py`) — usada por todas as tasks de teste seguintes.

- [ ] **Step 1: Adicionar as fixtures de banco ao `conftest.py`**

Adicionar ao final de `conftest.py` (mantendo o conteúdo já existente):

```python
import psycopg2


@pytest.fixture(scope="session")
def db_connection():
    from catalog.db import get_connection

    try:
        conn = get_connection()
    except psycopg2.OperationalError as err:
        pytest.skip(
            "Postgres nao disponivel -- rode 'docker compose up -d postgres' "
            f"antes de rodar os testes de catalogo: {err}"
        )
    yield conn
    conn.close()


@pytest.fixture
def clean_catalog_schema(db_connection):
    from catalog.apply_schema import apply_schema

    with db_connection.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS part_tools, parts, tools, vehicles CASCADE")
    db_connection.commit()
    apply_schema(db_connection)
    yield db_connection
```

- [ ] **Step 2: Escrever o teste que falha (ainda não existe `catalog/`)**

Create `tests/test_catalog_schema.py`:

```python
def test_apply_schema_creates_four_tables(clean_catalog_schema):
    with clean_catalog_schema.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'"
        )
        tables = {row[0] for row in cur.fetchall()}
    assert {"vehicles", "parts", "tools", "part_tools"} <= tables
```

- [ ] **Step 3: Rodar o teste e confirmar que falha**

Run: `pytest tests/test_catalog_schema.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'catalog'` (o fixture `clean_catalog_schema` tenta importar `catalog.apply_schema`, que ainda não existe).

- [ ] **Step 4: Criar o pacote `catalog/` com o schema SQL**

Create `catalog/__init__.py` (vazio):

```python
```

Create `catalog/schema.sql`:

```sql
CREATE TABLE IF NOT EXISTS vehicles (
    id              SERIAL PRIMARY KEY,
    slug            VARCHAR(50) UNIQUE NOT NULL,
    display_name    VARCHAR(200) NOT NULL
);

CREATE TABLE IF NOT EXISTS parts (
    id                  SERIAL PRIMARY KEY,
    vehicle_id          INTEGER NOT NULL REFERENCES vehicles(id),
    name                VARCHAR(200) NOT NULL,
    part_code           VARCHAR(100),
    weight_kg           NUMERIC(10, 3),
    size_description    VARCHAR(200),
    category            VARCHAR(100),
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS tools (
    id                  SERIAL PRIMARY KEY,
    name                VARCHAR(200) NOT NULL,
    tool_code           VARCHAR(100),
    size_description    VARCHAR(200),
    tool_type           VARCHAR(100),
    notes               TEXT
);

CREATE TABLE IF NOT EXISTS part_tools (
    part_id     INTEGER NOT NULL REFERENCES parts(id),
    tool_id     INTEGER NOT NULL REFERENCES tools(id),
    PRIMARY KEY (part_id, tool_id)
);
```

Create `catalog/db.py`:

```python
"""
Conexao com o banco Postgres do catalogo de pecas/ferramentas. Le
parametros de variaveis de ambiente (com defaults que batem com o servico
`postgres` do docker-compose.yml), para que trocar de banco local por um
banco remoto na web mais adiante seja so uma mudanca de configuracao, sem
tocar no codigo que usa a conexao.
"""
import os

import psycopg2


def get_connection():
    return psycopg2.connect(
        host=os.environ.get("CATALOG_DB_HOST", "localhost"),
        port=os.environ.get("CATALOG_DB_PORT", "5432"),
        dbname=os.environ.get("CATALOG_DB_NAME", "astra_catalog"),
        user=os.environ.get("CATALOG_DB_USER", "astra"),
        password=os.environ.get("CATALOG_DB_PASSWORD", "astra"),
    )
```

Create `catalog/apply_schema.py`:

```python
"""
Aplica o schema do catalogo de pecas/ferramentas num banco Postgres.
Idempotente (usa CREATE TABLE IF NOT EXISTS) -- pode rodar varias vezes
sem erro.
"""
from pathlib import Path

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def apply_schema(conn) -> None:
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with conn.cursor() as cur:
        cur.execute(schema_sql)
    conn.commit()
```

- [ ] **Step 5: Rodar o teste de novo e confirmar que passa**

Run: `pytest tests/test_catalog_schema.py -v`
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add catalog/ conftest.py tests/test_catalog_schema.py
git commit -m "feat: schema inicial do catalogo (vehicles, parts, tools, part_tools)"
```

---

### Task 3: Constraints de integridade (FK e chave composta)

**Files:**
- Test: `tests/test_catalog_schema.py` (adiciona testes ao arquivo criado na Task 2)

**Interfaces:**
- Consumes: fixture `clean_catalog_schema` (Task 2).

- [ ] **Step 1: Escrever o teste de inserção completa (peça + ferramenta + vínculo)**

Adicionar a `tests/test_catalog_schema.py`:

```python
def test_can_insert_vehicle_part_tool_and_link(clean_catalog_schema):
    conn = clean_catalog_schema
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO vehicles (slug, display_name) VALUES (%s, %s) RETURNING id",
            ("astra_g", "Chevrolet/Opel Astra G (2001)"),
        )
        vehicle_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO parts (vehicle_id, name, part_code, weight_kg, size_description, category) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (vehicle_id, "Vela de ignicao", "12345-VELA", 0.05, "14mm", "motor"),
        )
        part_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO tools (name, tool_code, size_description, tool_type) "
            "VALUES (%s, %s, %s, %s) RETURNING id",
            ("Chave de vela", "TOOL-14MM", "14mm", "chave de soquete"),
        )
        tool_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
            (part_id, tool_id),
        )
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT p.name, t.name FROM part_tools pt "
            "JOIN parts p ON p.id = pt.part_id "
            "JOIN tools t ON t.id = pt.tool_id"
        )
        row = cur.fetchone()

    assert row == ("Vela de ignicao", "Chave de vela")
```

- [ ] **Step 2: Rodar e confirmar que passa**

Run: `pytest tests/test_catalog_schema.py::test_can_insert_vehicle_part_tool_and_link -v`
Expected: PASS (o schema da Task 2 já suporta isso — este teste documenta o fluxo completo de inserção).

- [ ] **Step 3: Escrever o teste de violação de FK (peça com veículo inexistente)**

Adicionar a `tests/test_catalog_schema.py`:

```python
def test_part_requires_valid_vehicle_id(clean_catalog_schema):
    import psycopg2

    conn = clean_catalog_schema
    with pytest.raises(psycopg2.errors.ForeignKeyViolation):
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO parts (vehicle_id, name) VALUES (%s, %s)",
                (999999, "Peca orfa"),
            )
    conn.rollback()
```

Adicionar `import pytest` no topo do arquivo se ainda não estiver lá.

- [ ] **Step 4: Rodar e confirmar que passa**

Run: `pytest tests/test_catalog_schema.py::test_part_requires_valid_vehicle_id -v`
Expected: PASS

- [ ] **Step 5: Escrever o teste de violação de chave composta (vínculo duplicado)**

Adicionar a `tests/test_catalog_schema.py`:

```python
def test_part_tools_rejects_duplicate_pair(clean_catalog_schema):
    import psycopg2

    conn = clean_catalog_schema
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO vehicles (slug, display_name) VALUES (%s, %s) RETURNING id",
            ("astra_g", "Chevrolet/Opel Astra G (2001)"),
        )
        vehicle_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO parts (vehicle_id, name) VALUES (%s, %s) RETURNING id",
            (vehicle_id, "Peca X"),
        )
        part_id = cur.fetchone()[0]
        cur.execute("INSERT INTO tools (name) VALUES (%s) RETURNING id", ("Ferramenta Y",))
        tool_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
            (part_id, tool_id),
        )
    conn.commit()

    with pytest.raises(psycopg2.errors.UniqueViolation):
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
                (part_id, tool_id),
            )
    conn.rollback()
```

- [ ] **Step 6: Rodar toda a suíte do arquivo e confirmar que passa**

Run: `pytest tests/test_catalog_schema.py -v`
Expected: 4 passed (os 2 testes da Task 2+3 anteriores continuam passando).

- [ ] **Step 7: Commit**

```bash
git add tests/test_catalog_schema.py
git commit -m "test: cobre constraints de FK e chave composta do catalogo"
```

---

### Task 4: Popular `vehicles` a partir de `astra_kline/vehicles.py`

**Files:**
- Create: `catalog/seed.py`
- Test: `tests/test_catalog_seed.py`

**Interfaces:**
- Consumes:
  - `astra_kline.vehicles.VEHICLE_PROFILES` (dict existente, já usado por `main.py`/`gui/app.py`)
  - fixture `clean_catalog_schema` (Task 2)
- Produces: `catalog.seed.seed_vehicles(conn) -> None`

- [ ] **Step 1: Escrever o teste que falha (`catalog.seed` ainda não existe)**

Create `tests/test_catalog_seed.py`:

```python
from astra_kline.vehicles import VEHICLE_PROFILES


def test_seed_vehicles_inserts_all_three_and_is_idempotent(clean_catalog_schema):
    from catalog.seed import seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_vehicles(conn)  # roda 2x de proposito, para provar idempotencia

    with conn.cursor() as cur:
        cur.execute("SELECT slug, display_name FROM vehicles ORDER BY slug")
        rows = cur.fetchall()

    expected = sorted(
        (profile.name, profile.display_name) for profile in VEHICLE_PROFILES.values()
    )
    assert rows == expected
```

- [ ] **Step 2: Rodar e confirmar que falha**

Run: `pytest tests/test_catalog_seed.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'catalog.seed'`

- [ ] **Step 3: Implementar `catalog/seed.py`**

Create `catalog/seed.py`:

```python
"""
Popula a tabela `vehicles` a partir dos perfis ja conhecidos em
astra_kline/vehicles.py, para que o catalogo comece alinhado com os
veiculos que o scanner ja sabe diagnosticar. Idempotente: rodar mais de
uma vez nao cria duplicata (ON CONFLICT DO NOTHING na chave unica `slug`).
"""
from astra_kline.vehicles import VEHICLE_PROFILES


def seed_vehicles(conn) -> None:
    with conn.cursor() as cur:
        for profile in VEHICLE_PROFILES.values():
            cur.execute(
                """
                INSERT INTO vehicles (slug, display_name)
                VALUES (%s, %s)
                ON CONFLICT (slug) DO NOTHING
                """,
                (profile.name, profile.display_name),
            )
    conn.commit()
```

- [ ] **Step 4: Rodar e confirmar que passa**

Run: `pytest tests/test_catalog_seed.py -v`
Expected: PASS

- [ ] **Step 5: Rodar a suíte completa do projeto pra garantir que nada quebrou**

Run: `pytest -v`
Expected: todos os testes (os já existentes de `astra_kline`/`gui` + os novos de `catalog`) passam.

- [ ] **Step 6: Commit**

```bash
git add catalog/seed.py tests/test_catalog_seed.py
git commit -m "feat: popula vehicles a partir de astra_kline/vehicles.py"
```

---

## Depois deste plano

Com o schema criado, testado e populado com os veículos, os próximos
passos (fora deste plano, cada um merece seu próprio ciclo
spec → plano → implementação) são:

1. Popular `parts`/`tools`/`part_tools` com dados reais catalogados manualmente.
2. API (FastAPI) por cima deste schema.
3. Base RAG indexando o catálogo.
4. Chat multiagente (LangGraph).
