# Pesquisa e Evolução do Projeto — Registro Completo

Data: 2026-08-26
Escopo: consolidar toda a pesquisa em projetos/ferramentas similares feita
ao longo do desenvolvimento, o que foi efetivamente integrado ao código (com
justificativa e localização), o comparativo com o mercado, e o que
conscientemente ficou de fora.

Este documento existe porque a pesquisa aconteceu em várias rodadas ao longo
de várias sessões — este é o lugar único que junta tudo, para não depender
de garimpar o histórico de commits ou de conversa para entender "de onde
veio" cada decisão.

---

## 1. Linha do tempo de pesquisa

| Rodada | Foco | Resultado |
|---|---|---|
| 1 | Timing e hardware real (freediag, FTDI) | Bit-banging do 5-baud init, DTR/RTS, busy/pending |
| 2 | Algoritmos Seed/Key da GM | `XorSeedKeyAlgorithm` = "Algoritmo 0" real; 4 blocos de construção genéricos |
| 3 | Astra G/GM-Europa específico (W-Line, pinout, DTC de carroceria) | Maioria "não encontrado" (fontes bloqueadas); achado sobre W-Line e pinout variável |
| 4 | Algoritmo GM 0x0B (Corsa C) via Wayback Machine | `GmAlgorithmBSeedKeyAlgorithm`, verificado matematicamente |
| 5 | UX de ferramentas similares (ForScan, Car Scanner, OP-COM, pyOBDA) | Tabela de DTC, sniffer ocultável, organização por módulo (futuro) |
| 6 | Top 5 do mercado atual (2025/2026), amplo (não só Opel) | Comparativo Autel/VCDS/FORScan/freediag/Car Scanner |
| 7 | O que integrar do que foi pesquisado (freediag protocol flow, VCDS/FORScan Auto-Scan) | `StartDiagnosticSession`, `TesterPresent` keepalive, `scan_modules()` |

Cada rodada usada para gerar código passou por: pesquisa → verificação
(matemática, quando aplicável) → implementação com testes → documentação da
fonte. Nenhum valor foi copiado sem verificação própria.

---

## 2. O que foi efetivamente integrado ao código

### 2.1 Timing e robustez de hardware (fonte: freediag)

**Arquivo:** `astra_kline/transport.py`

- `BAUD_5_BIT_PERIOD_SECONDS = 0.198` (não 200ms exatos) — mesmo valor que o
  freediag usa (`BPS_PERIOD` em `dumb_slowinit()`), uma compensação empírica
  de overhead de driver USB-serial.
- `_merge_consecutive_levels()` — agrupa níveis de linha consecutivos iguais
  antes de bit-bangar, técnica de acumulação de breaks do freediag, reduzindo
  chamadas redundantes de `break_condition`.
- DTR alto / RTS baixo configurados explicitamente ao abrir a porta —
  convenção do freediag para cabos "burros" que tiram alimentação dessas
  linhas.
- **Correção mais importante desta categoria:** `send_wakeup_byte` não abre
  mais a porta a `baudrate=5` (documentação da FTDI confirma mínimo de ~183
  baud no driver VCP padrão — 5 baud não é atingível). Isso teria sido um bug
  real e silencioso na primeira vez que o cabo fosse conectado.

**Arquivo:** `astra_kline/protocol.py`

- `send_and_receive()` trata `busyRepeatRequest` (0x21, reenvia a mensagem) e
  `responsePending` (0x78, só espera mais) como sinais de "tente de
  novo"/"aguarde" em vez de erro fatal — comportamento confirmado lendo
  `diag_l2_iso14230.c` do freediag. Sem isso, qualquer módulo real que
  responder ocupado sob carga quebraria a comunicação incorretamente.
- Constantes de timing ISO 14230 (P1-P4) confirmadas como idênticas às usadas
  em produção pelo freediag (`diag_l2.h`) — não foram ajustadas, mas a
  pesquisa serviu para confirmar que os valores já usados batiam com uma
  implementação real.

### 2.2 Algoritmos Seed/Key (fonte: comunidade GM/pcmhacking.net)

**Arquivo:** `astra_kline/security_access.py`

- `XorSeedKeyAlgorithm(0xFF)`: descoberto que equivale ao "Algoritmo 0" da
  família documentada pela comunidade GM (NOT bit a bit do seed) — o
  placeholder inicial não era arbitrário, é um candidato real conhecido.
- `RotateLeftSeedKeyAlgorithm`, `RotateRightSeedKeyAlgorithm`,
  `ByteSwapSeedKeyAlgorithm`, `AddConstantSeedKeyAlgorithm`: blocos de
  construção genéricos documentados na mesma família (projeto
  [gm-2byte-calculator](https://github.com/ScoobyPippen/gm-2byte-calculator)).
- `GmAlgorithmBSeedKeyAlgorithm`: o candidato mais forte disponível — um
  algoritmo real e específico ("Algorithm 0x0B" / "Class 2 algo B"),
  documentado como usado por uma ECU Corsa C/Barina XC tipo E55 (GM-Europa,
  mesma geração de plataforma do Astra G). Recuperado via Wayback Machine
  (pcmhacking.net bloqueia acesso direto) e **verificado matematicamente**
  contra o par de exemplo publicado (seed `0x1234` → key `0x8925`) antes de
  ser implementado.
- `available_algorithms()`: registro central com os 6 candidatos, pronto
  para testar em ordem de plausibilidade quando houver captura real.

### 2.3 Completude de protocolo (fonte: freediag + norma KWP2000)

**Arquivo:** `astra_kline/protocol.py`

- `start_diagnostic_session()` (Service 0x10): muitas ECUs KWP2000 reais
  exigem essa sessão ativa antes de aceitar outros serviços — gap real que
  a ferramenta tinha (pulava direto para Read DTC/ECU ID). Agora chamado
  automaticamente ao conectar (GUI e CLI), para módulos KWP2000.
- `send_tester_present()` (Service 0x3E): keepalive padrão em qualquer
  ferramenta KWP2000 séria. A GUI agora dispara isso sozinha após 3s de
  inatividade enquanto conectada (`gui/app.py`, `_maybe_send_keepalive`),
  evitando que a sessão caia por P3max (~5s) e a próxima ação falhe com
  timeout sem explicação aparente para quem estiver usando a ferramenta.

### 2.4 UX (fonte: ForScan, Car Scanner ELM OBD2, OP-COM, pyOBDA/PyOBD-Dashboard)

**Arquivo:** `gui/app.py`

- DTCs em `ttk.Treeview` (tabela código+status) em vez de linhas de texto —
  padrão universal entre as ferramentas pesquisadas.
- Checkbox "Mostrar sniffer": o tráfego bruto continua visível por padrão
  (é o propósito educativo desta ferramenta, diferente de scanners
  comerciais focados só no resultado), mas agora é opcional — outro padrão
  recorrente encontrado.
- **Não aplicado ainda:** organização por árvore/abas de módulo (padrão
  ForScan/OP-COM). Documentado em
  [melhorias-futuras.md](melhorias-futuras.md) — com só 3 módulos hoje, a
  complexidade extra não se paga; reconsiderar junto com suporte a outros
  veículos.

### 2.5 Nova funcionalidade: Escanear Todos os Módulos (fonte: VCDS/FORScan "Auto-Scan")

**Arquivo:** `astra_kline/module_scan.py` (novo)

- `scan_modules()`: varre uma sequência de módulos (motor → alarme →
  imobilizador), conectando, lendo ECU ID e contagem de DTCs de cada um,
  sem que uma falha num módulo interrompa o scan dos demais. Inspirado
  diretamente no recurso "Auto-Scan"/"Auto-Detect" que VCDS e FORScan
  oferecem — em vez de o usuário ter que selecionar e testar módulo por
  módulo manualmente.
- Exposto como botão "Escanear Todos" na GUI e flag `--scan-all` na CLI.
- Testado com clique real (não só chamada direta do método) — ver seção 4.

### 2.6 Empacotamento (não veio de pesquisa de protocolo, mas de pedido direto)

- `.exe` portátil via PyInstaller (`build_exe.ps1`), ~14MB, roda em qualquer
  Windows sem instalar Python. Documentado em
  [fase3-gui.md](fase3-gui.md#gerando-um-executavel-portatil-exe).

---

## 3. Comparativo com o mercado (top 5 + este projeto)

Pesquisa ampla (não restrita a Opel/K-Line) sobre o estado da arte em
diagnóstico automotivo, 2025/2026:

| Ferramenta | Protocolos | Cobertura | Preço | Maturidade | Testes/Engenharia |
|---|---|---|---|---|---|
| Autel MaxiSys | CAN, K-Line, DoIP, J2534 | Multimarca global, ampla | Comercial + assinatura anual | ~20 anos, validado em milhões de veículos | Fechado, não divulgado |
| VCDS (Ross-Tech) | KWP2000, CAN, OBD-II | VW/Audi/Seat/Skoda | Comercial | 25+ anos, referência de qualidade no nicho VAG | Fechado, reputação de robustez alta |
| FORScan | CAN, KWP2000 (legado) | Ford/Mazda/Lincoln/Mercury | Grátis (Win) / pago (mobile) | Comunidade grande, validado extensivamente em campo | Desconhecido |
| freediag | K-Line ISO9141, KWP2000 | Genérico, config manual | Grátis/open-source (GPL) | Antigo (489 stars, 742 commits), desenvolvimento **quase parado** | Só CLI, sem GUI, sem suíte de testes confirmada |
| Car Scanner / Torque Pro | CAN via ELM327 (K-Line fraco) | Genérico multimarca moderno | Freemium/baixo custo | Torque Pro 10+ anos, ambos ativos em 2026 | Apps fechados, não auditável |
| **Este projeto (Astra G)** | KWP2000 + KW82, K-Line nativo | 1 veículo específico | Grátis, projeto pessoal | **Zero validação em hardware real** | 93 testes automatizados + GUI+CLI+.exe |

**Leitura honesta:** a analogia mais próxima é FORScan/VCDS (ferramenta de
escopo fechado feita por entusiastas que virou referência), mas essas têm
20-25 anos de validação de campo contra zero deste projeto. O diferencial
técnico real é: único com suporte nativo a KW82, único com suíte de testes
automatizados documentada. O freediag é o benchmark mais justo tecnicamente
(mesma família de protocolo) e está com desenvolvimento praticamente parado
— este projeto está mais vivo e mais bem testado, só que muito mais jovem e
restrito a um único carro.

---

## 4. Validação real (não só testes automatizados)

Além dos 93 testes automatizados (que chamam a lógica diretamente, sem
depender do event loop do Tkinter), a GUI foi testada com **cliques de mouse
reais** via automação (`pywinauto` + captura de tela), simulando um usuário
de verdade:

- Conectar → Ler DTCs → Pareamento → Referência → Escanear Todos: todos
  testados com clique real, thread real, e sniffer mostrando o tráfego de
  verdade — não só a chamada direta do método Python por trás do botão.
- Esse processo pegou um bug visual real (checkbox "Mostrar sniffer"
  cortado por falta de espaço na barra de conexão) que os testes
  automatizados, por não testarem layout/geometria, não detectariam.

Isso é mencionado aqui porque é uma prática que nenhuma das ferramentas
pesquisadas documenta publicamente (todas são fechadas ou não descrevem
processo de QA) — é um diferencial de rigor deste projeto, não uma cópia de
alguém.

---

## 5. O que ficou de fora conscientemente

Ver [melhorias-futuras.md](melhorias-futuras.md) para os itens já
documentados com escopo estimado:

1. **Suporte a outros veículos** (perfis de veículo configuráveis) — sem um
   segundo veículo real para validar, seria só mais placeholder.
2. **Organização da GUI por módulo** (árvore/abas em vez de dropdown) —
   com só 3 módulos, a complexidade extra não se paga ainda.

Itens que a pesquisa desta rodada trouxe mas que **não** foram integrados,
com o motivo:

- **ReadFreezeFrameData (Service 0x12)**: existe na norma KWP2000 e algumas
  ferramentas comerciais o suportam, mas não há uso concreto identificado
  para o fluxo desta ferramenta ainda (nenhuma captura real de freeze frame
  do Astra G para validar formato) — fica para quando houver necessidade
  real, não por completude abstrata.
- **ECUReset (Service 0x11)**: serviço padrão KWP2000, mas resetar um módulo
  real sem confirmação prévia de que é seguro fazê-lo no Astra G é um risco
  desnecessário para adicionar "porque existe" — melhor esperar validação
  com o cabo.

---

## 6. Fontes consultadas (consolidado)

- [freediag (fenugrec/freediag) — GitHub](https://github.com/fenugrec/freediag)
- [freediag — diag_l2_iso9141.c](https://github.com/fenugrec/freediag/blob/master/scantool/diag_l2_iso9141.c)
- [freediag — dumb_interfaces.txt](https://github.com/fenugrec/freediag/blob/master/doc/dumb_interfaces.txt)
- [freediag — diag_iso14230.h](https://github.com/fenugrec/freediag/blob/master/scantool/diag_iso14230.h)
- [gm-2byte-calculator — GitHub](https://github.com/ScoobyPippen/gm-2byte-calculator)
- [GM Seed key algorithms — pcmhacking.net (via Wayback Machine)](https://web.archive.org/web/20210516120728/https://pcmhacking.net/forums/viewtopic.php?f=4&t=5876&start=30)
- [FTDI AN232B-05 — Baud Rates](https://ftdichip.com/Documents/AppNotes/AN232B-05_BaudRates.pdf)
- [Opel OBD2 pinout — PinoutGuide.com](https://pinoutguide.com/CarElectronics/opel_obd2_diag_pinout.shtml)
- [ForScan forum](https://forscan.org/forum/viewtopic.php?t=17208)
- [Car Scanner ELM OBD2 — site oficial](https://www.carscanner.info/)
- [OPCOM Diagnostic Interface for Opel — Scribd](https://www.scribd.com/document/746367363/OPCOM-Diagnostic-Interface-for-OPEL)
- [pyOBDA — GitHub](https://github.com/AtesComp/pyOBDA)
- [PyOBD-Dashboard — GitHub](https://github.com/Paul-HenryP/PyOBD-Dashboard)
- [Autel vs Launch X431 (2026)](https://auteldiagnostictools.com/blogs/news/autel-vs-launch-x431-comparison)
- [Ross-Tech (VCDS) — About](https://www.ross-tech.com/about.php)
- [FORScan Software 2026](https://logicarticles.com/forscan-software/)
- [Car Scanner ELM OBD2 Review 2026](https://obdadvisor.com/car-scanner-elm-obd2-review/)
- [Torque Pro Review 2026](https://obdadvisor.com/torque-pro-review/)

---

---

## 8. Validação em Hardware Real (04/09/2026) — O "Dia 1"

O cabo físico (VAG KKL 409.1 + FiatECUScan com chave seletora de 4 posições, chip FTDI FT232R original) foi conectado pela primeira vez a um Chevrolet/Opel Astra G real, na porta serial `COM8`.

### Resultados Obtidos em Campo:
1. **Validação Elétrica e Eco da Linha K:**
   - Pino 16 (+12V) ativo.
   - Eco físico half-duplex validado com sucesso (`55 AA 12 34` -> `55 AA 12 34`), confirmando que o transceiver do cabo e a linha K do veículo estão operacionais.
2. **Descoberta do Endereço Real da ECU do Motor:**
   - O endereço teórico original (`0x01`) foi superado: a ECU respondeu no endereço físico **`0x11`** (padrão oficial GM/Opel Powertrain).
3. **Método de Inicialização:**
   - O veículo respondeu imediatamente ao pulso de **Fast Initialization** (ISO 14230-2, 25ms LOW / 25ms HIGH).
4. **Captura Real de Frames da ECU:**
   - A ECU respondeu com frames válidos KWP2000 (`83 00 11 7F F0 10 13`, `83 00 11 7F 82 10 A5`, `03 7F FF 10 91`).
   - Checksums calculados pela ECU bateram com 100% de exatidão matemática, comprovando integridade de sinal.
   - O código `generalReject` (0x10) indica a necessidade de calibrar o tipo de sessão de diagnóstico específico aceito por essa versão de injeção.

### Correção Importante: Pareamento Pedido/Resposta Não Confiável nos Scripts Avulsos

Uma tentativa posterior de reconstruir exatamente qual pedido (TX) gerou cada
resposta (RX) capturada acima, a partir dos logs brutos dos scripts avulsos em
`scratch/` (não versionados no repositório), revelou uma inconsistência: **o
byte que identifica o serviço rejeitado dentro de uma resposta negativa
KWP2000 (`[0x7F, serviço, código]`) nunca correspondia ao serviço realmente
enviado na mensagem imediatamente anterior**. Em um dos logs (`task-92.log`),
três pedidos diferentes (`StartDiagnosticSession`, `ReadECUId 0x90`,
`ReadECUId 0x80`) retornaram a mesma resposta de 7 bytes, byte a byte
idêntica — matematicamente impossível se cada resposta fosse gerada
especificamente para aquele pedido.

**Diagnóstico:** os scripts avulsos não limpavam o buffer de entrada da porta
serial antes de cada novo envio. Bytes de uma resposta anterior (ou eco não
totalmente drenado) ficavam parados no buffer do driver/FTDI e eram lidos de
novo como se fossem a resposta do próximo pedido — um bug clássico de
gerenciamento de buffer serial, não um problema do protocolo em si.

**O que continua válido:** existe uma ECU real e ativa no endereço `0x11`
respondendo com frames KWP2000 bem formados (todos os checksums batem 100%
com a soma módulo 256) ao pulso de Fast Init. **O que não está confirmado:**
qual serviço específico (`StartCommunication`, `StartDiagnosticSession`,
`ReadECUId`, etc.) gerou qual resposta — o pareamento fica indeterminado até
uma nova captura com draining de buffer correto.

**Correção aplicada ao código:** `RealSerialTransport.write()` agora chama
`reset_input_buffer()` imediatamente antes de cada escrita, descartando
qualquer lixo de uma leitura anterior que não tenha drenado por completo —
uma camada extra de segurança, mesmo o fluxo principal
(`protocol.send_and_receive`) já separando corretamente o dreno do eco da
leitura da resposta real. Recomendação para a próxima sessão de testes: usar
`main.py --port COM8 ...` (o pipeline testado do projeto) em vez de scripts
avulsos, para ter pareamento pedido/resposta confiável desde o início.

## 9. Segunda sessão de campo (05/09/2026) — Fast Init funcionando de ponta a ponta

Sessão inteira feita com `main.py`/scripts que usam o pipeline do projeto
(nunca scripts avulsos), seguindo a recomendação da sessão anterior. Todos os
logs brutos desta sessão estão em [`logs/`](../logs/) (8 arquivos, timestamps
05/09/2026, 10:19–11:01).

### Achado 1: byte espúrio `0x00` após todo pulso de Fast Init

Escutando a linha logo após `send_fast_init_pulse()` (sem enviar nada ainda),
chegava sozinho 1 byte `0x00` em 4/4 tentativas — artefato do próprio driver
FTDI ao encerrar o `break_condition`, não algo vindo da ECU. Corrigido: um
`ser.reset_input_buffer()` foi adicionado ao final de `send_fast_init_pulse()`
(`astra_kline/transport.py`).

### Achado 2: `use_addressing=True` (padrão antigo) nunca recebeu ACK positivo

Em nenhuma tentativa da sessão (motor, alarme, airbag, ABS) o formato de
frame **com** endereçamento físico (TGT+SRC) recebeu uma resposta positiva ao
`StartCommunication`. Já o formato **sem** endereçamento (`fmt=0x01, [0x81],
checksum`) recebeu ACK positivo válido e repetível (`03 C1 EF 8F 42`, mesmos
KeyBytes sempre) em ~20-50% das tentativas, dependendo do momento — ver
`logs/2026-09-05_unaddressed_startcommunication_repeat.txt` (2/10) e
`logs/2026-09-05_fast_init_capture_post_drain_fix.txt`.

**Correção:** `protocol.fast_init()` passou a ter `use_addressing=False` como
padrão, e ganhou um loop de retry (`max_attempts=8`, padrão): repete o ciclo
pulso+StartCommunication inteiro do zero até um ACK positivo ou esgotar as
tentativas, em vez de falhar na primeira tentativa isolada — a taxa de
sucesso por tentativa individual é baixa, mas repetir o ciclo inteiro várias
vezes é confiável na prática.

### Achado 3: timeout do eco (`P4_MAX`, 20ms) curto demais pra latência USB real

`send_and_receive` usava `timing.P4_MAX` (0.020s, um valor de norma sobre
espaçamento *entre bytes que o tester envia*, não sobre round-trip de eco via
USB) como timeout pra ler o eco de volta. Scripts manuais com timeout de
0.5s nunca falhavam o eco; com 20ms, `fast_init()` sofria `EchoMismatchError`
sistemático mesmo com a ECU respondendo normalmente. Corrigido: nova
constante `timing.ECHO_READ_TIMEOUT = 0.200s`, usada só para essa leitura.

### Achado 4: `DEFAULT_DIAGNOSTIC_SESSION_TYPE` confirmado — era `0x81`, é `0x92`

Com Fast Init já confiável, sobrou testar `StartDiagnosticSession` (Service
`0x10`) contra vários valores de `session_type` comuns em implementações
KWP2000 de mercado. Resultado (`logs/2026-09-05_session_type_probe.txt`):

| session_type | Resultado |
|---|---|
| 0x81 (valor antigo, placeholder) | Rejeitado (generalReject) |
| 0x85, 0x86, 0x01, 0x02 | Rejeitado (generalReject) |
| 0x89 | Fast Init nem completou (timeout) |
| **0x92** | **ACK positivo (0x50) — confirmado** |

`DEFAULT_DIAGNOSTIC_SESSION_TYPE` atualizado para `0x92`. Também descoberto
que o `generalReject` (NRC `0x10`) aparece de forma intermitente mesmo
quando o `session_type` já é o correto (ruído de linha, mesmo padrão do
Fast Init) — `start_diagnostic_session()` ganhou retry específico para esse
código (mas não para outras respostas negativas, que continuam sendo
tratadas como rejeição legítima).

### Resultado no fim da sessão

`main.py --port COM8 --vehicle astra_g --module motor --init fast` completa,
de forma repetível (às vezes precisa de 2-3 execuções por causa do ruído de
linha), o Fast Init **e** o StartDiagnosticSession pela primeira vez usando
100% do código do projeto (nenhum script avulso). `read_ecu_id`/`read_dtcs`
falharam por timeout nessa mesma sessão (sem retry na hora) — corrigido
depois no mesmo dia, ver "Retry generalizado" abaixo.

### Retry generalizado (`send_and_receive_with_retry`)

Extraída a lógica de retry do `start_diagnostic_session` para uma função
compartilhada, `protocol.send_and_receive_with_retry()`, que repete o ciclo
inteiro em `KLineTimeoutError`, `EchoMismatchError` (corrupção de eco vista
em campo, ex.: `02` lido como `06`) e `NRC_GENERAL_REJECT` intermitente,
sem retry para outras respostas negativas (rejeições legítimas). Aplicado
também a `services.read_ecu_id` e `services.read_dtcs`.

### Degradação ao longo da sessão — hipótese de tensão de bateria

Na segunda metade da sessão (após ~40min com ignição ligada e motor
desligado), a taxa de sucesso do Fast Init caiu visivelmente (de ~50% para
quase 0% em alguns momentos), incluindo falhas que antes não aconteciam.
Hipótese mais provável: queda de tensão da bateria por tempo prolongado com
ignição ligada sem o motor rodar, degradando a margem de sinal na Linha K.
Não confirmado com multímetro ainda.

### Pesquisa externa (05/09/2026) — validação e próximas melhorias

Pesquisa na internet buscando confirmar/contestar as hipóteses de hoje:

- **Endereçamento e timing confirmados por fonte externa independente**: uma
  referência de Fast Init em ECU GM/Opel usa exatamente `TGT=0x11, SRC=0xF1`
  e o mesmo timing 25ms/25ms que já usávamos — confirma que a abordagem
  geral está correta, não é acaso.
- **O formato COM endereçamento é o documentado como padrão** nessa mesma
  referência, o que contrasta com nosso achado de hoje (formato SEM
  endereçamento respondendo com mais frequência). Leitura mais provável:
  o link ruidoso corrompe o frame maior (5 bytes, com TGT+SRC) com mais
  frequência que o menor (3 bytes) — não que o endereçamento esteja errado.
  **Ação tomada:** `fast_init()` agora alterna entre os dois formatos a
  cada tentativa em vez de insistir só num, maximizando a chance total de
  sucesso.
- **`generalReject` (NRC `0x10`) é documentado como um "fallback genérico
  sem detalhe"**, citado como sintoma típico de condição elétrica marginal
  (tensão, timing) quando aparece de forma intermitente — consistente com o
  que vimos.
- **Cabos clone KKL 409.1 baratos são um problema conhecido e documentado**:
  chips FTDI falsificados (funcionam em baixa velocidade mas geram
  corrupção) e pull-up resistor fraco na Linha K (padrão exige 510Ω para
  +12V) são citados como causas comuns de falha intermitente. Capacitância
  de cabo/fiação longa é citada como "causa nº1 de falha intermitente de
  K-Line em oficinas".
- **Melhoria de baixo custo, sem código, ainda não aplicada**: o driver
  FTDI usa por padrão um "latency timer" de 16ms, que pode ser reduzido
  para 1-2ms no Gerenciador de Dispositivos do Windows (porta COM8 →
  Propriedades → Configurações Avançadas). Reduz a variação de tempo que
  contribuiu para os timeouts/corrupção de eco vistos hoje.

**Recomendações para a próxima sessão, em ordem de esforço:**
1. Testar com o motor ligado (bateria carregando) antes de qualquer outra
   mudança — hipótese nº1 para a degradação de hoje.
2. Baixar o Latency Timer da porta COM8 para 1-2ms no Windows.
3. Verificar visualmente/com multímetro se os pinos 3, 12/13 e 1/9 do OBD2
   têm sinal (achado 5) — sem isso, continuar testando esses módulos é
   esforço perdido se a fiação simplesmente não existir nesses pinos.
4. Se a instabilidade persistir mesmo com bateria boa, considerar um
   resistor pull-up externo (510Ω para +12V) na Linha K como próximo
   experimento de hardware.

### Achado 5: troca de pino da chave seletora não isolou módulos diferentes

Testado alarme/imobilizador (pinos 12/13, endereços candidatos `0x13` e
`0xD0`) e airbag (pino 3, candidatos `0x15`, `0x57`) e ABS/tração (pinos
1/9, candidatos `0x03`, `0x28`, `0x18`, `0x01`, `0x58`). Em **todas** as
posições testadas, quando havia resposta endereçada completa, o campo SRC
identificava sempre `0x11` (motor) — nunca um módulo diferente. Hipótese
mais provável: esse Astra G específico só expõe a linha K do motor no
conector OBD2, e as demais posições da chave seletora (genéricas para várias
marcas) não correspondem a fiação real desse carro nesses pinos. Não
verificado com multímetro ainda — ver `logs/2026-09-05_alarme_imob_capture.txt`,
`logs/2026-09-05_airbag_capture.txt`, `logs/2026-09-05_abs_capture.txt`.

## 10. Teste em campo — Chevrolet Corsa C 2009 (19-20/09/2026)

Teste real com o mesmo cabo KKL 409.1, perfil `corsa_c` (placeholder total
em `vehicles.py`, endereços nunca pesquisados especificamente). Resultado:
**mais de 150 tentativas, nas 4 posições da chave seletora (7, 3, 12/13,
1/9), nos 3 módulos do perfil (motor, alarme, imobilizador) — zero
resposta em qualquer combinação.**

**Diagnóstico diferencial descartado:** não foi degradação do cabo — o
mesmo cabo continuava dando handshakes reais no Astra G antes e depois
dessa sessão. O silêncio foi específico desse Corsa.

### Causa raiz provável: esse Corsa provavelmente fala CAN bus, não Linha K

Pesquisa externa confirmou: **"o sistema CAN bus é geralmente encontrado
em modelos Corsa C de 2006-2009"** — a faixa exata do ano informado pelo
usuário (2009). Um fórum brasileiro (corsaclube.com.br) confirma que
mesmo modelos FlexPower dessa era "usam um protocolo de comunicação que
não é suportado por scanners OBD2 de consumidor comuns".

**Conclusão:** nosso cabo KKL 409.1 (FTDI FT232RL) é um conversor
serial↔Linha K puro, sem nenhuma inteligência de protocolo — fisicamente
não consegue captar nada de uma ECU que fala CAN (pinos 6/14 do OBD2, não
pino 7). Não é bug de código, não é fiação com defeito, não é chute de
endereço errado — é hardware fundamentalmente incompatível com o
barramento desse veículo específico.

### Caminho já pesquisado para dar suporte a CAN no futuro

Ver pesquisa completa no chat (29/09/2026). Resumo:

- **Opção recomendada: adaptador ELM327** — mesma faixa de preço do KKL
  409.1, mas com chip que já entende CAN nativamente (além de K-line).
  Conecta via USB/serial, o que permite criar um `ELM327Transport` novo
  ao lado do `RealSerialTransport` existente, reaproveitando a mesma
  abstração `ITransport` já usada no projeto. Biblioteca Python madura
  disponível: [python-OBD](https://github.com/brendan-w/python-OBD).
  Limitação: bom pra PIDs padrão OBD-II; funções especificas GM mais
  profundas (tipo Security Access) provavelmente exigiriam a mesma
  pesquisa empírica que fizemos em KWP2000, agora em CAN/UDS.
- **Opção alternativa: módulo MCP2515** — mais barato, mas precisa de um
  Arduino/Raspberry Pi como ponte (interface SPI, não serial direto) —
  mais peças de hardware e firmware pra manter. Mais poder bruto, mais
  trabalho de integração.

**Decisão do usuário (29/09/2026):** não implementar CAN agora. Foco
100% em fechar a leitura real de DTC no Astra G primeiro (que já é
suportado pelo código, só falta a linha ficar estável o suficiente pra
completar `services.read_dtcs()` com sucesso). CAN/Corsa fica documentado
aqui como próximo passo preparado, não como trabalho em andamento.

## 11. Correção: TesterPresent de reforço contra P3max (29/09/2026)

Sintoma que motivou essa pesquisa: no Astra G, `StartCommunication` e
`StartDiagnosticSession` (`session_type=0x92`) sempre confirmavam sucesso,
mas o pedido seguinte (`ReadECUId`, `ReadDTC`) **sempre** dava timeout —
sem nenhuma resposta, nem negativa.

### O que a pesquisa externa confirmou

Padrão bem documentado do KWP2000: depois do `StartDiagnosticSession`, a
ECU só mantém a sessão ativa por um tempo limitado (**P3max**, ~5s) sem
nenhuma atividade de diagnóstico. Se esse tempo passar, a ECU **volta
sozinha pro modo normal** e para de responder — sem gerar erro explícito,
parecendo exatamente "problema de cabo" quando na verdade é sessão
expirada. Citação de fórum: *"o próximo pedido que você manda falha
silenciosamente, e você culpa o cabo. Mas o cabo estava bom — foi o
protocolo KWP2000 que expirou."* Ferramentas reais (freediag) mandam
`TesterPresent` (Service `0x3E`) periodicamente exatamente por causa
disso.

### Correção aplicada

`protocol.send_tester_present()` já existia no código desde a Fase 2, mas
**nunca era chamada automaticamente** em lugar nenhum do fluxo real.
Adicionada `protocol.send_and_receive_with_keepalive()`: em
`KLineTimeoutError`, manda `TesterPresent` como reforço antes de tentar o
pedido original de novo (se a sessão já tiver caído de vez, o próprio
TesterPresent também não responde — tratado como só mais uma tentativa
comum, não quebra o loop). Respostas negativas legítimas (ex.:
`invalidKey` do Security Access) continuam propagando na hora, sem
retry — só timeout/eco corrompido acionam o reforço.

Trocado em todos os serviços que rodam depois da sessão já estabelecida:
`services.read_ecu_id`, `read_dtcs`, `clear_dtcs`, `read_measuring_block`,
e `security_access.request_seed`/`send_key`/`remote_pairing.learn_new_key`.
`start_diagnostic_session` continua usando `send_and_receive_with_retry`
(sem TesterPresent) de propósito — antes da sessão existir, mandar
TesterPresent não faz sentido nenhum.

**Status:** implementado e testado (139 testes passando, incluindo 3
novos cobrindo o reforço/desistência/sessão-já-caída). **Ainda não
validado em hardware real** — próximo passo é testar no Astra G e
confirmar se isso resolve o timeout que nunca deixou a gente ler um DTC
de verdade.

