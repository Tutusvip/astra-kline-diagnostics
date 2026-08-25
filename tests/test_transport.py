from unittest.mock import patch

import pytest

from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import (
    RealSerialTransport,
    SimulatedTransport,
    TransportNotOpenError,
    _uart_frame_levels,
)


def test_write_without_open_raises():
    transport = RealSerialTransport(port="COM99")
    with pytest.raises(TransportNotOpenError):
        transport.write(b"\x01")


def test_read_without_open_raises():
    transport = RealSerialTransport(port="COM99")
    with pytest.raises(TransportNotOpenError):
        transport.read(1)


def _make_simulated_transport():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    return SimulatedTransport(ecu)


def test_simulated_transport_echoes_written_bytes():
    transport = _make_simulated_transport()
    transport.open()
    transport.write(bytes([0xAA]))
    assert transport.read(1) == bytes([0xAA])


def test_simulated_transport_wakeup_then_ack_flow():
    transport = _make_simulated_transport()
    transport.open()
    transport.send_wakeup_byte(0x01)
    assert transport.read(3) == bytes([0x55, 0x6B, 0x8F])
    transport.write(bytes([0x8F ^ 0xFF]))
    echo = transport.read(1)
    ack = transport.read(1)
    assert echo == bytes([0x8F ^ 0xFF])
    assert ack == bytes([0x01 ^ 0xFF])


def test_simulated_transport_write_before_open_raises():
    transport = _make_simulated_transport()
    with pytest.raises(TransportNotOpenError):
        transport.write(b"\x01")


def test_uart_frame_levels_for_zero_byte():
    # start bit (baixo) + 8 bits de dados (todos baixos) + stop bit (alto)
    assert _uart_frame_levels(0x00) == [False] + [False] * 8 + [True]


def test_uart_frame_levels_for_all_ones_byte():
    assert _uart_frame_levels(0xFF) == [False] + [True] * 8 + [True]


def test_uart_frame_levels_are_lsb_first():
    # 0x01 = 0b00000001 -> bit0 (LSB) = 1, bits 1-7 = 0
    assert _uart_frame_levels(0x01) == [False, True, False, False, False, False, False, False, False, True]


class _FakeSerialForWakeup:
    """Fake minimo que registra cada valor atribuido a break_condition, para
    verificar a sequencia de bit-banging sem precisar de hardware real."""

    def __init__(self, *args, **kwargs):
        self.break_condition_history: list[bool] = []
        self._break_condition = False
        self.is_open = True
        self.in_waiting = 0

    @property
    def break_condition(self):
        return self._break_condition

    @break_condition.setter
    def break_condition(self, value):
        self._break_condition = value
        self.break_condition_history.append(value)

    def close(self):
        self.is_open = False

    def reset_input_buffer(self):
        pass

    def reset_output_buffer(self):
        pass


def test_real_transport_send_wakeup_byte_bitbangs_via_break_condition():
    fake_serial = _FakeSerialForWakeup()

    with patch("astra_kline.transport.serial.Serial", return_value=fake_serial), \
         patch("astra_kline.transport.time.sleep"):
        transport = RealSerialTransport(port="COM99")
        transport.send_wakeup_byte(0x01)

    # break=True (linha baixa) corresponde a nivel logico False (nao-idle);
    # a sequencia registrada deve ser o inverso exato de _uart_frame_levels(0x01),
    # seguido do estado final "sem break" (linha em idle/alto).
    expected_levels = _uart_frame_levels(0x01)
    expected_break_history = [not level for level in expected_levels] + [False]
    assert fake_serial.break_condition_history == expected_break_history
