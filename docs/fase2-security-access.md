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
   sniffer (o próprio `SimulatedTransport`/`RealSerialTransport` já loga TX/RX em hex,
   e a GUI da Fase 3 mostra o seed/key em tempo real no painel de resultados).
2. Testar os candidatos já disponíveis em `security_access.available_algorithms()`
   contra o seed/key real capturado, antes de implementar algo novo do zero.
3. Descobrir o ID real da rotina de pareamento (ou o serviço correto, se não for
   `0x31`) a partir de capturas com uma ferramenta original (ex.: OP-COM) ou por
   engenharia reversa do firmware.

### Candidatos de algoritmo (pesquisa em projetos open-source)

`security_access.py` inclui, além do `XorSeedKeyAlgorithm` original, mais quatro
implementações (`RotateLeftSeedKeyAlgorithm`, `RotateRightSeedKeyAlgorithm`,
`ByteSwapSeedKeyAlgorithm`, `AddConstantSeedKeyAlgorithm`) e uma função
`available_algorithms()` que lista todos prontos para uso. Elas foram adicionadas com
base em pesquisa nos blocos de construção documentados pela comunidade para a família
de algoritmos seed/key da GM (ex.: o projeto
[gm-2byte-calculator](https://github.com/ScoobyPippen/gm-2byte-calculator)), já que a
Opel era parte da GM na época do Astra G (2001):

- **`XorSeedKeyAlgorithm(0xFF)`** — com esse valor, equivale a um NOT bit a bit do
  seed inteiro, o mesmo que o "Algoritmo 0" documentado nessa família — o mais simples
  dos algoritmos conhecidos.
- Os demais blocos de construção genéricos (rotação de bits, byte-swap, soma de
  constante) são combinações comuns nessa família — nenhum foi validado.
- **`GmAlgorithmBSeedKeyAlgorithm`** — este é o candidato mais forte encontrado até
  agora: é um algoritmo real e específico (não um bloco de construção genérico),
  documentado publicamente como "Algorithm 0x0B" / "Class 2 algo B" numa thread da
  comunidade GM ([pcmhacking.net](https://web.archive.org/web/20210516120728/https://pcmhacking.net/forums/viewtopic.php?f=4&t=5876&start=30),
  recuperada via Wayback Machine já que o site bloqueia acesso direto), e **confirmado
  por um usuário da própria thread como usado numa ECU Corsa C / Barina XC tipo E55**
  — GM-Europa, a mesma geração de plataforma do Astra G (2001). Os passos (`shift left
  2, shift right 14, OR, +0xB6B6, byte-swap, -0xFDDA`) foram verificados
  matematicamente contra o par de exemplo publicado (seed `0x1234` → key `0x8925`) e
  batem exatamente — é o candidato com maior chance de ser o algoritmo real (ou próximo
  dele) entre os disponíveis, mas **ainda não confirmado contra o Astra G especificamente**.

**Nenhum desses algoritmos foi confirmado contra hardware real do Astra G.** São
hipóteses informadas por pesquisa, não certezas — o único jeito de confirmar é
comparando a saída de cada um contra uma captura real de seed/key do módulo de alarme
do Astra. Ao testar quando o cabo chegar, comece por `gm_algorithm_b_corsa_c` (o mais
plausível) antes dos blocos de construção genéricos.

### Outro ponto de atenção descoberto na pesquisa (sem correção de código possível ainda)

A regra de detecção de protocolo da Fase 1 (`protocol.detect_protocol`: KeyBytes
iguais → KW82) provavelmente está errada. A documentação do
[freediag](https://github.com/fenugrec/freediag/blob/master/scantool/diag_l2_iso9141.c)
mostra que pares de KeyBytes iguais (`0x08 0x08` ou `0x94 0x94`) são o padrão **normal**
em veículos ISO9141-2/KWP2000 compatíveis — não um sinal especial de "KW82". Isso só
pode ser corrigido com uma captura real dos KeyBytes retornados pelos módulos do Astra.

Também vale registrar um risco de hardware pendente de validação: a documentação do
freediag sobre cabos "burros" baseados em FTDI
([dumb_interfaces.txt](https://github.com/fenugrec/freediag/blob/master/doc/dumb_interfaces.txt))
alerta que abrir a porta serial literalmente a 5 baud (como `RealSerialTransport.
send_wakeup_byte` faz hoje) costuma não funcionar em adaptadores USB-serial — o baud
rate é baixo demais para a maioria dos drivers aceitarem. Ferramentas reais como o
freediag bit-bangam o sinal manualmente (via toggle de RTS/DTR com temporização
precisa) em vez de confiar no gerador de baud da UART. Isso só pode ser confirmado
(e corrigido, se necessário) quando o cabo físico chegar.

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
