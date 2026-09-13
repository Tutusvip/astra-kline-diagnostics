# Assistente Multiagente com RAG e Vídeos 3D — Exploração Inicial

> **Status: documento de exploração/pesquisa, não é a especificação final.**
> Ainda não passamos pela fase de perguntas de esclarecimento nem de
> aprovação de design. Serve para organizar a ideia, mapear opções de
> infraestrutura e registrar o que já existe no mercado antes de decidirmos
> o quê e como construir.

## 1. A ideia, resumida

**Não é só um scanner — é scanner + chat.** Quando o scanner (nosso
`astra_kline`) identifica um DTC — ou quando não identifica e o usuário
descreve o problema em texto — um agente de chat consulta uma base de
conhecimento (RAG) sobre o Astra G e responde com: peça específica,
ferramentas necessárias, e um vídeo (idealmente 3D) mostrando a
remoção/instalação daquela peça.

**Público-alvo do chat (duas audiências, não uma):**
- **Pessoas autônomas** (donos de carro fazendo o reparo sozinhos) — precisam de mais orientação, contexto, avisos de segurança.
- **Mecânicos profissionais** — provavelmente querem ir direto ao ponto (torque, peça, ferramenta), sem tanta explicação básica.

Essa diferença de público deve influenciar o design do subsistema 4 (chat)
mais adiante — provavelmente vale adaptar o nível de detalhe da resposta
conforme quem está perguntando, em vez de uma resposta única pra todos.

## 2. Decomposição em subsistemas independentes

Isso não é um projeto, são pelo menos 4, com dependência em cadeia:

```
1. Catálogo de peças e ferramentas  →  3. Base RAG  →  4. Chat multiagente
                                              ↑
2. Geração de vídeo 3D (pode entrar em paralelo, é o mais caro/incerto)
```

| # | Subsistema | O que faz | Depende de |
|---|---|---|---|
| 1 | Catálogo de peças/ferramentas | Base de dados: peça → ferramentas → passo a passo → peças relacionadas | Nada (fundação) |
| 2 | Geração de vídeo 3D | Vídeo mostrando a remoção/troca de uma peça | Catálogo (1) pronto, ou pelo menos parcialmente |
| 3 | Base RAG | Indexa catálogo + vídeos + manuais/pesquisa já feita (docs/) pra busca semântica | Catálogo (1) |
| 4 | Chat multiagente | Interface conversacional: recebe DTC ou descrição, consulta RAG (3), responde | RAG (3) |

**Recomendação de ordem:** 1 → 3 → 4, com 2 entrando depois ou em paralelo
best-effort (é o subsistema com mais incerteza técnica e custo).

## 3. O que já existe no mercado (pesquisa externa)

Vale saber que nenhuma parte dessa ideia é inédita — existem produtos e
pesquisa acadêmica cobrindo cada pedaço:

- **Chatbots RAG para oficina automotiva já são categoria comercial estabelecida**: AgentiveAIQ combina RAG + Knowledge Graph especificamente pra relacionar peças/procedimentos/histórico de cliente; YeshChat "Mechanic Mate" responde com instruções passo a passo e recomenda peças. ([AgentiveAIQ](https://agentiveaiq.com/listicles/best-7-rag-chatbots-for-auto-repair))
- **Geração de instrução de reparo via vídeo/IA já tem pesquisa acadêmica recente e direta**: "RePairAR" — sistema que usa MLLMs (modelos multimodais) pra extrair passos de vídeos de desmontagem e gerar orientação de remontagem em AR, com uma arquitetura **multiagente** (um "Video Segmentation Agent" detecta quando cada peça é destacada). Isso é quase exatamente o que você descreveu, já publicado (CHI 2026, ACM). ([RePairAR](https://dl.acm.org/doi/10.1145/3772318.3790494))
- **Ferramentas comerciais de vídeo de reparo com IA generativa** já existem (Reelmind.ai, Revid.ai) — geram vídeo a partir de manual + fotos, sem precisar filmar de verdade. Um estudo citado (MIT, 2024) reporta 40% menos erros de reparo com vídeo gerado por IA vs. instrução só em texto.
- **AR pra identificação de peça já é produto de montadora**: Hyundai tem app de guia em AR pra Genesis (aponta câmera, aparecem os rótulos das peças); PTC e outras vendem essa solução pra oficinas.
- **Arquitetura multiagente + RAG é padrão bem documentado**, não experimental: LangGraph (LangChain) é o framework mais citado pra isso, com o protocolo A2A (Google, open-source) pra comunicação entre agentes.

**Conclusão da pesquisa:** dá pra reaproveitar padrões de arquitetura já
validados (LangGraph + RAG + Knowledge Graph) em vez de inventar do zero,
e o conceito "vídeo gerado a partir de vídeo de desmontagem real" (RePairAR)
é provavelmente mais viável a curto prazo que "gerar vídeo 3D do zero"
(que depende de um modelo de geração de vídeo/3D ainda incerto).

## 4. Sobre o Kimi (confirmado pelo usuário) — o que existe de verdade

Confirmado: é o Kimi (Moonshot AI) mesmo, não outra ferramenta. Pesquisa
direta encontrou uma função real de geração de vídeo:

- **"Kimi Creation Space"** — feature de geração de vídeo, confirmada por
  fonte de notícia do setor (não é rumor). ([aibase.com](https://news.aibase.com/news/13570))

**3 ressalvas antes de contar com ela pro subsistema 2:**
1. **Ainda em fase de teste ("gray testing")**, sem data de lançamento
   oficial — pode mudar de forma, ficar pago, ou ser descontinuada antes de
   sair do beta.
2. **Foco declarado é vídeo musical/social com templates de estilo**
   (12 templates predefinidos + criação customizada), não animação técnica
   precisa de mecânica — é um risco real de "encaixe errado de ferramenta":
   uma IA pensada pra clipe estiloso pode não ter o controle espacial
   necessário pra mostrar corretamente "solta esse parafuso, depois puxa
   essa peça nessa direção".
3. Cota de teste limitada (100s grátis/dia) — relevante se formos gerar
   muitos vídeos (catálogo inteiro de peças).

**Kimi K2.5/K3** (os modelos principais) continuam sendo modelos de
texto/raciocínio multimodal — aceitam vídeo como *entrada*, não confirmei
geração de vídeo neles. A geração de vídeo é uma feature separada
("Creation Space"), não parte do modelo de linguagem principal.

**Recomendação prática:** antes de desenhar a arquitetura do subsistema 2
em cima do Kimi Creation Space, vale um teste pequeno e barato — gerar 1
vídeo de exemplo (ex.: "troca de vela de ignição") e avaliar se a precisão
espacial/mecânica é boa o suficiente, antes de comprometer a arquitetura
inteira a essa ferramenta.

## 4.5. Análise de reuso — o que dá pra usar de verdade (13/09/2026)

Reavaliação de cada ferramenta/projeto citado pelo ângulo prático: **é
código/API que dá pra instalar e usar, ou é só inspiração de arquitetura?**

### Usáveis diretamente (open source, grátis, sem servidor de terceiro)
- **LangGraph** — confirmado open source, licença MIT, Python. Usável direto pro subsistema 4.
- **ChromaDB** — `pip install`, roda local, persiste em disco. Ótimo pro tamanho do nosso catálogo (não precisa de infra de servidor). Recomendado sobre o FAISS pra esse projeto.
- **FAISS** — também open source, mas é biblioteca de baixo nível pra escala grande (milhões de vetores/GPU). Overkill pro nosso catálogo — não recomendado agora.

### Só inspiração de arquitetura (fechados, sem código pra reaproveitar)
- **AgentiveAIQ, YeshChat** — plataformas SaaS no-code fechadas, sem repositório/API pública encontrada. Servem só de referência de "como organizar RAG + Knowledge Graph juntos".
- **RePairAR** — **nenhum código/repositório publicado encontrado**, é artigo acadêmico (CHI 2026). A ideia do "Video Segmentation Agent" é referência de design válida, mas exigiria implementação do zero.

### Exigem assinatura paga (acesso parcial/incerto)
- **Revid.ai** — planos US$39-199/mês, "acesso de desenvolvedor" mencionado sem preço de API claro.
- **Reelmind.ai** — tem API, mas parece focada em *publicar* vídeo gerado (redes sociais), não necessariamente gerar sob demanda via API — precisa confirmar direto na documentação deles.
- **Kimi Creation Space** — ainda em beta fechado, sem API pública encontrada.

**Conclusão prática:** dá pra começar os subsistemas 3 (RAG) e 4 (chat) hoje,
de graça, com LangGraph + ChromaDB, sem depender de nenhum serviço externo
instável. O subsistema 2 (vídeo) é o único que realmente depende de decidir
orçamento/fornecedor pago, ou seguir o caminho pragmático do RePairAR
(vídeo real gravado, sem geração por IA, no início).

## 5. Estado atual do projeto (pra referência)

O projeto hoje é **só o subsistema de diagnóstico** (`astra_kline/`): scanner
K-Line via cabo KKL 409.1, KWP2000, leitura de DTC, Security Access. Não
existe nada de catálogo de peças, RAG, geração de vídeo, ou chat multiagente
ainda — isso seria 100% novo, rodando ao lado do scanner (o scanner
alimentaria o chat com o DTC lido, quando disponível).

## 6. Opções de infraestrutura (alto nível, pra cada subsistema)

### 1. Catálogo de peças/ferramentas — DECIDIDO (13/09/2026)

Decisões confirmadas com o usuário, nesta ordem:

1. **Escopo:** começar pelos veículos já mapeados em `astra_kline/vehicles.py`
   (`astra_g`, `corsa_c`, `vectra_b`). **Cada carro tem seu próprio conjunto
   de peças, separado** — mesmo quando a peça física é a mesma entre dois
   carros, não deduplicamos no catálogo. Cruzamento entre carros (“essa peça
   também serve pro Corsa C”) fica pra depois, na camada de RAG/grafo — não
   é responsabilidade do catálogo base.
2. **Acesso:** vai ficar local durante o desenvolvimento, mas **a estrutura
   já nasce pronta pra ir pra web depois** — logo, entra API desde já (não
   é só banco acessado direto pelo app Python).
3. **Banco:** **Postgres**, não SQLite (o usuário preferiu já começar no
   banco final, mesmo rodando local por enquanto — evita etapa de migração
   depois). Uso do `docker-compose.yml` que o projeto já tem, adicionando um
   serviço Postgres nele.
4. **Ritmo:** ir com calma, um passo de cada vez — por agora, o foco é só
   **desenhar e criar o schema** (tabelas, PKs, FKs) e começar a popular com
   o que já temos mapeado. A API (FastAPI) por cima do banco é a etapa
   seguinte, não simultânea.

~~Opção simples (arquivos) e Opção robusta (SQLite) consideradas
anteriormente~~ — superadas pela decisão acima.

### 2. Geração de vídeo 3D
- **Opção A (mais viável agora):** seguir o padrão RePairAR — gravar vídeos reais de desmontagem (ou aproveitar vídeos do YouTube já existentes, com cuidado de direitos autorais) e usar IA só pra extrair/anotar os passos, não gerar do zero.
- **Opção B (mais ambiciosa/incerta):** geração de vídeo/3D do zero via API de terceiros (precisa decidir qual serviço real, ver seção 4).
- **Recomendação inicial:** adiar essa decisão até resolver a dúvida da seção 4, e considerar a Opção A como fallback pragmático.

### 3. Base RAG
- **Opção simples:** embeddings + busca vetorial local (ex.: ChromaDB ou FAISS, ambos rodam sem servidor externo) sobre o catálogo (1) e a documentação já existente em `docs/`.
- **Opção robusta:** RAG + Knowledge Graph (como o AgentiveAIQ) — mais poderoso pra relacionar peças/procedimentos, mais complexo de montar.
- **Recomendação inicial:** começar só com busca vetorial simples sobre o catálogo; Knowledge Graph é otimização pra depois, se a busca simples não bastar.

### 4. Chat multiagente
- **Framework mais citado:** LangGraph (Python, mesma linguagem do projeto atual).
- **Escopo mínimo:** provavelmente **não precisa ser "multiagente" no início** — um único agente com acesso à ferramenta de busca RAG já cobre o fluxo descrito. "Multiagente" vira necessário quando há papéis claramente distintos (ex.: um agente decide se é hardware ou procedimento, outro busca vídeo, outro escreve a resposta) — vale avaliar se isso é necessário desde o dia 1 ou se é otimização posterior.

## 7. Perguntas em aberto antes de desenhar a arquitetura de verdade

1. ~~O que exatamente é "Kimi3"?~~ **Resolvido:** é o Kimi (Moonshot AI) mesmo, feature "Kimi Creation Space" — ver seção 4 pras ressalvas (beta, foco musical/social, cota limitada).
2. ~~O catálogo de peças começa só pelo Astra G?~~ **Resolvido:** começa pelos 3 veículos já mapeados em `vehicles.py`, cada um com seu catálogo separado — ver seção 6.1.
3. Esse chat vai rodar onde — dentro da própria GUI do projeto (`gui/app.py`), ou é uma interface separada?
4. Faz sentido começar pelo subsistema 1 (catálogo) sozinho, sem nada de IA ainda, e ir crescendo? Ou o valor só aparece com tudo junto?
5. *(novo, da seção 1)* O nível de detalhe da resposta do chat deve se adaptar automaticamente ao público (autônomo vs. mecânico), ou é o próprio usuário quem escolhe um "modo" no início da conversa?
