# Astra K-Line Diagnostics

Ferramenta Python de engenharia reversa e diagnóstico automotivo para a linha K
(K-Line) do Chevrolet/Opel Astra G (2001), via cabo VAG KKL 409.1 (chip FTDI
FT232RL). Cobre 5-baud init (ISO 9141-2), os protocolos KW82 e KWP2000
(ISO 14230), leitura/limpeza de DTCs, blocos de medição, Security Access
(Seed/Key) e pareamento de telecomando — com GUI, CLI e um `.exe` portátil.

**Status:** todo o core foi desenvolvido e testado sem o cabo físico ainda
disponível, usando um transporte simulado (`SimulatedTransport` +
`SimulatedECU`). Vários valores (algoritmo de Security Access, endereços de
módulo, ID de rotina de pareamento) são **placeholders documentados**,
escolhidos com base em pesquisa em projetos open-source e fóruns da
comunidade — não confirmados contra hardware real. Ver
[docs/melhorias-futuras.md](docs/melhorias-futuras.md) e as seções "placeholder"
em cada doc de fase para o que falta validar quando o cabo chegar.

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

- Cabo VAG KKL 409.1 (chip FTDI FT232RL) com chave seletora de pinos:
  - Pino 7 = Motor / ECU
  - Pino 8 = Alarme / Travamento Central / Telecomando
  - Pino 12 = Imobilizador (Immo 1/2) — **mapeamento de pino ainda não
    confirmado como universal**, ver ressalva em
    [docs/fase1-core-protocolo.md](docs/fase1-core-protocolo.md#mapeamento-de-pinos-ressalva-descoberta-na-pesquisa)
- Comunicação serial a 10400 baud, com 5-baud init bit-bangado manualmente
  (não via `baudrate=5`, que a maioria dos adaptadores USB-serial não suporta)

## O que ainda depende do cabo físico

- Confirmar a regra de detecção KW82 vs KWP2000 (a atual é uma suposição)
- Confirmar qual dos algoritmos em `security_access.available_algorithms()`
  (se algum) é o real do módulo de alarme
- Confirmar o ID real da rotina de pareamento de telecomando (hoje `0x31`/`0xE0`, placeholder)
- Confirmar os endereços reais de módulo (motor/alarme/imobilizador)
