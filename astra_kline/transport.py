"""
Camada de transporte: abstrai o acesso físico à Linha K atrás de uma
interface comum, para que o restante do sistema não precise saber se
está falando com o cabo real ou com uma ECU simulada.
"""

import time
from abc import ABC, abstractmethod
from typing import Any

import serial

from astra_kline import timing


class TransportNotOpenError(RuntimeError):
    """A porta/transporte não foi aberta antes do uso."""


# 198ms (nao 200ms exatos) por bit a 5 baud -- mesmo valor usado pelo freediag
# (BPS_PERIOD em dumb_slowinit()), uma pequena compensacao empirica pelo overhead
# de latencia de adaptadores USB-serial.
BAUD_5_BIT_PERIOD_SECONDS = 0.198


def _uart_frame_levels(byte_value: int) -> list[bool]:
    """
    Sequencia de niveis de linha (True=alto/idle/mark, False=baixo/espaco) de um
    frame UART padrao para o byte dado: 1 start bit baixo, 8 bits de dados LSB-first,
    1 stop bit alto. Usada para bit-bang manual do wake-up a 5 baud, porque a
    maioria dos adaptadores USB-serial -- incluindo chips FTDI como o FT232RL do
    cabo KKL 409.1 -- nao consegue configurar a porta para rodar a exatos 5 baud
    (o minimo tipico suportado pelo driver VCP da FTDI e ~183 baud).
    """
    levels = [False]  # start bit
    levels.extend(bool((byte_value >> i) & 1) for i in range(8))  # dados, LSB first
    levels.append(True)  # stop bit
    return levels


def _merge_consecutive_levels(levels: list[bool]) -> list[tuple[bool, int]]:
    """
    Agrupa niveis consecutivos iguais em pares (nivel, quantidade de bits), na
    mesma tecnica usada pelo freediag: em vez de reafirmar break_condition a
    cada bit (mesmo quando o nivel nao muda), so alterna a linha quando o
    nivel realmente muda e dorme a duracao total do grupo de uma vez -- menos
    chamadas redundantes, menos chance de jitter acumulado.
    """
    if not levels:
        return []
    groups: list[tuple[bool, int]] = []
    current_level, count = levels[0], 1
    for level in levels[1:]:
        if level == current_level:
            count += 1
        else:
            groups.append((current_level, count))
            current_level, count = level, 1
    groups.append((current_level, count))
    return groups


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

    @abstractmethod
    def send_fast_init_pulse(self) -> None:
        """Executa o pulso de wake-up do Fast Init (ISO 14230-4)."""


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
        # DTR alto / RTS baixo: convencao usada por ferramentas K-Line reais (ex.
        # freediag) para cabos "burros" que tiram alimentacao dessas linhas.
        self._ser.dtr = True
        self._ser.rts = False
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
        # Descarta qualquer byte que tenha ficado parado no buffer de entrada
        # de uma leitura anterior que nao tenha drenado tudo (ex.: timeout
        # parcial). Sem isso, bytes antigos podem ser lidos como se fossem a
        # resposta da proxima mensagem -- foi exatamente esse bug que
        # corrompeu o pareamento pedido/resposta numa sessao real de teste
        # (04/09/2026, scripts fora de protocol.send_and_receive).
        ser.reset_input_buffer()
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
        """
        Bit-bang manual do wake-up a 5 baud via toggle do break_condition, ja
        que abrir a porta com baudrate=5 nao funciona na maioria dos
        adaptadores USB-serial (ver _uart_frame_levels).
        """
        self.close()
        wakeup_ser = serial.Serial(
            port=self.port,
            baudrate=9600,  # baudrate nominal irrelevante; break_condition controla a linha direto
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
        )
        wakeup_ser.dtr = True
        wakeup_ser.rts = False
        try:
            for level_high, bit_count in _merge_consecutive_levels(_uart_frame_levels(address)):
                wakeup_ser.break_condition = not level_high
                time.sleep(BAUD_5_BIT_PERIOD_SECONDS * bit_count)
            wakeup_ser.break_condition = False
        finally:
            wakeup_ser.close()
        self.open()

    def send_fast_init_pulse(self) -> None:
        """
        Pulso de Fast Init (ISO 14230-4): linha baixa por ~25ms, depois alta
        por ~25ms. Diferente do 5-baud init, usa a porta ja aberta na
        velocidade operacional -- e so um pulso de nivel via break_condition,
        nao uma transmissao bit-a-bit que precise de outro baud rate.
        """
        ser = self._require_open()
        ser.break_condition = True
        time.sleep(timing.FAST_INIT_LOW_SECONDS)
        ser.break_condition = False
        time.sleep(timing.FAST_INIT_HIGH_SECONDS + timing.FAST_INIT_SETTLE_SECONDS)
        # O fim do break_condition gera um byte espurio (0x00) no buffer de
        # entrada em toda captura real feita (logs/2026-09-05_fast_init_capture.txt)
        # -- artefato do driver FTDI ao encerrar o break, nao um byte vindo da
        # ECU. Descartado aqui, antes que o proximo write() precise disso.
        ser.reset_input_buffer()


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

    def send_fast_init_pulse(self) -> None:
        self._require_open()
        self._ecu.on_fast_init()
