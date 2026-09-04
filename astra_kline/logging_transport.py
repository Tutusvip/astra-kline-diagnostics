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

    def send_fast_init_pulse(self) -> None:
        # O pulso do Fast Init nao e um byte de dados (e so nivel de linha
        # baixo/alto), entao nao ha um valor de bytes real para logar aqui --
        # diferente de send_wakeup_byte, que de fato transmite um byte.
        self._inner.send_fast_init_pulse()
