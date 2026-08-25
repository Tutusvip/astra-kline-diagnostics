# Astra G K-Line Diagnostics — Fase 3: GUI (CustomTkinter) + Sniffer/Logger

Data: 2026-08-25
Status: Aprovado para implementação (autonomia delegada pelo usuário)

## Contexto

Últimas duas fases entregaram: core de protocolo + serviços de diagnóstico (Fase 1) e
Security Access + pareamento de telecomando (Fase 2), tudo testável sem o cabo físico
via `SimulatedTransport`/`SimulatedECU`. Esta é a última fase pedida originalmente: uma
interface gráfica que permita conectar, alternar entre módulos (motor/alarme/
imobilizador), disparar as operações já implementadas (ler ECU ID, ler/limpar DTCs,
pareamento) e acompanhar o tráfego hexadecimal em tempo real (sniffer/logger).

Ambiente de desenvolvimento: `tkinter` e `customtkinter` foram verificados como
funcionais neste ambiente (é possível criar e destruir janelas de forma automatizada,
sem interação humana), o que permite testes automatizados que constroem a janela e
chamam a lógica de conexão/ações diretamente — mas **não substituem uma verificação
visual manual do usuário**, já que layout e UX não são coisas que testes automatizados
validam bem.

## Objetivo da Fase 3

- `astra_kline/logging_transport.py`: um decorator `LoggingTransport` que envolve
  qualquer `ITransport` (real ou simulado) e notifica um callback a cada `write`/`read`
  com a direção (`TX`/`RX`) e os bytes — a base do sniffer, reaproveitando a interface já
  existente, sem modificar `transport.py`, `protocol.py` ou `services.py`.
- `gui/app.py`: uma janela CustomTkinter (`AstraApp`) com:
  - Painel de conexão: modo simulado/real, porta, seletor de módulo
    (motor/alarme/imobilizador), botão Conectar/Desconectar, status.
  - Painel de ações: Ler ECU ID, Ler DTCs, Limpar DTCs, Pareamento — cada uma roda em
    thread de background (evita travar a interface) e imprime o resultado num painel de
    saída.
  - Painel de tráfego: uma caixa de texto rolável mostrando cada TX/RX em hexadecimal,
    em tempo real, alimentada pelo `LoggingTransport`.
- `gui_main.py`: ponto de entrada (`python gui_main.py`) que sobe a janela.
- Testes automatizados cobrindo `LoggingTransport` (lógica pura) e um "smoke test" da
  GUI que constrói a janela escondida e invoca diretamente os métodos de
  conectar/ler DTCs (sem depender do event loop do Tkinter rodando de verdade),
  verificando que os textos esperados aparecem nos painéis.

Fora de escopo: qualquer coisa que dependa do cabo físico ou de captura real de
barramento (permanece igual à Fase 1/2 — tudo roda contra `SimulatedTransport` por
padrão; o modo real via `RealSerialTransport` fica disponível na GUI mas só pode ser
validado quando o cabo chegar).

## Arquitetura

```
gui_main.py                    # entry point: python gui_main.py
gui/
  __init__.py
  app.py                       # AstraApp(ctk.CTk)
astra_kline/
  logging_transport.py         # NOVO: LoggingTransport(ITransport)
tests/
  test_logging_transport.py
  test_gui_app.py
```

`LoggingTransport` fica em `astra_kline/` (não em `gui/`) porque é lógica de domínio —
um decorator de transporte — reutilizável fora da GUI (ex.: um futuro CLI com
`--verbose` poderia usá-lo também). `gui/` contém só código de interface.

### `logging_transport.py`

```
LogCallback = Callable[[str, bytes], None]  # ("TX" | "RX", bytes)

class LoggingTransport(ITransport):
    def __init__(self, inner: ITransport, on_log: LogCallback): ...
    # delega open/close/write/read/read_available/send_wakeup_byte para `inner`,
    # chamando on_log("TX", data) antes de cada write/send_wakeup_byte, e
    # on_log("RX", data) depois de cada read/read_available que retornar bytes.
```

Não filtra eco: como na Linha K real, o que é lido de volta inclui tanto o eco do que
foi enviado quanto a resposta real do módulo — é isso que um sniffer real mostraria, e
separar os dois é responsabilidade da camada de protocolo, não do sniffer.

### `gui/app.py` — `AstraApp`

Duas filas (`queue.Queue`) desacoplam threads de background da thread principal do
Tkinter (obrigatório: widgets só podem ser atualizados na thread principal):

- `_traffic_queue`: alimentada pelo callback do `LoggingTransport`, uma linha por
  chamada de `write`/`read`.
- `_output_queue`: alimentada pelos workers de ação (conectar, ler DTCs, etc.) com
  mensagens de alto nível (sucesso/erro).

Um `self.after(100, self._poll_queues)` recorrente drena as duas filas e atualiza os
respectivos `CTkTextbox` a cada 100ms.

Cada ação (Conectar, Ler ECU ID, Ler DTCs, Limpar DTCs, Pareamento) roda seu trabalho
real (`_connect_worker`, `_read_dtcs_worker`, etc.) em uma `threading.Thread(daemon=True)`
disparada pelo `command=` do botão — essas funções `_worker` contêm toda a lógica e não
tocam em widgets diretamente (só enfileiram texto ou usam `self.after(0, ...)` para as
poucas mudanças de estado que precisam rodar na thread principal, como habilitar
botões após conectar). Isso também as torna testáveis chamando-as diretamente, sem
precisar de threads reais nos testes.

Os botões de ação começam desabilitados e só são habilitados após conectar com
sucesso; o botão de pareamento assume o módulo 'alarme' mas funciona com qualquer
módulo selecionado (a ECU simulada responde da mesma forma a Security Access
independente do módulo — a diferença real entre módulos só existe no hardware real).

## Testes

- `test_logging_transport.py`: verifica que `write` dispara `on_log("TX", ...)` antes
  de delegar, que `read` dispara `on_log("RX", ...)` só quando há bytes (não loga
  leituras vazias/timeout), e que `send_wakeup_byte` também loga como TX.
- `test_gui_app.py`: cria `AstraApp` (a janela fica escondida via `withdraw()` logo
  após `__init__`, sem chamar `mainloop()`), chama `app._connect_worker()`
  diretamente com o modo simulado marcado, usa `app.update()` para processar o
  `after(0, ...)` pendente, chama `app._poll_queues()` uma vez para drenar as filas
  sem esperar o timer, e verifica o conteúdo dos textboxes e o estado dos botões.
  Repete o padrão para `_read_dtcs_worker`. Ao final, `app.destroy()`.

**Isso não substitui testar a janela manualmente** — os testes verificam a lógica por
trás dos botões, não o layout, o encadeamento real de threads, nem a experiência de uso.
O usuário deve rodar `python gui_main.py` e conferir visualmente antes de considerar a
Fase 3 "pronta para uso".

## Fora de escopo

- Qualquer verificação com o cabo físico real.
- Persistência de logs de tráfego em arquivo (pode ser um incremento futuro, não pedido
  originalmente).
