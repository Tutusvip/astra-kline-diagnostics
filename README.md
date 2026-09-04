# Astra K-Line Diagnostics

Ferramenta Python de engenharia reversa e diagnóstico automotivo para a linha K
(K-Line) do Chevrolet/Opel Astra G (2001), via cabo VAG KKL 409.1 (chip FTDI
FT232RL). Cobre 5-baud init (ISO 9141-2), os protocolos KW82 e KWP2000
(ISO 14230), leitura/limpeza de DTCs, blocos de medição, Security Access
(Seed/Key) e pareamento de telecomando — com GUI, CLI e um `.exe` portátil.

**Status:** em **04/09/2026**, o cabo físico (VAG KKL 409.1 + FiatECUScan com chave
seletora de 4 posições, chip FTDI FT232R na `COM8`) foi testado no carro real.
A alimentação de 12V da tomada OBD2 e o eco half-duplex foram validados com 100% de
sucesso. A ECU do motor respondeu na Linha K no endereço físico **`0x11`** via
**Fast Init** (ISO 14230-2). Detalhes completos e capturas brutas documentados em
[docs/pesquisa-e-evolucao-do-projeto.md](docs/pesquisa-e-evolucao-do-projeto.md#8-validação-em-hardware-real-04092026--o-dia-1).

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
| `protocol.py` | `slow_5baud_init`, `detect_protocol`, `send_and_receive` (eco + retry de `busyRepeatRequest`/`responsePending`), `start_diagnostic_session`, `send_tester_present` |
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

## Testes

```bash
pytest -v
```

~87 testes, todos rodando contra `SimulatedTransport`/`SimulatedECU` — nenhum
precisa do cabo físico. Cobertura: framing/checksum, 5-baud init e detecção de
protocolo, tratamento de eco e de `busyRepeatRequest`/`responsePending`,
serviços de diagnóstico, Security Access (incluindo lockout), pareamento, e a
lógica por trás da GUI (chamando os métodos `_worker` diretamente, sem
depender do event loop do Tkinter).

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

## O que já foi implementado a partir do Dia 1 (não precisa mais do cabo pra existir)

- **Fast Init (ISO 14230-4)** — `protocol.fast_init()`, confirmado como o método
  que o motor aceita. GUI e CLI (`--init fast|slow`) já suportam os dois, com
  `fast` como padrão.
- **Correção de bug real no parser KWP2000** — `KWP2000Frame` não decodificava
  frames sem endereçamento físico (bit `0x80` do FMT zerado), formato que a
  ECU usou numa das respostas capturadas. Corrigido e testado com os bytes
  exatos da captura real.
- Endereço do motor atualizado para `0x11` em `astra_kline/vehicles.py`.

## O que ainda depende do cabo físico (Próximos Passos)

- **Testar `python main.py --sim ...` trocando `--sim` pelo cabo real** (ou o
  botão Conectar da GUI, "Init: fast") contra o motor de verdade. Importante:
  as capturas do Dia 1 (`generalReject` para os serviços `0xF0`, `0x82`,
  `0xFF`) não vieram do nosso `protocol.fast_init()`/`start_diagnostic_session()`
  — foram de tentativas anteriores (provavelmente do FiatECUScan). Nosso
  `StartCommunication` (`0x81`) e `StartDiagnosticSession` (`0x10`) ainda não
  foram testados contra o hardware real nenhuma vez.
- Se o motor responder `generalReject` (0x10) ao nosso `StartDiagnosticSession`,
  capturar o request/response real e ajustar o `session_type` em
  `protocol.DEFAULT_DIAGNOSTIC_SESSION_TYPE` (hoje `0x81`, placeholder)
- Testar os pinos 12/13 com a chave seletora para capturar o módulo de Alarme/Travamento e validar o pareamento de telecomando
- Confirmar o algoritmo Seed/Key real do alarme contra o hardware

