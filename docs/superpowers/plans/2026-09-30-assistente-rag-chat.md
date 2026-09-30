# Assistente Conversacional (RAG + Chat) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Um agente local (Qwen3 via Ollama + LangGraph) que responde perguntas
em português sobre o catálogo de peças/ferramentas (`catalog/`), buscando por
similaridade semântica (ChromaDB) e citando só dados reais do Postgres —
acessível por uma janela nova na GUI existente.

**Architecture:** Pacote novo `assistant/`, em camadas (cada uma só conhece a
de baixo): `embeddings.py` (Ollama `nomic-embed-text`) → `vector_store.py`
(ChromaDB: indexar e buscar) → `agent.py` (LangGraph `create_react_agent` +
`ChatOllama("qwen3:8b")` + 1 ferramenta `buscar_catalogo`). GUI: janela nova
`gui/assistant_window.py`, seguindo o mesmo padrão de `gui/reference.py`
(`Toplevel` aberto por um botão), não uma aba/tabview nova — é o padrão já
estabelecido no projeto pra "funcionalidade extra em janela própria".

**Tech Stack:** Python, `langgraph`, `langchain-ollama`, `langchain-core`,
`chromadb`, `ollama` (cliente Python), Postgres (`catalog/db.py`, já existe),
CustomTkinter (GUI, já existe).

**Spec:** [docs/superpowers/specs/2026-09-30-assistente-rag-chat-design.md](../specs/2026-09-30-assistente-rag-chat-design.md)

## Global Constraints

- Modelo de linguagem: `qwen3:8b` via Ollama (local, sem custo de API).
- Modelo de embedding: `nomic-embed-text` via Ollama (local, sem custo).
- Chroma nunca é fonte de verdade — só guarda vetor + ID; dado completo
  (preço, código, ferramentas) sempre vem fresco do Postgres na hora de
  responder.
- Agente responde só com base no que a ferramenta `buscar_catalogo`
  retornar; nunca inventa peça/preço fora do catálogo.
- Sem sincronização automática Postgres → ChromaDB nesta etapa — reindexar
  é uma chamada manual (`index_catalog`).
- Testes que precisam de Postgres real: pulados automaticamente se
  `docker compose up -d postgres` não tiver rodado (fixture `db_connection`
  já existente em `conftest.py`). Testes que precisam de Ollama real:
  pulados automaticamente se o Ollama não estiver rodando ou os modelos
  não tiverem sido baixados (nova fixture nesta plano).

---

### Task 1: Dependências + `assistant/embeddings.py`

**Files:**
- Modify: `requirements.txt`
- Create: `assistant/__init__.py`
- Create: `assistant/embeddings.py`
- Test: `tests/test_assistant_embeddings.py`

**Interfaces:**
- Produces: `assistant.embeddings.embed(text: str) -> list[float]`

- [ ] **Step 1: Adicionar as dependências novas ao `requirements.txt`**

Conteúdo final do arquivo:

```
pyserial>=3.5
pytest>=8.0
customtkinter>=5.2
psycopg[binary]>=3.1
langgraph>=0.2
langchain-ollama>=0.2
langchain-core>=0.3
chromadb>=0.5
ollama>=0.4
```

- [ ] **Step 2: Instalar as dependências novas**

Run: `pip install -r requirements.txt`
Expected: instala sem erro (pode demorar — `chromadb` tem dependências pesadas como `onnxruntime`).

- [ ] **Step 3: Escrever o teste que falha (`assistant/` ainda não existe)**

Create `tests/test_assistant_embeddings.py`:

```python
from unittest.mock import patch


def test_embed_calls_ollama_with_nomic_embed_text_and_returns_vector():
    from assistant.embeddings import embed

    fake_response = {"embedding": [0.1, 0.2, 0.3]}
    with patch("assistant.embeddings.ollama.embeddings", return_value=fake_response) as mock_embed:
        result = embed("vela de ignicao")

    assert result == [0.1, 0.2, 0.3]
    mock_embed.assert_called_once_with(model="nomic-embed-text", prompt="vela de ignicao")
```

- [ ] **Step 4: Rodar o teste e confirmar que falha**

Run: `pytest tests/test_assistant_embeddings.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'assistant'`

- [ ] **Step 5: Criar o pacote `assistant/` com `embeddings.py`**

Create `assistant/__init__.py` (vazio):

```python
```

Create `assistant/embeddings.py`:

```python
"""
Geracao de embeddings via Ollama (modelo nomic-embed-text), local e sem
custo de API. Usado por assistant/vector_store.py para indexar e buscar
no catalogo por similaridade semantica.
"""
import ollama


def embed(text: str) -> list[float]:
    response = ollama.embeddings(model="nomic-embed-text", prompt=text)
    return response["embedding"]
```

- [ ] **Step 6: Rodar o teste e confirmar que passa**

Run: `pytest tests/test_assistant_embeddings.py -v`
Expected: PASS

- [ ] **Step 7: Commit**

```bash
git add requirements.txt assistant/__init__.py assistant/embeddings.py tests/test_assistant_embeddings.py
git commit -m "feat: adiciona assistant/embeddings.py (Ollama nomic-embed-text)"
```

---

### Task 2: `assistant/vector_store.py` (indexar e buscar no ChromaDB)

**Files:**
- Create: `assistant/vector_store.py`
- Test: `tests/test_assistant_vector_store.py`

**Interfaces:**
- Consumes: `catalog.db.get_connection()`, schema `parts`/`tools`/`part_tools` (já existem)
- Produces:
  - `assistant.vector_store.get_chroma_client(path: str = "chroma_data") -> chromadb.ClientAPI`
  - `assistant.vector_store.index_catalog(conn, chroma_client, embed_fn=embed) -> int`
  - `assistant.vector_store.search(chroma_client, query: str, embed_fn=embed, top_k: int = 5) -> list[int]`

- [ ] **Step 1: Escrever o teste que falha**

Create `tests/test_assistant_vector_store.py`:

```python
import chromadb
import pytest


def _fake_embed_factory(known: dict[str, list[float]], default: list[float]):
    """Embedding falso e deterministico: retorna o vetor conhecido pro
    texto exato, ou `default` pra qualquer outro -- suficiente pra testar
    a logica de indexacao/busca sem precisar do Ollama rodando."""

    def _embed(text: str) -> list[float]:
        return known.get(text, default)

    return _embed


def test_index_catalog_indexes_all_parts_for_astra_g(clean_catalog_schema):
    from catalog.seed import seed_sample_parts, seed_vehicles
    from assistant.vector_store import index_catalog

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    chroma_client = chromadb.EphemeralClient()
    fake_embed = _fake_embed_factory(known={}, default=[0.0, 0.0, 0.0])

    count = index_catalog(conn, chroma_client, embed_fn=fake_embed)

    assert count == 25  # total de pecas do astra_g cadastradas em catalog/seed.py


def test_index_catalog_is_idempotent(clean_catalog_schema):
    from catalog.seed import seed_sample_parts, seed_vehicles
    from assistant.vector_store import index_catalog

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    chroma_client = chromadb.EphemeralClient()
    fake_embed = _fake_embed_factory(known={}, default=[0.0, 0.0, 0.0])

    index_catalog(conn, chroma_client, embed_fn=fake_embed)
    count_second_run = index_catalog(conn, chroma_client, embed_fn=fake_embed)

    assert count_second_run == 25  # reindexa do zero, nao duplica


def test_search_returns_the_closest_part_by_embedding(clean_catalog_schema):
    from catalog.seed import seed_sample_parts, seed_vehicles
    from catalog.db import get_connection  # noqa: F401 (so pra clareza do teste)
    from assistant.vector_store import index_catalog, search

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    with conn.cursor() as cur:
        cur.execute("SELECT id FROM parts WHERE name = 'Vela de ignicao'")
        vela_id = cur.fetchone()[0]
        cur.execute("SELECT id FROM parts WHERE name = 'Filtro de oleo'")
        filtro_id = cur.fetchone()[0]

    # embeddings falsos, deterministicos: cada peca "mora" num canto do
    # espaco vetorial; a query busca o canto da vela.
    known = {
        "Vela de ignicao motor 16mm": [1.0, 0.0, 0.0],
        "Filtro de oleo motor": [0.0, 1.0, 0.0],
        "vela do carro": [1.0, 0.0, 0.0],  # a query, propositalmente igual ao vetor da vela
    }
    fake_embed = _fake_embed_factory(known=known, default=[0.0, 0.0, 0.01])

    chroma_client = chromadb.EphemeralClient()
    index_catalog(conn, chroma_client, embed_fn=fake_embed)

    result_ids = search(chroma_client, "vela do carro", embed_fn=fake_embed, top_k=1)

    assert result_ids == [vela_id]
    assert filtro_id not in result_ids
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `pytest tests/test_assistant_vector_store.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'assistant.vector_store'`
(precisa do Postgres rodando — `docker compose up -d postgres` — senão os
testes são pulados em vez de falhar; nesse caso suba o Postgres primeiro.)

- [ ] **Step 3: Implementar `assistant/vector_store.py`**

Create `assistant/vector_store.py`:

```python
"""
Indexacao e busca por similaridade semantica sobre o catalogo de
pecas/ferramentas, usando ChromaDB. O Chroma nunca e fonte de verdade --
so guarda o vetor de embedding e o id da peca (parts.id); o dado completo
(preco, codigo, ferramentas) sempre vem fresco do Postgres.
"""
import chromadb

from assistant.embeddings import embed

COLLECTION_NAME = "catalogo_pecas"


def get_chroma_client(path: str = "chroma_data"):
    """Cliente Chroma persistente em disco, pra uso real (nao em testes,
    que usam chromadb.EphemeralClient() direto, em memoria)."""
    return chromadb.PersistentClient(path=path)


def _text_for_part(cur, part_id: int, name: str, category: str | None, notes: str | None) -> str:
    cur.execute(
        """
        SELECT t.name FROM part_tools pt
        JOIN tools t ON t.id = pt.tool_id
        WHERE pt.part_id = %s
        """,
        (part_id,),
    )
    tool_names = [row[0] for row in cur.fetchall()]
    parts_of_text = [name, category or "", notes or "", " ".join(tool_names)]
    return " ".join(p for p in parts_of_text if p)


def index_catalog(conn, chroma_client, embed_fn=embed) -> int:
    """
    Le todas as pecas do Postgres, gera o embedding do texto combinado
    (nome + categoria + notas + ferramentas) de cada uma, e reconstroi a
    colecao Chroma do zero. Retorna quantas pecas foram indexadas.
    """
    try:
        chroma_client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass  # colecao ainda nao existia -- nao ha o que apagar
    collection = chroma_client.create_collection(COLLECTION_NAME)

    with conn.cursor() as cur:
        cur.execute("SELECT id, name, category, notes FROM parts")
        rows = cur.fetchall()

        ids: list[str] = []
        embeddings: list[list[float]] = []
        for part_id, name, category, notes in rows:
            text = _text_for_part(cur, part_id, name, category, notes)
            ids.append(str(part_id))
            embeddings.append(embed_fn(text))

    if ids:
        collection.add(ids=ids, embeddings=embeddings)
    return len(ids)


def search(chroma_client, query: str, embed_fn=embed, top_k: int = 5) -> list[int]:
    """
    Embeda `query` e retorna os `top_k` ids de peca (parts.id) mais
    similares, ordenados do mais pro menos similar.
    """
    collection = chroma_client.get_collection(COLLECTION_NAME)
    query_embedding = embed_fn(query)
    results = collection.query(query_embeddings=[query_embedding], n_results=top_k)
    return [int(part_id) for part_id in results["ids"][0]]
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_assistant_vector_store.py -v`
Expected: 3 passed

- [ ] **Step 5: Commit**

```bash
git add assistant/vector_store.py tests/test_assistant_vector_store.py
git commit -m "feat: indexacao e busca semantica do catalogo via ChromaDB"
```

---

### Task 3: `assistant/agent.py` (LangGraph + Qwen3 + ferramenta buscar_catalogo)

**Files:**
- Create: `assistant/agent.py`
- Modify: `conftest.py`
- Test: `tests/test_assistant_agent.py`

**Interfaces:**
- Consumes: `assistant.vector_store.search`, `catalog.db.get_connection`
- Produces: `assistant.agent.ask(question: str) -> str`, fixture pytest `ollama_available` (session-scoped, em `conftest.py`)

- [ ] **Step 1: Adicionar a fixture de disponibilidade do Ollama ao `conftest.py`**

Adicionar ao final de `conftest.py`:

```python
@pytest.fixture(scope="session")
def ollama_available():
    import ollama as ollama_client

    try:
        models = {m["model"] for m in ollama_client.list()["models"]}
    except Exception as err:
        pytest.skip(f"Ollama nao esta rodando: {err}")

    required = {"qwen3:8b", "nomic-embed-text:latest"}
    missing = required - models
    if missing:
        pytest.skip(
            f"Modelos do Ollama faltando: {missing}. Rode 'ollama pull <modelo>' pra cada um."
        )
```

- [ ] **Step 2: Escrever o teste que falha**

Create `tests/test_assistant_agent.py`:

```python
def test_ask_answers_using_real_catalog_data(ollama_available, clean_catalog_schema, tmp_path):
    from unittest.mock import patch

    from catalog.seed import seed_sample_parts, seed_vehicles
    from assistant import vector_store
    from assistant.agent import ask

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    # `assistant.agent` chama `vector_store.get_chroma_client()` (sem
    # argumento, path padrao "chroma_data"). O teste aponta isso pra uma
    # pasta temporaria, pra nao escrever no chroma_data/ real do projeto
    # nem depender de indexacao anterior.
    temp_client = vector_store.get_chroma_client(path=str(tmp_path))
    vector_store.index_catalog(conn, temp_client)

    with patch("assistant.agent.vector_store.get_chroma_client", return_value=temp_client):
        answer = ask("qual o codigo da vela de ignicao do astra g?")

    assert "95519058" in answer
```

- [ ] **Step 3: Rodar o teste e confirmar que falha**

Run: `pytest tests/test_assistant_agent.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'assistant.agent'` (ou pulado, se o Ollama/modelos ainda nao estiverem prontos nesta maquina — nesse caso, rode `ollama pull qwen3:8b` e `ollama pull nomic-embed-text` antes de continuar).

- [ ] **Step 4: Implementar `assistant/agent.py`**

Create `assistant/agent.py`:

```python
"""
Agente conversacional: recebe uma pergunta em portugues sobre o catalogo
de pecas/ferramentas e responde citando so dados reais do Postgres,
buscados por similaridade semantica (ChromaDB). Usa LangGraph
(create_react_agent, loop ReAct de 1 ferramenta so) + Qwen3 local via
Ollama -- sem custo de API, sem chave.
"""
from langchain_core.tools import tool
from langchain_ollama import ChatOllama
from langgraph.prebuilt import create_react_agent

from assistant import vector_store
from catalog.db import get_connection

SYSTEM_PROMPT = (
    "Voce e um assistente de reparo automotivo. So responda com base no "
    "que a ferramenta buscar_catalogo retornar. Se a busca nao trouxer "
    "nada relevante, diga que nao tem essa informacao no catalogo -- "
    "nunca invente peca, codigo ou preco.\n\n"
    "Contexto do catalogo (grounding, nao e a fonte de dados em si -- "
    "sempre confirme valores reais via buscar_catalogo):\n"
    "- Categorias existentes: motor, freios, suspensao, eletrica, "
    "arrefecimento, ar_condicionado, cambio, escapamento, carroceria.\n"
    "- Precos sao em reais (R$), sempre valor MEDIO pesquisado -- avise "
    "que pode variar por marca/loja quando relevante.\n"
    "- Quando 'codigo' ou 'ferramentas' vier como 'N/A' ou 'nenhuma', "
    "isso significa que a peca nao tem codigo OEM unico documentado, ou "
    "nao exige ferramenta especial (troca manual) -- nao trate como erro."
)


@tool
def buscar_catalogo(termo: str) -> str:
    """Busca pecas e ferramentas relacionadas a `termo` no catalogo real do veiculo."""
    chroma_client = vector_store.get_chroma_client()
    part_ids = vector_store.search(chroma_client, termo)
    if not part_ids:
        return "Nenhuma peca encontrada no catalogo para esse termo."

    conn = get_connection()
    try:
        with conn.cursor() as cur:
            linhas = []
            for part_id in part_ids:
                cur.execute(
                    "SELECT name, part_code, avg_price_brl FROM parts WHERE id = %s",
                    (part_id,),
                )
                row = cur.fetchone()
                if row is None:
                    continue
                name, part_code, avg_price_brl = row
                cur.execute(
                    """
                    SELECT t.name FROM part_tools pt
                    JOIN tools t ON t.id = pt.tool_id
                    WHERE pt.part_id = %s
                    """,
                    (part_id,),
                )
                tool_names = [r[0] for r in cur.fetchall()]
                linhas.append(
                    f"- {name} (codigo: {part_code or 'N/A'}, preco medio: "
                    f"R${avg_price_brl or 'N/A'}, ferramentas: {', '.join(tool_names) or 'nenhuma'})"
                )
    finally:
        conn.close()
    return "\n".join(linhas)


def ask(question: str) -> str:
    model = ChatOllama(model="qwen3:8b")
    agent = create_react_agent(model, tools=[buscar_catalogo], prompt=SYSTEM_PROMPT)
    result = agent.invoke({"messages": [{"role": "user", "content": question}]})
    return result["messages"][-1].content
```

- [ ] **Step 5: Rodar o teste e confirmar que passa**

Run: `pytest tests/test_assistant_agent.py -v`
Expected: PASS (ou SKIPPED se o Ollama/modelos nao estiverem disponiveis nesta maquina agora — nesse caso, rode `ollama pull qwen3:8b` e `ollama pull nomic-embed-text`, depois rode de novo).

- [ ] **Step 6: Commit**

```bash
git add conftest.py assistant/agent.py tests/test_assistant_agent.py
git commit -m "feat: agente LangGraph + Qwen3 respondendo sobre o catalogo real"
```

---

### Task 4: Janela do assistente na GUI

**Files:**
- Create: `gui/assistant_window.py`
- Modify: `gui/app.py`
- Test: `tests/test_gui_assistant_window.py`

**Interfaces:**
- Consumes: `assistant.agent.ask`
- Produces: `gui.assistant_window.open_assistant_window(parent) -> AssistantWindow`, classe `AssistantWindow` com metodo `_ask_worker(question: str)` testavel diretamente

- [ ] **Step 1: Escrever o teste que falha**

Create `tests/test_gui_assistant_window.py`:

```python
from unittest.mock import patch


def test_ask_worker_shows_the_agent_answer_in_the_textbox(app):
    from gui.assistant_window import AssistantWindow

    window = AssistantWindow(app)
    window.withdraw()

    with patch("gui.assistant_window.assistant_agent.ask", return_value="Resposta de teste"):
        window._ask_worker("qualquer pergunta")

    assert "Resposta de teste" in window.answer_box.get("1.0", "end")
    window.destroy()


def test_ask_worker_shows_a_clear_error_if_ollama_is_unavailable(app):
    from gui.assistant_window import AssistantWindow

    window = AssistantWindow(app)
    window.withdraw()

    with patch(
        "gui.assistant_window.assistant_agent.ask",
        side_effect=ConnectionError("ollama nao esta rodando"),
    ):
        window._ask_worker("qualquer pergunta")

    assert "Ollama" in window.answer_box.get("1.0", "end")
    window.destroy()
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `pytest tests/test_gui_assistant_window.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'gui.assistant_window'`

- [ ] **Step 3: Implementar `gui/assistant_window.py`**

Create `gui/assistant_window.py`:

```python
"""
Janela do assistente conversacional: pergunta em portugues sobre o
catalogo de pecas/ferramentas, resposta baseada em dado real (RAG + Qwen3
local via Ollama). Segue o mesmo padrao de gui/reference.py -- janela
Toplevel separada, aberta por um botao na janela principal.
"""
import threading

import customtkinter as ctk

from assistant import agent as assistant_agent


class AssistantWindow(ctk.CTkToplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Assistente de Reparo")
        self.geometry("600x400")

        self.question_entry = ctk.CTkEntry(self, placeholder_text="Ex.: qual ferramenta pra trocar a vela?")
        self.question_entry.pack(fill="x", padx=10, pady=10)

        ctk.CTkButton(self, text="Perguntar", command=self._on_ask_clicked).pack(padx=10, pady=(0, 10))

        self.answer_box = ctk.CTkTextbox(self, state="disabled")
        self.answer_box.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _on_ask_clicked(self) -> None:
        question = self.question_entry.get()
        if not question:
            return
        threading.Thread(target=self._ask_worker, args=(question,), daemon=True).start()

    def _ask_worker(self, question: str) -> None:
        try:
            answer = assistant_agent.ask(question)
        except Exception as err:
            answer = f"[Erro] Nao consegui falar com o Ollama -- ele esta rodando? Detalhe: {err}"
        self.after(0, lambda: self._show_answer(answer))

    def _show_answer(self, answer: str) -> None:
        self.answer_box.configure(state="normal")
        self.answer_box.delete("1.0", "end")
        self.answer_box.insert("1.0", answer)
        self.answer_box.configure(state="disabled")


def open_assistant_window(parent) -> AssistantWindow:
    return AssistantWindow(parent)
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `pytest tests/test_gui_assistant_window.py -v`
Expected: PASS

- [ ] **Step 5: Adicionar o botao na janela principal**

Modify `gui/app.py` — adicionar o import (perto da linha 24):

```python
from gui.assistant_window import open_assistant_window
```

E adicionar o botao logo depois do botao "Referencia" (perto da linha 108):

```python
        ctk.CTkButton(
            conn_frame, text="Assistente", command=self._on_assistant_clicked, fg_color="gray30"
        ).pack(side="right", padx=5)
```

E o metodo correspondente, logo apos `_on_reference_clicked` (perto da linha 414):

```python
    def _on_assistant_clicked(self):
        return open_assistant_window(self)
```

- [ ] **Step 6: Rodar a suite completa da GUI pra garantir que nada quebrou**

Run: `pytest tests/test_gui_app.py -v`
Expected: todos os testes existentes continuam passando.

- [ ] **Step 7: Commit**

```bash
git add gui/assistant_window.py gui/app.py tests/test_gui_assistant_window.py
git commit -m "feat: janela do assistente na GUI (botao Assistente)"
```

---

### Task 5: Configuração real do Ollama e primeiro teste de ponta a ponta (manual)

Esta task não é código — é colocar o ambiente real pronto e confirmar que
tudo funciona junto pelo menos uma vez, manualmente.

- [ ] **Step 1: Baixar os modelos do Ollama**

Run: `ollama pull qwen3:8b`
Expected: download de ~5GB concluído sem erro.

Run: `ollama pull nomic-embed-text`
Expected: download concluído sem erro.

- [ ] **Step 2: Rodar a suíte completa (agora com Ollama disponível)**

Run: `docker compose up -d postgres` (se ainda não estiver rodando)
Run: `pytest -v`
Expected: todos os testes passam, incluindo os de `assistant/` que antes
podiam estar pulados por falta do Ollama.

- [ ] **Step 3: Indexar o catálogo de verdade**

```bash
python -c "
from catalog.db import get_connection
from assistant.vector_store import get_chroma_client, index_catalog
conn = get_connection()
chroma_client = get_chroma_client()
count = index_catalog(conn, chroma_client)
print(f'{count} pecas indexadas')
"
```

Expected: imprime `29 pecas indexadas` (25 do Astra G + 4 do Corsa C).

- [ ] **Step 4: Testar manualmente pela GUI**

Run: `python gui_main.py`

Clicar em "Assistente", perguntar algo tipo *"qual ferramenta preciso pra
trocar a vela do Astra?"*, confirmar que a resposta cita a Chave de vela
16mm e o preço real (R$33,90) — não uma peça/preço inventado.

- [ ] **Step 5: Commit (se algo precisar de ajuste depois do teste manual)**

Se tudo funcionar sem mudança de código, não há o que commitar nesta
etapa — ela é só validação. Se algum ajuste for necessário, siga o ciclo
normal (teste → implementação → commit).

## Depois deste plano

1. Reindexar automaticamente depois de cada `seed_*` (hoje é manual).
2. Ampliar o catálogo (mais peças) antes do RAG mostrar valor real sobre
   busca por palavra-chave simples.
3. Integração com o DTC lido pelo scanner (sugerir peça automaticamente a
   partir do código de falha, sem a pessoa descrever em texto).
4. Multiagente de verdade, quando houver papéis distintos que justifiquem.
