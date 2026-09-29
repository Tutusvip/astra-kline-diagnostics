# Pesquisa: Captura de Vídeo/Transcrição do YouTube — Para o responsável pela parte de vídeo

Data: 29/09/2026
Contexto: parte da exploração do subsistema de vídeo do assistente
multiagente (ver [ideia-assistente-multiagente-rag.md](ideia-assistente-multiagente-rag.md)
para a visão completa). Documento feito pra repassar a outra pessoa.

## O que descobrimos

Ao pesquisar formas de dar a um agente de IA acesso à internet, encontramos
o projeto [Panniantong/Agent-Reach](https://github.com/Panniantong/Agent-Reach)
— uma ferramenta que dá a agentes acesso de leitura a várias plataformas
(Twitter, Reddit, YouTube, GitHub, Bilibili, Instagram, XiaoHongShu,
LinkedIn), sem precisar de chave de API paga pra cada uma.

## A parte relevante pra nós: transcrição de vídeos do YouTube

Existem tutoriais reais de reparo/desmontagem do Astra G e Corsa C no
YouTube (já usamos alguns como referência na pesquisa de peças). A
capacidade de **extrair a transcrição de um vídeo do YouTube** (texto
completo do que é falado, com timestamps) é exatamente o tipo de dado que
alimentaria o pipeline de vídeo do jeito que o **RePairAR** (referência
acadêmica citada no documento principal) faz: usar vídeo real de reparo já
existente, extrair os passos automaticamente, em vez de gerar vídeo do
zero com IA.

**Fluxo sugerido pra quem for construir a parte de vídeo:**
1. Buscar vídeos reais do YouTube sobre a peça/procedimento (ex.: "troca
   correia dentada Astra G").
2. Extrair a transcrição (texto + timestamps).
3. Usar um LLM pra resumir/estruturar a transcrição em passos discretos
   (isso já é trabalho de processamento de texto, não precisa de nenhuma
   ferramenta especial além de um modelo de linguagem).
4. Guardar isso ligado à peça no catálogo (`catalog/parts`), como
   referência de procedimento — inclusive o link do vídeo original e os
   timestamps de cada passo, sem precisar re-hospedar o vídeo.

## O que NÃO recomendamos instalar (ressalva importante)

O Agent-Reach inteiro **não é recomendado pra esse projeto**, por 3 motivos:

1. **Quase tudo que ele oferece a gente já tem** de outra forma (busca web,
   GitHub) — a única parte genuinamente nova é a transcrição do YouTube.
2. **Risco real de segurança**: a própria documentação do projeto avisa
   que login via cookie em redes sociais (Twitter, Instagram, XiaoHongShu)
   corre risco de suspensão de conta, e recomenda usar "contas
   descartáveis". Não faz sentido esse risco pra um projeto de catálogo de
   peças de carro.
3. **Repositório muito novo** (criado no mesmo dia em que foi pesquisado),
   de autor não verificado, que se instala como skill persistente no
   sistema — risco de cadeia de suprimentos (supply chain) que não
   assumimos sem necessidade real.

**Recomendação prática:** se a pessoa responsável pelo vídeo precisar de
transcrição do YouTube, existem formas mais simples e isoladas de
conseguir isso (bibliotecas Python dedicadas só a isso, tipo
`youtube-transcript-api`, sem trazer o resto do pacote de redes sociais) —
vale pesquisar isso especificamente quando chegar a hora de implementar,
em vez de instalar a ferramenta inteira agora.

## Próximos passos (quando a parte de vídeo começar de verdade)

1. Escolher a biblioteca certa só pra transcrição do YouTube (isolada,
   sem automação de navegador/redes sociais).
2. Decidir onde essa informação de procedimento fica guardada (provavelmente
   uma tabela nova ligada a `parts`, algo tipo `part_procedures`, com
   campos: `video_url`, `timestamp_inicio`, `timestamp_fim`, `passo_texto`).
3. Isso é trabalho pro subsistema 2 (vídeo) do documento principal —
   ainda não começou, fica registrado aqui como ponto de partida.
