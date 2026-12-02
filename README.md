# Astra K-Line Diagnostics

![Status](https://img.shields.io/badge/status-em%20desenvolvimento-orange)
![Python](https://img.shields.io/badge/python-3.11+-blue)
![Testes](https://img.shields.io/badge/testes-139-brightgreen)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-cat%C3%A1logo-336791)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

> Projeto pessoal que une minha formação de **Técnico em Eletrônica (IFB)** com engenharia de software. Fiz engenharia reversa de protocolos automotivos (ISO 9141-2 / KWP2000) a partir de capturas reais no meu próprio carro, com transporte simulado para testar tudo sem hardware.

Ferramenta Python de engenharia reversa e diagnóstico automotivo para a linha K
(K-Line) do Chevrolet/Opel Astra G (2001), via cabo VAG KKL 409.1 (chip FTDI
FT232RL). Cobre 5-baud init (ISO 9141-2), os protocolos KW82 e KWP2000
(ISO 14230), leitura/limpeza de DTCs, blocos de medição, Security Access
(Seed/Key) e pareamento de telecomando — com GUI, CLI e um `.exe` portátil.

Além do scanner, o projeto inclui um **catálogo de peças e ferramentas**
(`catalog/`, Postgres) — primeiro passo de uma evolução maior do projeto em
direção a um assistente de reparo (ver
[docs/ideia-assistente-multiagente-rag.md](docs/ideia-assistente-multiagente-rag.md)).

**Status (29/09/2026):** testado em hardware real (Astra G 2001, cabo KKL
409.1, `COM8`). A ECU do motor responde no endereço `0x11` via **Fast Init**
(ISO 14230-4) — `StartCommunication` e `StartDiagnosticSession`
(`session_type=0x92`, confirmado em campo) completam com sucesso de forma
repetível. Leitura real de DTC/ID ainda não validada em hardware (correção
de keep-alive contra expiração de sessão implementada, aguardando teste).
Testado também num Chevrolet Corsa C 2009: sem resposta em nenhum pino —
provável causa é o carro usar **CAN bus**, protocolo que este cabo (Linha K
pura) não consegue falar. Detalhes completos, capturas brutas e toda a
pesquisa em [docs/pesquisa-e-evolucao-do-projeto.md](docs/pesquisa-e-evolucao-do-projeto.md).

## Arquitetura

O projeto é dividido em camadas, cada uma só conhecendo a camada de baixo:

```
┌─────────────────────────────────────────────────────────┐
│  Interfaces (nenhuma conhece protocolo/hardware direto)  │
│  gui/app.py (GUI CustomTkinter)  │  main.py (CLI texto)  │
└─────────────────────┬─────────────────────┬─────────────┘
                       ▼                     ▼
┌─────────────────────────────────────────────────────────┐
│  astra_kline/services.py, security_access.py,            │
│  remote_pairing.py  — operações de diagnóstico de alto   │
│  nível (Read DTC, Security Access, pareamento...)         │
└─────────────────────────────┬─────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────┐
│  astra_kline/protocol.py — 5-baud init, detecção de       │
│  protocolo, envio/recepção com tratamento de eco e retry  │
└─────────────────────────────┬─────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────┐
│  astra_kline/framing.py — KW82Frame, KWP2000Frame,         │
│  checksum, encode/decode de DTC                            │
└─────────────────────────────┬─────────────────────────────┘
                               ▼
┌─────────────────────────────────────────────────────────┐
│  astra_kline/transport.py — ITransport:                    │
│  RealSerialTransport (pyserial) │ SimulatedTransport        │
│  astra_kline/logging_transport.py — decorator de sniffer    │
│  astra_kline/ecu_sim.py — SimulatedECU (para SimulatedTransport)│
└─────────────────────────────────────────────────────────┘
```

Cada camada é testável isoladamente (ver `tests/`), e nenhuma camada acima de
`transport.py` sabe se está falando com o cabo real ou com a ECU simulada —
por isso todo o desenvolvimento avançou sem o cabo físico em mãos.

### Módulos (`astra_kline/`)

| Arquivo | Responsabilidade |
|---|---|
| `errors.py` | Exceções específicas (`EchoMismatchError`, `NegativeResponseError`, `SecurityAccessDeniedError`, etc.) |
| `timing.py` | Constantes de tempo das normas ISO 9141-2 / ISO 14230 |
| `transport.py` | `ITransport`, `RealSerialTransport` (bit-banging do 5-baud init via `break_condition`), `SimulatedTransport` |
| `logging_transport.py` | `LoggingTransport` — decorator que registra todo TX/RX (base do sniffer da GUI) |
| `framing.py` | `KW82Frame`, `KWP2000Frame`, checksum, encode/decode de DTC (SAE J2012) |
| `ecu_sim.py` | `SimulatedECU` — módulo fake que responde a 5-baud init e aos serviços de diagnóstico |
| `protocol.py` | `slow_5baud_init`, `fast_init`, `detect_protocol`, `send_and_receive` (eco + retry de `busyRepeatRequest`/`responsePending`), `send_and_receive_with_retry` (retry de ruído de linha), `send_and_receive_with_keepalive` (retry + `TesterPresent` de reforço contra expiração de sessão), `start_diagnostic_session`, `send_tester_present` |
| `services.py` | `read_ecu_id`, `read_dtcs`, `clear_dtcs`, `read_measuring_block` |
| `security_access.py` | Fluxo Seed/Key (Service 0x27) + 6 algoritmos candidatos (`available_algorithms()`) |
| `remote_pairing.py` | `learn_new_key` — pareamento de telecomando (exige Security Access prévio) |
| `module_scan.py` | `scan_modules` — varre vários módulos em sequência (Escanear Todos) |
| `vehicles.py` | `VehicleProfile`, `VEHICLE_PROFILES` — perfis de veículo (endereços de módulo + algoritmo sugerido); só `astra_g` tem pesquisa dedicada |

### Interfaces (`gui/`, raiz)

| Arquivo | Responsabilidade |
|---|---|
| `gui/app.py` | Janela `AstraApp` (CustomTkinter): conexão, ações, sniffer em tempo real |
| `gui/reference.py` | Janela de referência (protocolos, serviços, códigos, DTCs explicados) |
| `gui_main.py` | Ponto de entrada da GUI: `python gui_main.py` |
| `main.py` | CLI de diagnóstico: `python main.py --sim --module motor` |

## Como rodar

```bash
pip install -r requirements.txt

# GUI
python gui_main.py

# CLI (modo simulado, sem cabo)
python main.py --sim --module motor
python main.py --sim --module alarme --pair

# CLI (com o cabo real)
python main.py --port COM3 --module motor
```

### Executável portátil (.exe)

```powershell
pip install -r requirements-dev.txt
.\build_exe.ps1
```

Gera `dist\AstraKLineDiagnostics.exe` — copie para qualquer Windows, não
precisa de Python instalado. Detalhes e limitações em
[docs/fase3-gui.md](docs/fase3-gui.md#gerando-um-executavel-portatil-exe).

### Docker (CLI e testes, não a GUI)

```bash
docker compose build
docker compose run --rm astra pytest -v
docker compose run --rm astra python main.py --sim --module motor
```

## Catálogo de peças e ferramentas (`catalog/`)

Banco Postgres com o schema `vehicles` → `parts` → `part_tools` ← `tools`
(peça pertence a um veículo só; ferramenta é compartilhada entre peças e
veículos — uma chave de 10mm serve várias peças diferentes). Ver a spec
completa em
[docs/superpowers/specs/2026-09-13-catalogo-pecas-ferramentas-design.md](docs/superpowers/specs/2026-09-13-catalogo-pecas-ferramentas-design.md).

```bash
docker compose up -d postgres          # sobe o banco (porta 55432, evita
                                        # conflito com Postgres nativo do Windows)

python -c "from catalog.db import get_connection; from catalog.apply_schema import apply_schema; \
           conn = get_connection(); apply_schema(conn)"   # cria as tabelas

python -c "from catalog.db import get_connection; \
           from catalog.seed import seed_vehicles, seed_sample_parts, seed_corsa_c_parts; \
           conn = get_connection(); seed_vehicles(conn); seed_sample_parts(conn); seed_corsa_c_parts(conn)"
```

**Status:** 25 peças reais do Astra G (código, preço médio pesquisado em
fontes brasileiras — Mercado Livre, Loja do Mecânico, lojas de peças GM),
cobrindo 9 sistemas (motor, freios, suspensão, elétrica, arrefecimento,
ar-condicionado, câmbio, escapamento, carroceria) + 4 peças iniciais do
Corsa C (motor/freios). `vectra_b` ainda não tem peças cadastradas — só
existe como veículo no banco. Ainda sem API HTTP por cima (decisão
consciente, ver a spec).

## Testes

```bash
pytest -v
```

139 testes. Os do `astra_kline`/`gui` rodam contra `SimulatedTransport`/
`SimulatedECU` — nenhum precisa do cabo físico. Os de `catalog/` são de
integração real contra o Postgres (`docker compose up -d postgres` antes de
rodar, ou eles são pulados automaticamente). Cobertura: framing/checksum,
5-baud init e Fast Init, detecção de protocolo, tratamento de eco e de
`busyRepeatRequest`/`responsePending`/expiração de sessão (`TesterPresent`),
serviços de diagnóstico, Security Access (incluindo lockout), pareamento, a
lógica por trás da GUI, e o schema/seed do catálogo (constraints de FK,
idempotência).

## Documentação por fase

O projeto foi construído em 3 fases, cada uma com seu próprio doc detalhado
(o que foi feito, decisões de design, como testar):

1. [docs/fase1-core-protocolo.md](docs/fase1-core-protocolo.md) — transporte, framing, protocolo, serviços
2. [docs/fase2-security-access.md](docs/fase2-security-access.md) — Seed/Key, pareamento, algoritmos candidatos
3. [docs/fase3-gui.md](docs/fase3-gui.md) — GUI, sniffer, executável portátil

Specs e planos de implementação de cada fase estão em
[docs/superpowers/specs/](docs/superpowers/specs/) e
[docs/superpowers/plans/](docs/superpowers/plans/), caso queira ver o processo
de design por trás de cada decisão.

Propostas para depois (não implementadas): [docs/melhorias-futuras.md](docs/melhorias-futuras.md).

Registro completo de toda a pesquisa em projetos/ferramentas similares (o que
foi integrado, comparativo com o mercado, fontes):
[docs/pesquisa-e-evolucao-do-projeto.md](docs/pesquisa-e-evolucao-do-projeto.md).

## Hardware
 
- Cabo VAG KKL 409.1 + FiatECUScan (chip FTDI FT232R) com chave seletora de 4 posições:
  - Posição 7 = Motor / Injeção (Pino 7 — **validado em campo com a ECU respondendo**)
  - Posição 3 = Airbag (Pino 3)
  - Posição 1/9 = ABS / Tração (Pinos 1 e 9)
  - Posição 12/13 = Alarme / Imobilizador (Pinos 12 e 13)
- Comunicação serial a 10400 baud, suportando tanto 5-baud init quanto Fast Init (pulso 25ms LOW / 25ms HIGH)

## O que já foi confirmado em hardware real

- **Fast Init (ISO 14230-4)** — `protocol.fast_init()`, único método que o
  motor do Astra G aceita (5-baud nunca respondeu). Alterna formato
  com/sem endereçamento a cada tentativa (link é ruidoso, não o formato que
  está errado). GUI e CLI (`--init fast|slow`) suportam os dois, `fast` como
  padrão.
- **`StartDiagnosticSession` com `session_type=0x92`** — valor real
  descoberto testando candidatos contra o hardware (`0x81`, o antigo
  placeholder, é sempre rejeitado).
- Correção de bug real no parser KWP2000 (frames sem endereçamento físico) e
  do buffer de entrada serial (bytes de leitura anterior sendo confundidos
  com resposta nova).
- Endereço do motor confirmado como `0x11` em `astra_kline/vehicles.py`.

## Próximos passos

- **Validar em hardware real se o `TesterPresent` de reforço
  (`send_and_receive_with_keepalive`) resolve a leitura de DTC/ID** — até
  agora só o handshake completa; `read_ecu_id`/`read_dtcs` sempre davam
  timeout depois da sessão iniciar (suspeita: expiração de sessão por
  P3max, ver seção 11 de `docs/pesquisa-e-evolucao-do-projeto.md`).
- Módulo de Alarme/Imobilizador do Astra G **nunca foi localizado
  fisicamente** — todas as posições da chave seletora testadas (3, 12/13,
  1/9) sempre respondem com o endereço do motor (`0x11`), sugerindo que
  esse carro só expõe a Linha K do motor no conector OBD2.
- Continuar populando o catálogo (`catalog/`) — Corsa C tem só 4 peças
  iniciais, `vectra_b` ainda nenhuma.
- Suporte a CAN bus (necessário para veículos como o Corsa C 2009+) — não
  implementado; caminho pesquisado é um adaptador ELM327 +
  [`python-OBD`](https://github.com/brendan-w/python-OBD) como um novo
  `ITransport`, sem descartar o que já existe pra Linha K.

## Autor

**Thales Sousa**: [LinkedIn](https://www.linkedin.com/in/thales-sousa-249062234/) · [GitHub](https://github.com/Tutusvip)

## Licença

[MIT](LICENSE). Uso por sua conta e risco: ferramenta de diagnóstico para o próprio veículo.
