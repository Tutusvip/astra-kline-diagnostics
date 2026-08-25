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
  real, levantando `EchoMismatchError` em caso de divergência) e trata
  `busyRepeatRequest` (0x21, reenvia a mensagem) e `responsePending` (0x78,
  só espera mais) como sinais de "tente de novo"/"aguarde", não como
  falhas fatais — comportamento confirmado lendo o código-fonte real do
  [freediag](https://github.com/fenugrec/freediag/blob/master/scantool/diag_l2_iso14230.c).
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

**Atualização (pesquisa em projetos open-source):** essa regra provavelmente
está errada. O código-fonte do
[freediag](https://github.com/fenugrec/freediag/blob/master/scantool/diag_l2_iso9141.c)
mostra que pares de KeyBytes iguais (`0x08 0x08` ou `0x94 0x94`) são o padrão
**normal** em veículos ISO9141-2/KWP2000 compatíveis, não um sinal especial de
"KW82". `detect_protocol` continua como está por enquanto (não há dado melhor
sem uma captura real), mas não confie nela às cegas quando o cabo chegar.

## Mapeamento de pinos: ressalva descoberta na pesquisa

O mapeamento original (Pino 7 = Motor, Pino 8 = Alarme, Pino 12 = Imobilizador)
veio da chave seletora do cabo, mas uma pesquisa no
[pinout genérico do conector OBD2 da Opel](https://pinoutguide.com/CarElectronics/opel_obd2_diag_pinout.shtml)
mostra que **vários pinos do conector (2, 3, 7, 8, 9, 11, 12, 13) carregam K-Line**,
cada um ligado a módulos diferentes dependendo do modelo/ano — e nessa tabela
genérica, o imobilizador aparece nos pinos 3 e 13, não no 12. Isso sugere que
o mapeamento de pinos pode variar por submodelo/ano dentro da própria família
Opel, então o mapeamento atual (vindo da chave seletora do cabo, presumivelmente
já testada/documentada para o Astra G especificamente) deve ser tratado como a
melhor informação disponível, mas não como universal — vale confirmar contra o
manual/chicote do veículo real quando possível.

**Sobre a "W-Line" do imobilizador:** uma pesquisa mais profunda encontrou a frase
recorrente *"The immobiliser and the Engine ECU is connected together via a
W-Line (W de Wegfahrsperre, 'imobilizador' em alemão)"*, repetida em guias de
programação OP-COM. A leitura mais provável (sem uma fonte primária/esquema
elétrico oficial para confirmar 100%) é que a W-Line é um **fio interno do
chicote, entre o módulo do imobilizador e a ECU do motor** — não um pino exposto
no conector OBD2 — e que o handshake por essa linha acontece automaticamente
entre os dois módulos depois que cada um é programado separadamente pela própria
porta K-Line (pino 7, no caso da ECU). **Isso é uma boa notícia**: não indica que
a arquitetura desta ferramenta (falar com cada módulo via K-Line, um de cada vez)
esteja fundamentalmente errada — mas também não foi confirmado com uma fonte
técnica primária, então trate como incerteza documentada, não como fato resolvido.

## 5-baud init via bit-banging (não via baudrate=5)

`RealSerialTransport.send_wakeup_byte` **não** abre a porta serial a
`baudrate=5` — isso foi corrigido depois de confirmar (documentação da FTDI)
que o driver VCP padrão da FTDI suporta no mínimo ~183 baud, bem acima de 5.
Abrir a porta a 5 baud de verdade não funcionaria no cabo KKL 409.1 (chip
FT232RL).

Em vez disso, o wake-up é feito via **bit-banging manual**: a porta é aberta
num baud rate qualquer (só para inicializar o driver) e a linha TX é
controlada diretamente através de `serial.break_condition` (que força a
linha para nível baixo/alto independente do baud rate configurado),
alternando entre nível baixo/alto por exatos 200ms por bit (1/5 segundos,
correspondente a 5 baud), na ordem de um frame UART padrão: start bit baixo,
8 bits de dados (LSB primeiro), stop bit alto. A função `_uart_frame_levels`
em `transport.py` calcula essa sequência e é testada isoladamente (sem
hardware).

**Isso ainda não foi validado contra o cabo real** — a lógica está correta
em teoria (baseada em como ferramentas como o freediag fazem isso), mas a
precisão do `time.sleep()` do Python pode sofrer pequena variação (alguns
ms) por causa do agendador do SO, o que só pode ser confirmado como
suficiente (ou não) quando o cabo chegar.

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
