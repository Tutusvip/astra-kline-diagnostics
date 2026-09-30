# Assistente Conversacional (RAG + Chat) — Design

Data: 2026-09-30
Status: Aprovado para implementação

## Contexto

Terceiro subsistema do projeto de evolução "scanner + assistente de reparo"
(ver [docs/ideia-assistente-multiagente-rag.md](../../ideia-assistente-multiagente-rag.md)
para a visão completa). Os dois subsistemas anteriores já existem e estão
testados: o scanner K-Line (`astra_kline/`) e o catálogo de peças/ferramentas
(`catalog/`, Postgres — hoje com 25 peças do Astra G e 4 do Corsa C, ver
[docs/superpowers/specs/2026-09-13-catalogo-pecas-ferramentas-design.md](2026-09-13-catalogo-pecas-ferramentas-design.md)).

Este documento cobre o **assistente conversacional**: uma pessoa (dono do
carro ou mecânico) faz uma pergunta em linguagem natural e recebe uma
resposta baseada só no que está de fato cadastrado no catálogo — sem
inventar peça, código ou preço que não exista no banco.

**Decisões já tomadas com o usuário (30/09/2026):**
- Critério de sucesso do MVP: responder perguntas sobre o catálogo já
  existente (não inclui, nesta fase, integração automática com o DTC lido
  pelo scanner).
- Modelo de linguagem: **Qwen3** (`qwen3:8b`) rodando local via **Ollama** —
  restrição definidora foi custo zero/local, não qualidade máxima.
  Confirmado como escolha adequada: suporte nativo a tool calling (essencial
  pro agente saber chamar a busca em vez de responder de memória),
  ~5GB em Q4_K_M, cobertura multilíngue ampla.
- Framework de orquestração: **LangGraph** (já definido no documento de
  visão geral).
- Busca: **RAG com embeddings** (ChromaDB), não busca simples por palavra-
  chave — decisão revista durante o brainstorm (a proposta inicial era só
  SQL/`ILIKE`, dado o catálogo pequeno; o usuário pediu RAG "bem feito").
  Modelo de embedding também local/grátis via Ollama (`nomic-embed-text`).
- Interface: nova aba na GUI existente (`gui/app.py`), não um script CLI
  separado.
- **Pesquisado e confirmado (30/09/2026): não existe base de dados aberta e
  pronta de peças automotivas pra usar como fundação.** TecDoc (o padrão
  real da indústria) e os catálogos EPC da GM/Opel são comerciais/fechados;
  o que existe de aberto no GitHub são exemplos com dado fictício ou
  integrações que ainda dependem de assinatura paga por trás. Não há
  atalho de dataset — o catálogo pesquisado manualmente
  (`catalog/seed.py`) continua sendo a única fonte real de dado.

## Objetivo desta etapa

Um agente que:
1. Recebe uma pergunta em português sobre peças/ferramentas do catálogo.
2. Busca as peças mais relevantes por similaridade semântica (embeddings),
   não só por palavra exata.
3. Busca os dados completos e atuais dessas peças direto no Postgres (o
   Chroma nunca é a fonte de verdade — só guarda vetor + ID pra achar
   rápido).
4. Responde citando só esses dados reais.
5. Roda numa aba nova da GUI (`gui/app.py`), local, sem custo de API.

Fora de escopo nesta etapa: multiagente (papéis distintos), integração
automática com o DTC do scanner, geração de vídeo, sincronização automática
em tempo real entre Postgres e ChromaDB.

## Arquitetura

```
gui/app.py (aba nova "Assistente": campo de pergunta + area de resposta)
                            ↓
assistant/agent.py          — LangGraph + ChatOllama("qwen3:8b")
                               1 ferramenta: buscar_catalogo(termo) -> list[dict]
                            ↓
assistant/vector_store.py   — ChromaDB: index_catalog(conn), search(termo, top_k)
                            ↓
assistant/embeddings.py     — embed(texto) via Ollama (nomic-embed-text)
                            ↓
catalog/db.py (ja existe)   — Postgres, fonte de verdade
```

Cada camada só conhece a de baixo, seguindo o padrão já estabelecido no
resto do projeto (`astra_kline/`, `catalog/`).

### `assistant/embeddings.py`

```python
def embed(text: str) -> list[float]:
    """Gera o vetor de embedding de `text` via Ollama (nomic-embed-text)."""
```

Chama a API local do Ollama (`http://localhost:11434/api/embeddings`) via
biblioteca `ollama` (cliente Python oficial). Sem chave de API, sem custo.

### `assistant/vector_store.py`

```python
def index_catalog(conn, chroma_client) -> int:
    """
    Le todas as pecas do Postgres (join com part_tools/tools), gera o
    embedding do texto combinado (nome + categoria + notes + nomes das
    ferramentas) de cada uma, e (re)constroi a colecao Chroma do zero.
    Retorna quantas pecas foram indexadas.
    """

def search(chroma_client, query: str, top_k: int = 5) -> list[int]:
    """
    Embeda `query` e retorna os `top_k` ids de peca (parts.id) mais
    similares. So retorna IDs -- quem busca os dados completos no
    Postgres e a camada de cima (assistant/agent.py), pra garantir que a
    resposta sempre reflita o dado mais atual do banco, nao uma copia
    guardada no Chroma.
    """
```

`index_catalog` reconstrói a coleção inteira (`chroma_client.delete_collection`
+ recriar) em vez de fazer upsert incremental — simples e correto para o
tamanho atual do catálogo (dezenas de peças); reindexar do zero demora
segundos, não minutos. Chamado manualmente depois de rodar os scripts de
seed, não automaticamente a cada escrita no Postgres.

### `assistant/agent.py`

```python
def ask(question: str) -> str:
    """
    Roda o agente LangGraph (ChatOllama qwen3:8b + ferramenta
    buscar_catalogo) sobre `question` e retorna a resposta em texto.
    """
```

Usa `langgraph.prebuilt.create_react_agent` (helper pronto do LangGraph
pra agente de 1 ferramenta em loop ReAct) em vez de montar o grafo à mão —
YAGNI: não há papéis distintos nem estado complexo nesta fase pra
justificar um grafo customizado.

A ferramenta `buscar_catalogo(termo: str) -> list[dict]` internamente:
1. Chama `vector_store.search(chroma_client, termo)` → lista de IDs.
2. Busca cada peça completa no Postgres (nome, código, preço, categoria,
   notas, ferramentas associadas via `part_tools`/`tools`).
3. Retorna a lista de dicts pro agente montar a resposta.

O prompt do sistema instrui explicitamente o modelo a **responder só com
base no que a ferramenta retornar**, e dizer "não tenho essa informação no
catálogo" quando a busca não trouxer nada relevante — nunca inventar
peça/preço.

### GUI (`gui/app.py`)

Nova aba/frame `AssistantTab` (`gui/assistant_tab.py`, seguindo o padrão de
arquivo separado já usado por `gui/reference.py`): campo de texto pra
pergunta, botão "Perguntar",
área de texto (somente leitura) pra resposta. Chama `assistant.agent.ask()`
numa thread de worker (mesmo padrão de `_connect_worker` já usado pras
operações do scanner), pra não travar a interface enquanto o modelo
processa.

## Tratamento de erro

- **Ollama não está rodando ou modelo não baixado**: `assistant.agent.ask()`
  deve capturar o erro de conexão/modelo-não-encontrado e retornar uma
  mensagem clara ("Ollama não está rodando — inicie com `ollama serve` e
  confirme que `qwen3:8b` foi baixado com `ollama pull qwen3:8b`"), nunca
  deixar a exceção crua subir até travar a GUI.
- **Busca sem nenhum resultado relevante**: a ferramenta retorna lista
  vazia; o prompt do sistema já instrui o modelo a admitir que não tem
  essa informação.
- **ChromaDB nunca foi indexado** (`index_catalog` nunca rodou): busca
  retorna vazio — mesmo tratamento do caso anterior, sem erro fatal.

## Testes

Seguindo a disciplina de TDD já usada no projeto inteiro:

- `assistant/embeddings.py` e `assistant/vector_store.py`: testáveis com um
  embedding *fake* determinístico (função que mapeia texto → vetor fixo
  conhecido, sem precisar do Ollama rodando) — mesmo espírito do
  `SimulatedTransport` que evita precisar do cabo real.
- `assistant/agent.py`: teste de integração real (marcado pra pular se o
  Ollama não estiver disponível localmente, mesmo padrão de skip já usado
  pros testes do Postgres) cobrindo pelo menos 1 pergunta de ponta a ponta.
- GUI: testar chamando o método `_worker` da aba nova diretamente, sem
  depender do event loop do Tkinter (mesmo padrão dos testes de GUI
  existentes).

## Dependências novas

Adicionar a `requirements.txt`: `langgraph`, `langchain-ollama`, `chromadb`,
`ollama` (cliente Python). Todas rodam local, sem chave de API nem custo
recorrente.

## Propostas de melhoria futura (fora desta etapa)

Registradas aqui pra não se perder, mas deliberadamente não implementadas
agora (YAGNI) — cada uma merece seu próprio ciclo spec → plano quando
fizer sentido:

1. **Sincronização automática Postgres → ChromaDB**: hoje é manual
   (`index_catalog()` chamado à mão depois de popular peças). Um gatilho
   automático (ex.: rodar reindex depois de todo `seed_*`, ou um comando
   único `catalog/reindex.py`) evita esquecer de atualizar o índice.
2. **Multiagente de verdade**: quando houver papéis distintos que
   justifiquem (ex.: um agente decide se a pergunta é sobre peça ou sobre
   procedimento de vídeo, outro busca, outro escreve a resposta final),
   trocar o `create_react_agent` por um grafo customizado do LangGraph.
3. **Integração com o DTC do scanner**: o scanner já lê códigos de falha
   (`services.read_dtcs`) — conectar isso ao assistente pra sugerir peça/
   ferramenta automaticamente a partir do DTC lido, sem a pessoa precisar
   descrever o problema em texto.
4. **Ampliar o catálogo além de 29 peças** antes do RAG mostrar seu valor
   de verdade — com poucas peças, a diferença entre busca semântica e
   busca por palavra-chave é pequena; o ganho real do RAG aparece quando o
   catálogo tiver centenas/milhares de itens.
5. **Avaliar `qwen3:4b`** como alternativa mais leve se `qwen3:8b` for
   lento demais na máquina de uso real (sem GPU dedicada, por exemplo).
