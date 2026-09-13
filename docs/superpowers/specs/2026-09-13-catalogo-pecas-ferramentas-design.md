# Catálogo de Peças e Ferramentas — Design do Schema (Postgres)

Data: 2026-09-13
Status: Aguardando revisão do usuário

## Contexto

Este é o primeiro de quatro subsistemas planejados para evoluir o projeto
de "só scanner K-Line" para "scanner + assistente conversacional" (ver
[docs/ideia-assistente-multiagente-rag.md](../../ideia-assistente-multiagente-rag.md)
para a visão completa e o registro de pesquisa que levou a estas decisões).

Os quatro subsistemas, em ordem de dependência:

1. **Catálogo de peças e ferramentas** (este documento) — fundação, sem IA.
2. Geração de vídeo (adiado — depende de decisão de orçamento/fornecedor).
3. Base RAG sobre o catálogo.
4. Chat multiagente (LangGraph) consumindo a base RAG.

Este documento cobre **só o subsistema 1**: o schema do banco que vai
guardar peças e ferramentas dos veículos já mapeados em
`astra_kline/vehicles.py` (`astra_g`, `corsa_c`, `vectra_b`).

## Decisões já confirmadas com o usuário

- **Banco:** Postgres (não SQLite) — mesmo rodando local durante o
  desenvolvimento, já é o banco final, evitando etapa de migração depois.
- **Acesso:** local por enquanto; a estrutura nasce pronta para expor via
  API na web mais adiante (API é a *próxima* etapa, não desta fase).
- **Peça é específica de um veículo.** Mesmo quando a peça física é
  idêntica entre dois carros, não há deduplicação no catálogo — cada carro
  tem seu próprio registro de peça. Cruzamento entre veículos ("essa peça
  também serve no Corsa C") é responsabilidade de uma camada futura
  (RAG/grafo), não do catálogo base.
- **Ferramenta é compartilhada (global).** Uma ferramenta existe uma única
  vez na tabela `tools`, independente de quantas peças ou veículos ela
  atende — porque uma mesma chave pode servir várias peças, inclusive de
  carros diferentes.
- **Relação peça↔ferramenta é muitos-para-muitos**, resolvida por uma
  tabela de ligação (`part_tools`), não por FK direto em nenhuma das duas
  tabelas.
- **Ritmo:** só o schema + primeira carga de dados nesta etapa. A API
  (FastAPI) fica para depois, como etapa separada.

## Objetivo desta etapa

Criar, via Docker (aproveitando o `docker-compose.yml` já existente no
projeto), um serviço Postgres com um schema que represente:

- Os veículos já conhecidos pelo projeto.
- As peças de cada veículo (uma peça pertence a exatamente um veículo).
- As ferramentas (compartilhadas entre veículos e peças).
- Quais ferramentas cada peça exige (relação N:N).

E popular esse banco com os dados que já temos mapeados hoje (mesmo que
seja pouco — o objetivo aqui é a estrutura funcionar, não ter o catálogo
completo).

Fora de escopo nesta etapa: API HTTP, RAG, chat, geração de vídeo,
qualquer coisa de IA. Também fora de escopo: passo a passo de
procedimento/instalação como dado estruturado (fica para quando o RAG
entrar — por ora as tabelas guardam só os atributos da peça/ferramenta em
si, não o "como fazer").

## Schema proposto

```sql
CREATE TABLE vehicles (
    id              SERIAL PRIMARY KEY,
    slug            VARCHAR(50) UNIQUE NOT NULL,   -- 'astra_g', 'corsa_c', 'vectra_b'
    display_name    VARCHAR(200) NOT NULL          -- 'Chevrolet/Opel Astra G (2001)'
);

CREATE TABLE parts (
    id              SERIAL PRIMARY KEY,
    vehicle_id      INTEGER NOT NULL REFERENCES vehicles(id),
    name            VARCHAR(200) NOT NULL,
    part_code       VARCHAR(100),                  -- código original da peça (fabricante)
    weight_kg       NUMERIC(10, 3),
    size_description VARCHAR(200),                 -- texto livre por ora (ex.: "M10 x 25mm")
    category        VARCHAR(100),                  -- ex.: 'motor', 'freios', 'suspensao'
    notes           TEXT
);

CREATE TABLE tools (
    id              SERIAL PRIMARY KEY,
    name            VARCHAR(200) NOT NULL,
    tool_code       VARCHAR(100),
    size_description VARCHAR(200),                 -- ex.: '10mm', 'Phillips #2'
    tool_type       VARCHAR(100),                  -- ex.: 'chave de soquete', 'chave de fenda'
    notes           TEXT
);

CREATE TABLE part_tools (
    part_id         INTEGER NOT NULL REFERENCES parts(id),
    tool_id         INTEGER NOT NULL REFERENCES tools(id),
    PRIMARY KEY (part_id, tool_id)
);
```

**Notas de design:**

- `slug` em `vehicles` espelha as chaves já usadas em
  `VEHICLE_PROFILES` (`astra_kline/vehicles.py`), para facilitar
  cruzamento futuro entre o catálogo e o código de diagnóstico existente
  (ex.: ligar uma peça ao DTC que ela resolve).
- Os campos de `parts`/`tools` cobrem o que foi pedido explicitamente
  (nome, peso, código, tamanho) mais `category`/`tool_type` e `notes`,
  que são baixo risco de adicionar agora e evitam um campo "outros"
  bagunçado depois — mas nenhum campo aqui é definitivo; adicionar coluna
  depois é barato em Postgres (`ALTER TABLE`), então não é uma decisão que
  trava o projeto se algo faltar.
- `part_tools` não tem colunas extras (ex.: quantidade, ordem no
  procedimento) por enquanto — YAGNI: adicionamos quando houver um caso de
  uso concreto pedindo isso.

## Infraestrutura de execução

- Adicionar um serviço `postgres` ao `docker-compose.yml` existente
  (imagem oficial `postgres`, volume nomeado para persistência, porta
  exposta só localmente).
- Scripts de criação de schema como migrations simples (SQL puro nesta
  etapa — sem framework de migration ainda, já que é a primeira versão do
  schema; considerar Alembic quando o schema começar a evoluir com
  frequência).

## Testes

Seguindo a disciplina de TDD já usada no restante do projeto: testes de
integração que sobem o Postgres (via `docker compose`), aplicam o schema,
inserem um veículo + peça + ferramenta + vínculo, e verificam que as
constraints (FK, PK composta em `part_tools`) se comportam como esperado
(ex.: não deixa inserir peça com `vehicle_id` inexistente).

## Próximos passos (fora desta etapa)

1. Popular o catálogo com dados reais dos 3 veículos.
2. API (FastAPI) por cima deste schema.
3. Base RAG indexando o catálogo.
4. Chat multiagente.
