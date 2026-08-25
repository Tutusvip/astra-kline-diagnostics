# Astra K-Line Fase 3: GUI (CustomTkinter) + Sniffer/Logger — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar uma interface gráfica (CustomTkinter) que conecta, alterna entre módulos (motor/alarme/imobilizador), dispara as operações já existentes (ler ECU ID, ler/limpar DTCs, pareamento) e mostra o tráfego hexadecimal TX/RX em tempo real.

**Architecture:** Um decorator `LoggingTransport` (implementa `ITransport`) intercepta bytes de qualquer transporte (real ou simulado) e notifica um callback — a base do sniffer. A janela `AstraApp` roda cada operação em uma thread de background e usa duas `queue.Queue` (tráfego e saída) drenadas por um `after()` recorrente na thread principal do Tkinter, evitando travar a UI e respeitando a regra de só tocar widgets na thread principal.

**Tech Stack:** Python 3.11+, pytest, tkinter (built-in), customtkinter (nova dependência).

**Spec:** [docs/superpowers/specs/2026-08-25-astra-kline-fase3-design.md](../specs/2026-08-25-astra-kline-fase3-design.md)

## Global Constraints

- `LoggingTransport` não filtra eco: registra tudo que é lido de volta, exatamente como um sniffer real veria na Linha K.
- Nenhum widget pode ser tocado fora da thread principal do Tkinter — toda comunicação de threads de background para a UI passa por `queue.Queue` + `self.after(...)`.
- Testes automatizados da GUI chamam os métodos `_worker` diretamente (sem thread real) e usam `app.update()` + `app._poll_queues()` para processar filas/eventos pendentes sem depender de tempo real ou de `mainloop()`.
- Identificadores de código em inglês; mensagens de log/print, docstrings e comentários em português — mesma convenção das Fases 1 e 2.
- `customtkinter` entra em `requirements.txt`.

---

### Task 1: `LoggingTransport` — decorator de sniffer

**Files:**
- Create: `astra_kline/logging_transport.py`
- Create: `tests/test_logging_transport.py`
- Modify: `requirements.txt`

**Interfaces:**
- Consumes: `ITransport` (Fase 1, `astra_kline/transport.py`).
- Produces: `LogCallback = Callable[[str, bytes], None]`; `LoggingTransport(inner: ITransport, on_log: LogCallback)` implementando `ITransport` por completo.

- [ ] **Step 1: Escrever os testes (falhando)**

Criar `tests/test_logging_transport.py`:

```python
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.logging_transport import LoggingTransport
from astra_kline.transport import SimulatedTransport


def _make_logging_transport():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    inner = SimulatedTransport(ecu)
    events: list[tuple[str, bytes]] = []
    transport = LoggingTransport(inner, on_log=lambda direction, data: events.append((direction, data)))
    transport.open()
    return transport, events


def test_write_logs_as_tx_before_delegating():
    transport, events = _make_logging_transport()
    transport.write(bytes([0xAA]))
    assert events[0] == ("TX", bytes([0xAA]))


def test_read_logs_as_rx_when_data_returned():
    transport, events = _make_logging_transport()
    transport.write(bytes([0xAA]))
    events.clear()
    data = transport.read(1)
    assert data == bytes([0xAA])
    assert events == [("RX", bytes([0xAA]))]


def test_read_does_not_log_when_empty():
    transport, events = _make_logging_transport()
    events.clear()
    data = transport.read(1)
    assert data == b""
    assert events == []


def test_send_wakeup_byte_logs_as_tx():
    transport, events = _make_logging_transport()
    transport.send_wakeup_byte(0x01)
    assert events[0] == ("TX", bytes([0x01]))
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_logging_transport.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.logging_transport'`

- [ ] **Step 3: Implementar `astra_kline/logging_transport.py`**

```python
"""
Decorator de transporte que registra todo trafego TX/RX -- a base do
sniffer/logger da GUI (Fase 3). Funciona com qualquer ITransport (real ou
simulado), sem precisar modificar transport.py/protocol.py/services.py.
"""

from typing import Callable

from astra_kline.transport import ITransport

LogCallback = Callable[[str, bytes], None]  # ("TX" | "RX", bytes)


class LoggingTransport(ITransport):
    def __init__(self, inner: ITransport, on_log: LogCallback):
        self._inner = inner
        self._on_log = on_log

    def open(self) -> None:
        self._inner.open()

    def close(self) -> None:
        self._inner.close()

    def write(self, data: bytes) -> None:
        self._on_log("TX", data)
        self._inner.write(data)

    def read(self, size: int, timeout: float | None = None) -> bytes:
        data = self._inner.read(size, timeout=timeout)
        if data:
            self._on_log("RX", data)
        return data

    def read_available(self) -> bytes:
        data = self._inner.read_available()
        if data:
            self._on_log("RX", data)
        return data

    def send_wakeup_byte(self, address: int) -> None:
        self._on_log("TX", bytes([address]))
        self._inner.send_wakeup_byte(address)
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_logging_transport.py -v`
Expected: PASS (4 testes)

- [ ] **Step 5: Adicionar `customtkinter` a `requirements.txt`**

Adicionar a linha `customtkinter>=5.2` ao final de `requirements.txt`.

- [ ] **Step 6: Commit**

```bash
git add astra_kline/logging_transport.py tests/test_logging_transport.py requirements.txt
git commit -m "feat: LoggingTransport, decorator de sniffer para qualquer ITransport"
```

---

### Task 2: `AstraApp` — janela, conexão e sniffer

**Files:**
- Create: `gui/__init__.py`
- Create: `gui/app.py`
- Create: `tests/test_gui_app.py`

**Interfaces:**
- Consumes: `protocol.slow_5baud_init`, `protocol.make_codec` (Fase 1); `SimulatedECU`, `KWP2000Frame`, `RealSerialTransport`, `SimulatedTransport` (Fases 1); `LoggingTransport` (Task 1).
- Produces: `AstraApp(ctk.CTk)` com atributos `status_label`, `connect_button`, `action_buttons`, `output_box`, `traffic_box`, `sim_var`, `port_entry`, `module_var`; métodos `_connect_worker()`, `_on_connected()`, `_poll_queues()`.

- [ ] **Step 1: Escrever o teste de conexão (falhando)**

Criar `gui/__init__.py` vazio.

Criar `tests/test_gui_app.py`:

```python
from gui.app import MODULE_ADDRESSES, AstraApp


def _hidden_app() -> AstraApp:
    app = AstraApp()
    app.withdraw()
    return app


def test_connect_worker_in_simulated_mode_updates_status_and_output():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("motor")

        app._connect_worker()
        app.update()
        app._poll_queues()

        assert app.status_label.cget("text") == "Conectado"
        output_text = app.output_box.get("1.0", "end")
        assert "KWP2000" in output_text
        for button in app.action_buttons:
            assert button.cget("state") == "normal"
    finally:
        app.destroy()


def test_connect_worker_uses_correct_module_address():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("alarme")

        app._connect_worker()
        app.update()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "alarme" in output_text
    finally:
        app.destroy()
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_gui_app.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'gui.app'`

- [ ] **Step 3: Implementar `gui/app.py` (parte 1: janela, conexão, sniffer)**

```python
"""
Interface grafica (CustomTkinter) para o Astra K-Line Diagnostics.
Conecta, alterna entre modulos e mostra o trafego TX/RX em tempo real.
"""

import queue
import threading

import customtkinter as ctk

from astra_kline import protocol
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.logging_transport import LoggingTransport
from astra_kline.transport import RealSerialTransport, SimulatedTransport

MODULE_ADDRESSES = {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}


class AstraApp(ctk.CTk):
    def __init__(self):
        super().__init__()
        self.title("Astra G K-Line Diagnostics")
        self.geometry("900x600")

        self._transport = None
        self._codec = None
        self._traffic_queue: queue.Queue[str] = queue.Queue()
        self._output_queue: queue.Queue[str] = queue.Queue()

        self._build_widgets()
        self.after(100, self._poll_queues)

    def _build_widgets(self) -> None:
        conn_frame = ctk.CTkFrame(self)
        conn_frame.pack(fill="x", padx=10, pady=10)

        self.sim_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(conn_frame, text="Modo simulado", variable=self.sim_var).pack(side="left", padx=5)

        self.port_entry = ctk.CTkEntry(conn_frame, placeholder_text="COM3")
        self.port_entry.pack(side="left", padx=5)

        self.module_var = ctk.StringVar(value="motor")
        ctk.CTkOptionMenu(conn_frame, values=list(MODULE_ADDRESSES.keys()), variable=self.module_var).pack(
            side="left", padx=5
        )

        self.connect_button = ctk.CTkButton(conn_frame, text="Conectar", command=self._on_connect_clicked)
        self.connect_button.pack(side="left", padx=5)

        self.status_label = ctk.CTkLabel(conn_frame, text="Desconectado")
        self.status_label.pack(side="left", padx=15)

        actions_frame = ctk.CTkFrame(self)
        actions_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.action_buttons: list[ctk.CTkButton] = []

        body = ctk.CTkFrame(self)
        body.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        output_frame = ctk.CTkFrame(body)
        output_frame.pack(side="left", fill="both", expand=True, padx=(0, 5))
        ctk.CTkLabel(output_frame, text="Resultados").pack(anchor="w")
        self.output_box = ctk.CTkTextbox(output_frame, state="disabled")
        self.output_box.pack(fill="both", expand=True)

        traffic_frame = ctk.CTkFrame(body)
        traffic_frame.pack(side="left", fill="both", expand=True, padx=(5, 0))
        ctk.CTkLabel(traffic_frame, text="Trafego (sniffer)").pack(anchor="w")
        self.traffic_box = ctk.CTkTextbox(traffic_frame, state="disabled")
        self.traffic_box.pack(fill="both", expand=True)

    # ---- filas / thread principal ----

    def _poll_queues(self) -> None:
        while not self._traffic_queue.empty():
            self._append_text(self.traffic_box, self._traffic_queue.get_nowait())
        while not self._output_queue.empty():
            self._append_text(self.output_box, self._output_queue.get_nowait())
        self.after(100, self._poll_queues)

    def _append_text(self, box: ctk.CTkTextbox, line: str) -> None:
        box.configure(state="normal")
        box.insert("end", line + "\n")
        box.see("end")
        box.configure(state="disabled")

    def _on_transport_log(self, direction: str, data: bytes) -> None:
        self._traffic_queue.put(f"{direction} -> {data.hex(' ').upper()}")

    # ---- conexao ----

    def _on_connect_clicked(self) -> None:
        if self._transport is not None:
            self._disconnect()
            return
        threading.Thread(target=self._connect_worker, daemon=True).start()

    def _connect_worker(self) -> None:
        module = self.module_var.get()
        target_address = MODULE_ADDRESSES[module]

        if self.sim_var.get():
            codec = KWP2000Frame(target_address=target_address)
            ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
            inner_transport = SimulatedTransport(ecu)
        else:
            port = self.port_entry.get() or "COM3"
            inner_transport = RealSerialTransport(port=port)

        transport = LoggingTransport(inner_transport, self._on_transport_log)
        transport.open()

        try:
            info = protocol.slow_5baud_init(transport, target_address=target_address)
            codec = protocol.make_codec(info, target_address=target_address)
        except Exception as err:
            self._output_queue.put(f"[-] Falha ao conectar: {err}")
            transport.close()
            return

        self._transport = transport
        self._codec = codec
        self._output_queue.put(f"[+] Conectado ao modulo '{module}': protocolo {info.kind.value}")
        self.after(0, self._on_connected)

    def _on_connected(self) -> None:
        self.status_label.configure(text="Conectado")
        self.connect_button.configure(text="Desconectar")
        for button in self.action_buttons:
            button.configure(state="normal")

    def _disconnect(self) -> None:
        if self._transport is not None:
            self._transport.close()
        self._transport = None
        self._codec = None
        self.status_label.configure(text="Desconectado")
        self.connect_button.configure(text="Conectar")
        for button in self.action_buttons:
            button.configure(state="disabled")
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_gui_app.py -v`
Expected: PASS (2 testes)

- [ ] **Step 5: Commit**

```bash
git add gui/__init__.py gui/app.py tests/test_gui_app.py
git commit -m "feat: janela AstraApp com conexao e sniffer de trafego"
```

---

### Task 3: Botões de ação (Ler ECU ID, Ler/Limpar DTCs, Pareamento)

**Files:**
- Modify: `gui/app.py`
- Modify: `tests/test_gui_app.py`

**Interfaces:**
- Consumes: `services.read_ecu_id`, `services.read_dtcs`, `services.clear_dtcs` (Fase 1); `security_access.unlock`, `XorSeedKeyAlgorithm` (Fase 2); `remote_pairing.learn_new_key` (Fase 2).
- Produces: `AstraApp` ganha os métodos `_read_ecu_id_worker`, `_read_dtcs_worker`, `_clear_dtcs_worker`, `_pair_worker`, e os botões correspondentes populam `self.action_buttons` (inicialmente desabilitados, habilitados por `_on_connected`).

- [ ] **Step 1: Escrever os testes (falhando)**

Adicionar ao final de `tests/test_gui_app.py`:

```python
def test_read_dtcs_worker_reports_fake_dtc():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("motor")
        app._connect_worker()
        app.update()
        app._poll_queues()

        app._read_dtcs_worker()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "P0300" in output_text
    finally:
        app.destroy()


def test_clear_then_read_dtcs_worker_reports_no_dtcs():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("motor")
        app._connect_worker()
        app.update()
        app._poll_queues()

        app._clear_dtcs_worker()
        app._poll_queues()
        app._read_dtcs_worker()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "Nenhum DTC encontrado" in output_text
    finally:
        app.destroy()


def test_pair_worker_reports_success():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("alarme")
        app._connect_worker()
        app.update()
        app._poll_queues()

        app._pair_worker()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "Security Access concluido" in output_text
        assert "Pareamento concluido" in output_text
    finally:
        app.destroy()
```

- [ ] **Step 2: Rodar e confirmar falha**

Run: `pytest tests/test_gui_app.py -v`
Expected: FAIL com `AttributeError: 'AstraApp' object has no attribute '_read_dtcs_worker'`

- [ ] **Step 3: Implementar as mudanças em `gui/app.py`**

Adicionar aos imports no topo do arquivo:

```python
from astra_kline import remote_pairing, security_access, services
from astra_kline.security_access import XorSeedKeyAlgorithm
```

Substituir o corpo (hoje vazio) de `actions_frame` em `_build_widgets` — trocar

```python
        actions_frame = ctk.CTkFrame(self)
        actions_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.action_buttons: list[ctk.CTkButton] = []
```

por:

```python
        actions_frame = ctk.CTkFrame(self)
        actions_frame.pack(fill="x", padx=10, pady=(0, 10))
        self.action_buttons: list[ctk.CTkButton] = []

        actions = [
            ("Ler ECU ID", self._on_read_ecu_id_clicked),
            ("Ler DTCs", self._on_read_dtcs_clicked),
            ("Limpar DTCs", self._on_clear_dtcs_clicked),
            ("Pareamento", self._on_pair_clicked),
        ]
        for label, handler in actions:
            button = ctk.CTkButton(actions_frame, text=label, command=handler, state="disabled")
            button.pack(side="left", padx=5)
            self.action_buttons.append(button)
```

Adicionar ao final da classe (depois de `_disconnect`):

```python
    # ---- acoes ----

    def _run_in_background(self, fn) -> None:
        threading.Thread(target=fn, daemon=True).start()

    def _on_read_ecu_id_clicked(self) -> None:
        self._run_in_background(self._read_ecu_id_worker)

    def _read_ecu_id_worker(self) -> None:
        try:
            ecu_id = services.read_ecu_id(self._transport, self._codec)
            self._output_queue.put(f"[+] Identificacao do modulo: {ecu_id}")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao ler identificacao: {err}")

    def _on_read_dtcs_clicked(self) -> None:
        self._run_in_background(self._read_dtcs_worker)

    def _read_dtcs_worker(self) -> None:
        try:
            dtcs = services.read_dtcs(self._transport, self._codec)
            if dtcs:
                for dtc in dtcs:
                    self._output_queue.put(f"[+] DTC: {dtc.code} (status 0x{dtc.status:02X})")
            else:
                self._output_queue.put("[+] Nenhum DTC encontrado.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao ler DTCs: {err}")

    def _on_clear_dtcs_clicked(self) -> None:
        self._run_in_background(self._clear_dtcs_worker)

    def _clear_dtcs_worker(self) -> None:
        try:
            services.clear_dtcs(self._transport, self._codec)
            self._output_queue.put("[+] DTCs limpos com sucesso.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro ao limpar DTCs: {err}")

    def _on_pair_clicked(self) -> None:
        self._run_in_background(self._pair_worker)

    def _pair_worker(self) -> None:
        try:
            security_access.unlock(self._transport, self._codec, XorSeedKeyAlgorithm(0xFF))
            self._output_queue.put("[+] Security Access concluido.")
            remote_pairing.learn_new_key(self._transport, self._codec)
            self._output_queue.put("[+] Pareamento concluido.")
        except Exception as err:
            self._output_queue.put(f"[-] Erro no pareamento: {err}")
```

- [ ] **Step 4: Rodar e confirmar sucesso**

Run: `pytest tests/test_gui_app.py -v`
Expected: PASS (5 testes: 2 da Task 2 + 3 novos)

- [ ] **Step 5: Rodar a suite completa**

Run: `pytest -v`
Expected: PASS (todos os testes das Fases 1, 2 e 3 até aqui)

- [ ] **Step 6: Commit**

```bash
git add gui/app.py tests/test_gui_app.py
git commit -m "feat: botoes de acao na GUI (ecu id, dtcs, pareamento)"
```

---

### Task 4: Ponto de entrada e documentação da Fase 3

**Files:**
- Create: `gui_main.py`
- Create: `docs/fase3-gui.md`

**Interfaces:**
- Consumes: `gui.app.AstraApp` (Task 2/3).
- Produces: `python gui_main.py` sobe a janela e entra em `mainloop()`.

- [ ] **Step 1: Rodar a suite completa antes de finalizar**

Run: `pytest -v`
Expected: PASS (todos os testes das Fases 1, 2 e 3)

- [ ] **Step 2: Criar `gui_main.py`**

```python
"""Ponto de entrada da GUI: python gui_main.py"""

from gui.app import AstraApp


def main() -> None:
    app = AstraApp()
    app.mainloop()


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Escrever `docs/fase3-gui.md`**

```markdown
# Fase 3 — GUI (CustomTkinter) + Sniffer/Logger

## O que foi implementado

- `astra_kline/logging_transport.py`: `LoggingTransport`, um decorator de `ITransport`
  que notifica um callback a cada byte TX/RX -- a base do sniffer, sem precisar mexer em
  `transport.py`, `protocol.py` ou `services.py`.
- `gui/app.py`: janela `AstraApp` com painel de conexao (modo simulado/real, porta,
  modulo), painel de acoes (Ler ECU ID, Ler DTCs, Limpar DTCs, Pareamento) e painel de
  trafego em tempo real.
- `gui_main.py`: ponto de entrada (`python gui_main.py`).

## Como rodar

```bash
pip install -r requirements.txt
python gui_main.py
```

Marque "Modo simulado" (ja vem marcado por padrao), escolha o modulo e clique em
Conectar. Os botoes de acao sao liberados apos a conexao. O painel da direita mostra
cada byte TX/RX em hexadecimal, em tempo real.

Para usar com o cabo real, desmarque "Modo simulado", informe a porta (ex.: COM3) e
lembre de posicionar a chave seletora do cabo no pino correspondente ao modulo
escolhido.

## Testes automatizados x verificacao manual

Os testes em `tests/test_gui_app.py` chamam a logica por tras dos botoes diretamente
(sem thread real, sem `mainloop()`) para verificar que conectar, ler/limpar DTCs e
parear funcionam. **Isso nao substitui abrir a janela de verdade** -- rode
`python gui_main.py` e confira visualmente o layout, os cliques nos botoes de verdade
(com threads reais) e a atualizacao do painel de trafego antes de considerar a fase
pronta para uso no dia a dia.

## Proximos passos

Nenhuma fase adicional foi planejada. Quando o cabo fisico chegar, os proximos passos
naturais sao: capturar o handshake real de Security Access (Fase 2) e validar/ajustar
a deteccao de protocolo (Fase 1) contra os modulos reais do Astra.
```

- [ ] **Step 4: Rodar a suite completa novamente**

Run: `pytest -v`
Expected: PASS (todos os testes, inalterados)

- [ ] **Step 5: Commit**

```bash
git add gui_main.py docs/fase3-gui.md
git commit -m "feat: ponto de entrada da GUI e documentacao da fase 3"
```
