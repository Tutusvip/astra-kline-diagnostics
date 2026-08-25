# Fase 1 — Core de Protocolo + Serviços de Diagnóstico

## O que foi implementado

- Pacote `astra_kline/` substituindo o script único `astra_kline.py`.
- `transport.py`: interface `ITransport` com duas implementações —
  `RealSerialTransport` (pyserial, cabo KKL 409.1) e `SimulatedTransport`
  (ECU falsa em memória, sem hardware). Ambas expõem a mesma interface,
  então protocolo e serviços não sabem qual está por trás.
- `framing.py`: checksum (soma módulo 256), `KW82Frame` (payload +
  checksum, leitura por timeout entre bytes) e `KWP2000Frame` (cabeçalho
  com formato/tamanho, endereçamento físico, leitura por tamanho
  explícito), além de encode/decode de DTC no formato SAE J2012.
- `ecu_sim.py`: `SimulatedECU`, um módulo fake que responde ao 5-baud
  init e aos serviços 0x1A (ECU ID), 0x18 (Read DTC), 0x14 (Clear DTC) e
  0x21 (Measuring Blocks — RPM e temperatura do motor).
- `protocol.py`: 5-baud init (ISO 9141-2), detecção de protocolo a
  partir dos KeyBytes, e `send_and_receive` — que trata o eco half-duplex
  de forma robusta (drena e valida o eco antes de interpretar a resposta
  real, levantando `EchoMismatchError` em caso de divergência).
- `services.py`: `read_ecu_id`, `read_dtcs`, `clear_dtcs`,
  `read_measuring_block` — a camada que a GUI (Fase 3) vai chamar.

## Por que um transporte simulado

O cabo físico ainda não chegou. Para não travar o desenvolvimento,
`SimulatedTransport` + `SimulatedECU` reproduzem o comportamento de uma
ECU respondendo ao 5-baud init e aos serviços de diagnóstico, permitindo
testar toda a lógica de framing, timing e tratamento de eco sem
hardware. Quando o cabo chegar, a troca é só de configuração: usar
`RealSerialTransport(port="COM3")` no lugar de `SimulatedTransport(...)`
— nenhuma linha de `protocol.py` ou `services.py` muda.

## Detecção de protocolo (KW82 vs KWP2000)

A regra atual (`protocol.detect_protocol`) é um placeholder: KeyBytes
iguais → KW82, KeyBytes diferentes → KWP2000. Isso ainda não foi
validado contra os módulos reais do Astra G — quando tivermos capturas
reais (com o cabo em mãos), essa regra deve ser revisada.

## Como rodar os testes automatizados

```bash
pip install -r requirements.txt
pytest -v
```

Todos os testes rodam contra `SimulatedTransport`, sem precisar do cabo.

## Como rodar a CLI manualmente

Modo simulado (sem cabo):

```bash
python main.py --sim --module motor
python main.py --sim --module alarme
python main.py --sim --module imobilizador
```

Modo real (quando o cabo estiver conectado, chave seletora na posição
correta):

```bash
python main.py --port COM3 --module motor
```

## Rodando via Docker (opcional)

Para não precisar instalar Python/pyserial localmente, o modo `--sim` e
os testes automatizados também rodam em um container:

```bash
docker compose build
docker compose run --rm astra pytest -v
docker compose run --rm astra python main.py --sim --module motor
```

**Isso não cobre o modo com o cabo real (`--port COM3`).** Passar uma
porta serial USB para dentro de um container no Windows exige passos
extras (ex.: `usbipd` + WSL2) que não valem a pena enquanto estamos sem
o cabo. Quando o cabo chegar, rode `main.py --port COM3 ...` direto no
host, fora do Docker.

## Próximos passos

- Fase 2: Security Access (Seed/Key) e rotinas de pareamento de
  telecomando/chave no módulo de alarme.
- Fase 3: GUI em CustomTkinter/Tkinter com sniffer/logger em tempo real.
