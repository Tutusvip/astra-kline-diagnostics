# Astra G K-Line Diagnostics — Fase 1: Core de Protocolo + Serviços de Diagnóstico

Data: 2026-08-25
Status: Aprovado para implementação

## Contexto

Ferramenta em Python para engenharia reversa e diagnóstico da linha K do
Chevrolet Astra G (2001), usando um cabo VAG KKL 409.1 (FTDI FT232RL) com
chave seletora de pinos:

- Pino 7 — Motor / Injeção Eletrônica (ECU)
- Pino 8 — Alarme / Travamento Central / Telecomando
- Pino 12 — Imobilizador (Immo 1 / Immo 2)

Protocolos envolvidos: KW82 e KWP2000 (ISO 9141-2 / ISO 14230), a 10400 baud,
com rotina de 5 Baud Init para acordar o módulo.

O projeto parte de um script único existente, `astra_kline.py`, que já
implementa: abertura de porta serial, 5-baud init básico, checksum simples,
envio de frame com leitura de eco, e um `read_ecu_id` de exemplo.

**Restrição atual: o cabo físico ainda não está disponível.** Todo o
desenvolvimento e teste desta fase precisa acontecer sem hardware real,
usando um transporte simulado que se comporta como uma ECU responderia.
Quando o cabo chegar, a troca para hardware real deve ser apenas uma
mudança de configuração (nome da porta), sem alterar a lógica de protocolo
ou serviços.

Esta é a Fase 1 de um projeto em 3 fases:

1. **Fase 1 (este documento):** core de protocolo + serviços de diagnóstico
   (framing robusto, tratamento de eco half-duplex, Read DTC, Clear DTC,
   Measuring Blocks).
2. **Fase 2:** Security Access (Seed/Key) e rotinas de pareamento de
   telecomando/chave no módulo de alarme (Pino 8).
3. **Fase 3:** GUI em CustomTkinter/Tkinter para conectar, alternar módulos
   e monitorar tráfego hexadecimal em tempo real (sniffer/logger).

## Objetivo da Fase 1

Substituir o script único por um pacote modular (`astra_kline/`) que:

- Trata o eco half-duplex da Linha K de forma robusta (drena e valida o eco
  antes de interpretar a resposta real do módulo).
- Detecta automaticamente o protocolo (KW82 vs KWP2000) a partir dos
  KeyBytes retornados no 5-baud init.
- Monta e interpreta frames corretamente para cada protocolo, com
  checksum.
- Implementa os serviços de diagnóstico: Read DTC, Clear DTC, Read
  Measuring Block, Read ECU Identification.
- Pode ser exercitado integralmente sem o cabo físico, via um transporte
  simulado que emula uma ECU respondendo de forma plausível.
- É testável com pytest, cobrindo o fluxo completo conectar → ler DTC →
  limpar DTC → confirmar limpo.

Fora de escopo nesta fase: Security Access/PIN, pareamento de
telecomando, e qualquer interface gráfica (ficam para as Fases 2 e 3).

## Estrutura de arquivos

```
astra_kline/
  __init__.py
  transport.py       # ITransport; RealSerialTransport (pyserial); SimulatedTransport
  ecu_sim.py          # ECU falsa: 5-baud init, DTCs fake, measuring blocks fake
  timing.py           # constantes ISO 14230 (P1-P4) e ISO 9141 (W1-W5)
  protocol.py         # 5-baud init, detecção de protocolo, tratamento de eco
  framing.py          # FrameCodec (interface) + KW82Frame + KWP2000Frame
  services.py         # ReadDTC, ClearDTC, ReadMeasuringBlock, ReadECUIdentification
  errors.py           # KLineTimeoutError, EchoMismatchError, NegativeResponseError
docs/
  fase1-core-protocolo.md   # o que foi feito, por quê, como testar (real e simulado)
tests/
  test_framing.py
  test_protocol.py
  test_services.py
main.py               # CLI simples para exercitar tudo (real ou --sim)
```

## Componentes

### `transport.py` — Camada de transporte

Interface comum (`ITransport`) com os métodos mínimos que o resto do
sistema precisa: `write(bytes)`, `read(n, timeout)`, `read_available()`,
`open()`, `close()`.

- `RealSerialTransport`: implementação com pyserial. Encapsula a
  particularidade de abrir a porta a 5 baud (via troca temporária de
  `baudrate`) para o wake-up e depois reabrir a 10400 baud — mesma técnica
  já usada no script atual, só isolada aqui.
- `SimulatedTransport`: não usa hardware nenhum. Mantém um buffer de
  bytes "pendentes de eco" e delega para uma instância de `ecu_sim.py` a
  geração da resposta real, com um pequeno delay artificial para simular
  o tempo de resposta do módulo.

Qualquer código acima desta camada (protocol, services) não sabe nem se
importa qual transporte está por trás — só usa a interface `ITransport`.

### `ecu_sim.py` — ECU simulada

Um objeto `SimulatedECU` que decide como reagir a cada estímulo:

- Ao receber o byte de wake-up do 5-baud init, responde com Sync Byte
  (0x55) + dois KeyBytes configuráveis (para simular KW82 ou KWP2000,
  dependendo de qual módulo estamos "simulando" — motor, alarme ou
  imobilizador).
- Ao receber um frame de Read DTC, devolve uma resposta com 1-2 DTCs fake
  (ex.: representando algo como P0300) codificados no formato do
  protocolo detectado.
- Ao receber um frame de Clear DTC, devolve um ACK positivo e passa a
  responder "sem DTCs" nas leituras seguintes (estado interno simples).
- Ao receber um frame de Measuring Block, devolve valores fake plausíveis
  (ex.: RPM, temperatura do motor) codificados em bytes.
- Para comandos não reconhecidos, devolve uma resposta negativa (0x7F +
  código de erro), para que o tratamento de `NegativeResponseError` também
  seja exercitado nos testes.

Isso não busca ser uma emulação fiel do firmware real da GM/Opel — é uma
contraparte de testes que fala o protocolo certo e reage de forma
consistente, o suficiente para validar toda a lógica de framing, eco e
serviços antes de termos o cabo.

### `timing.py` — Constantes de tempo

Constantes nomeadas para os tempos definidos nas normas, usadas por
`protocol.py`:

- ISO 14230 (KWP2000): P1 (inter-byte na ECU), P2 (tempo de resposta),
  P3 (tempo entre mensagens do tester), P4 (inter-byte no tester).
- ISO 9141-2: W1-W5 (tempos da sequência de 5-baud init: W1 espera antes
  do sync, W4 espera antes de enviar o complemento de KB2, W5 antes de
  reenviar wake-up em caso de falha).

Cada constante documentada com seu valor em ms e uma referência de onde
vem (norma/seção), para servir de referência rápida no resto do código.

### `protocol.py` — Inicialização e tratamento de eco

- `slow_5baud_init(transport, target_address)`: reimplementação da lógica
  já existente no script atual, mas usando `ITransport` (funciona igual
  com transporte real ou simulado) e os tempos de `timing.py`.
- `detect_protocol(kb1, kb2) -> ProtocolKind`: decide `KW82` ou `KWP2000`
  a partir dos KeyBytes (regra inicial documentada no código; ajustável
  quando tivermos capturas reais dos módulos do Astra).
- `send_and_receive(transport, codec, payload)`: função central do
  tratamento de eco robusto —
  1. Monta o frame com `codec.build(payload)`.
  2. Escreve no transporte.
  3. Lê exatamente `len(frame)` bytes de volta e compara byte a byte com o
     que foi enviado.
     - Se bater: eco confirmado, segue para o passo 4.
     - Se não bater ou der timeout: levanta `EchoMismatchError` com o
       que foi esperado vs. recebido (não tenta adivinhar/corrigir
       silenciosamente).
  4. Lê a resposta real do módulo respeitando P2 (tempo mínimo de
     resposta) e P3 (tempo entre mensagens), com um retry curto se a
     leitura vier vazia dentro da janela de P2.
  5. Usa `codec.parse(raw)` para extrair o payload; se o serviço vier
     negado (0x7F), levanta `NegativeResponseError` com o código de erro
     recebido.

### `framing.py` — Codecs de frame

Interface comum `FrameCodec` com `build(payload: bytes) -> bytes` e
`parse(raw: bytes) -> ParsedFrame` (`ParsedFrame` guarda header, payload e
se é resposta positiva/negativa).

- `KW82Frame`: formato mais simples (o que já existe hoje: payload +
  checksum de 1 byte).
- `KWP2000Frame`: formato com byte de formato/tamanho no cabeçalho
  (conforme ISO 14230-2), endereço de origem/destino quando aplicável, e
  checksum.

Ambos compartilham o helper de checksum (soma módulo 256).

### `services.py` — Serviços de diagnóstico

Funções de alto nível que combinam `protocol` + `framing`:

- `read_ecu_id(transport, codec)` — Service 0x1A.
- `read_dtcs(transport, codec)` — lê e decodifica a lista de DTCs
  presentes, devolvendo uma lista de objetos `DTC(code, status)` com o
  código já traduzido para o formato legível (ex. "P0300").
- `clear_dtcs(transport, codec)` — Service 0x14, confirma resposta
  positiva.
- `read_measuring_block(transport, codec, block_id)` — devolve os valores
  brutos e, quando souber decodificá-los, valores com unidade (ex. RPM,
  °C).

Essa é a camada que a GUI (Fase 3) vai chamar diretamente — não deve
conhecer detalhes de framing ou de transporte.

### `errors.py` — Exceções específicas

- `KLineTimeoutError` — nenhuma resposta dentro do tempo esperado.
- `EchoMismatchError` — o eco lido não bate com o que foi enviado.
- `NegativeResponseError` — o módulo respondeu 0x7F com um código de
  erro (guarda o código para inspeção/log).

Por ora essas exceções apenas se propagam com mensagens claras; o
tratamento amigável (mostrar isso numa GUI, por exemplo) fica para a
Fase 3.

## Fluxo de dados (exemplo: Read DTC)

```
main.py / futura GUI
   -> services.read_dtcs(transport, codec)
        -> protocol.send_and_receive(transport, codec, payload=[0x18 ...])
             -> codec.build(payload)         # framing.py
             -> transport.write(frame)        # transport.py (real ou simulado)
             -> transport.read(len(frame))    # drena e valida eco
             -> transport.read(...)           # lê resposta real
             -> codec.parse(raw)              # framing.py
        <- ParsedFrame(payload=DTC bytes)
   <- lista de DTC(code="P0300", status=...)
```

Com `SimulatedTransport`, o mesmo fluxo roda ponta a ponta sem hardware,
porque `ecu_sim.py` responde no lugar do módulo real.

## Testes

`tests/` usando pytest e `SimulatedTransport` + `SimulatedECU`:

- `test_framing.py`: checksum e build/parse de `KW82Frame` e
  `KWP2000Frame` isoladamente (sem transporte).
- `test_protocol.py`: 5-baud init com sucesso e com falha (ECU simulada
  não responde / responde KeyBytes diferentes), detecção de protocolo,
  `EchoMismatchError` quando o eco simulado é corrompido de propósito.
- `test_services.py`: fluxo completo — conectar, `read_ecu_id`,
  `read_dtcs` (retorna DTCs fake), `clear_dtcs`, `read_dtcs` de novo
  (retorna vazio), `read_measuring_block`.

`main.py` oferece uma CLI mínima (`python main.py --sim` ou
`python main.py --port COM3`) para rodar o fluxo manualmente e ver os
logs hex de TX/RX, útil tanto agora (modo simulado) quanto quando o cabo
chegar (modo real).

## Documentação

`docs/fase1-core-protocolo.md` explica, em português, o que foi
implementado, por que cada decisão de design foi tomada (em especial o
tratamento de eco e a detecção de protocolo), e como rodar tanto os
testes automatizados quanto a CLI manual nos dois modos (simulado e
real). Serve como o registro "passo a passo" desta fase.

## Fora de escopo (fases futuras)

- Security Access (Seed/Key) e envio de PIN — Fase 2.
- Pareamento de telecomando/chave no módulo de alarme — Fase 2.
- Interface gráfica (CustomTkinter/Tkinter) e sniffer em tempo real —
  Fase 3.
- Mapeamento fiel de endereços de memória e identificadores específicos
  do ATWS (isso depende de capturas reais do veículo, feitas com o cabo
  em mãos).
