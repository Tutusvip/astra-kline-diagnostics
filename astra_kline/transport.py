"""
Camada de transporte: abstrai o acesso físico à Linha K atrás de uma
interface comum, para que o restante do sistema não precise saber se
está falando com o cabo real ou com uma ECU simulada.
"""

import time
from abc import ABC, abstractmethod
from typing import Any

import serial


class TransportNotOpenError(RuntimeError):
    """A porta/transporte não foi aberta antes do uso."""


class ITransport(ABC):
    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def write(self, data: bytes) -> None: ...

    @abstractmethod
    def read(self, size: int, timeout: float | None = None) -> bytes: ...

    @abstractmethod
    def read_available(self) -> bytes: ...

    @abstractmethod
    def send_wakeup_byte(self, address: int) -> None:
        """Executa o wake-up a 5 baud e retorna à velocidade operacional."""


class RealSerialTransport(ITransport):
    """Transporte real via cabo KKL 409.1 (FTDI FT232RL) usando pyserial."""

    def __init__(self, port: str, baudrate: int = 10400):
        self.port = port
        self.baudrate = baudrate
        self._ser: serial.Serial | None = None

    def open(self) -> None:
        self._ser = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=2.0,
        )
        self._ser.reset_input_buffer()
        self._ser.reset_output_buffer()

    def close(self) -> None:
        if self._ser and self._ser.is_open:
            self._ser.close()
        self._ser = None

    def _require_open(self) -> serial.Serial:
        if self._ser is None or not self._ser.is_open:
            raise TransportNotOpenError("Porta serial nao esta aberta. Chame open() primeiro.")
        return self._ser

    def write(self, data: bytes) -> None:
        ser = self._require_open()
        ser.write(data)
        ser.flush()

    def read(self, size: int, timeout: float | None = None) -> bytes:
        ser = self._require_open()
        if timeout is not None:
            ser.timeout = timeout
        return ser.read(size)

    def read_available(self) -> bytes:
        ser = self._require_open()
        return ser.read(ser.in_waiting or 0)

    def send_wakeup_byte(self, address: int) -> None:
        self.close()
        wakeup_ser = serial.Serial(
            port=self.port,
            baudrate=5,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=3.0,
        )
        wakeup_ser.write(bytes([address]))
        wakeup_ser.flush()
        time.sleep(0.5)
        wakeup_ser.close()
        self.open()


class SimulatedTransport(ITransport):
    """
    Transporte simulado: não usa hardware nenhum. Todo `write()` gera
    automaticamente o eco half-duplex, seguido (se houver) da resposta
    da ECU simulada, ambos disponíveis para leitura via `read()`.
    """

    def __init__(self, ecu: Any):
        self._ecu = ecu
        self._rx = bytearray()
        self._open = False

    def open(self) -> None:
        self._open = True

    def close(self) -> None:
        self._open = False

    def _require_open(self) -> None:
        if not self._open:
            raise TransportNotOpenError("Transporte simulado nao esta aberto. Chame open() primeiro.")

    def write(self, data: bytes) -> None:
        self._require_open()
        self._rx += data  # eco half-duplex
        reply = self._ecu.on_bytes(data)
        if reply:
            self._rx += reply

    def read(self, size: int, timeout: float | None = None) -> bytes:
        self._require_open()
        n = min(size, len(self._rx))
        chunk = bytes(self._rx[:n])
        del self._rx[:n]
        return chunk

    def read_available(self) -> bytes:
        self._require_open()
        chunk = bytes(self._rx)
        self._rx.clear()
        return chunk

    def send_wakeup_byte(self, address: int) -> None:
        self._require_open()
        self._rx += self._ecu.on_wakeup(address)
