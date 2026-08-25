# Fase 2 — Security Access + Pareamento de Telecomando

## O que foi implementado

- `astra_kline/errors.py`: `SecurityAccessDeniedError` e `SecurityAccessLockedError`.
- `astra_kline/security_access.py`: fluxo Request Seed -> Compute Key -> Send Key
  (KWP2000 Service 0x27), com `SeedKeyAlgorithm` como interface plugável.
- `astra_kline/remote_pairing.py`: `learn_new_key`, que exige Security Access prévio.
- `SimulatedECU` (Fase 1) ganhou suporte a Service 0x27 (com lockout após 3 tentativas
  invalidas) e a rotina de pareamento (Service 0x31), permitindo testar todo o fluxo
  sem o cabo físico.

## Sobre os placeholders (IMPORTANTE)

**O algoritmo `XorSeedKeyAlgorithm` e o ID de rotina `0xE0` NÃO são os valores reais
usados pelos módulos do Astra G.** São placeholders que existem apenas para exercitar
o fluxo de ponta a ponta contra a ECU simulada. Quando o cabo físico chegar:

1. Capturar o handshake real de Security Access do módulo de alarme (Pino 8) com um
   sniffer (o próprio `SimulatedTransport`/`RealSerialTransport` já loga TX/RX em hex).
2. Implementar uma nova classe `SeedKeyAlgorithm` com o algoritmo real observado.
3. Descobrir o ID real da rotina de pareamento (ou o serviço correto, se não for
   `0x31`) a partir de capturas com uma ferramenta original (ex.: OP-COM) ou por
   engenharia reversa do firmware.

## Como rodar os testes

```bash
pip install -r requirements.txt
pytest -v
```

## Como rodar a CLI manualmente

```bash
python main.py --sim --module alarme --pair
```

Com Docker:

```bash
docker compose run --rm astra python main.py --sim --module alarme --pair
```

## Próximos passos

- Fase 3: GUI em CustomTkinter/Tkinter com sniffer/logger em tempo real.
