from unittest.mock import patch

import pytest

from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import (
    BAUD_5_BIT_PERIOD_SECONDS,
    RealSerialTransport,
    SimulatedTransport,
    TransportNotOpenError,
    _merge_consecutive_levels,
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


def test_simulated_transport_fast_init_pulse_produces_no_immediate_response():
    transport = _make_simulated_transport()
    transport.open()
    transport.send_fast_init_pulse()
    # ao contrario do 5-baud init, o pulso do Fast Init nao gera Sync/KeyBytes
    # imediatos -- a ECU so responde a primeira mensagem real (StartCommunication)
    assert transport.read(1) == b""


def test_uart_frame_levels_for_zero_byte():
    # start bit (baixo) + 8 bits de dados (todos baixos) + stop bit (alto)
    assert _uart_frame_levels(0x00) == [False] + [False] * 8 + [True]


def test_uart_frame_levels_for_all_ones_byte():
    assert _uart_frame_levels(0xFF) == [False] + [True] * 8 + [True]


def test_uart_frame_levels_are_lsb_first():
    # 0x01 = 0b00000001 -> bit0 (LSB) = 1, bits 1-7 = 0
    assert _uart_frame_levels(0x01) == [False, True, False, False, False, False, False, False, False, True]


def test_merge_consecutive_levels_groups_repeated_values():
    assert _merge_consecutive_levels([False, True, False, False, False, True]) == [
        (False, 1),
        (True, 1),
        (False, 3),
        (True, 1),
    ]


def test_merge_consecutive_levels_single_group_for_uniform_list():
    assert _merge_consecutive_levels([True, True, True]) == [(True, 3)]


def test_merge_consecutive_levels_empty_list():
    assert _merge_consecutive_levels([]) == []


class _FakeSerialForWakeup:
    """Fake minimo que registra cada valor atribuido a break_condition e cada
    duracao dormida, para verificar a sequencia de bit-banging sem precisar de
    hardware real."""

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


class _FakeSerialForWrite:
    """Fake minimo que registra a ordem das chamadas (reset x write), para
    provar que o buffer de entrada e limpo ANTES de escrever cada mensagem."""

    def __init__(self, *args, **kwargs):
        self.call_order: list[str] = []
        self.is_open = True
        self.written: list[bytes] = []

    def reset_input_buffer(self):
        self.call_order.append("reset_input_buffer")

    def reset_output_buffer(self):
        pass

    def write(self, data: bytes):
        self.call_order.append("write")
        self.written.append(data)

    def flush(self):
        self.call_order.append("flush")

    def close(self):
        self.is_open = False


def test_real_transport_write_clears_input_buffer_before_writing():
    fake_serial = _FakeSerialForWrite()

    with patch("astra_kline.transport.serial.Serial", return_value=fake_serial):
        transport = RealSerialTransport(port="COM99")
        transport.open()
        transport.write(bytes([0xAA]))

    # descarta lixo do buffer ANTES de escrever, nao depois -- senao um byte
    # legitimo que tenha acabado de chegar seria jogado fora por engano
    assert fake_serial.call_order == ["reset_input_buffer", "reset_input_buffer", "write", "flush"]
    assert fake_serial.written == [bytes([0xAA])]


def test_real_transport_send_wakeup_byte_bitbangs_via_break_condition():
    fake_serial = _FakeSerialForWakeup()

    with patch("astra_kline.transport.serial.Serial", return_value=fake_serial), \
         patch("astra_kline.transport.time.sleep"):
        transport = RealSerialTransport(port="COM99")
        transport.send_wakeup_byte(0x01)

    # break=True (linha baixa) corresponde a nivel logico False (nao-idle). A
    # sequencia registrada deve ser uma por GRUPO de niveis consecutivos (nao
    # mais uma por bit), seguida do estado final "sem break" (linha em idle/alto).
    groups = _merge_consecutive_levels(_uart_frame_levels(0x01))
    expected_break_history = [not level_high for level_high, _ in groups] + [False]
    assert fake_serial.break_condition_history == expected_break_history

    # DTR alto / RTS baixo devem ser configurados tanto na porta de wakeup
    # quanto na reabertura da porta operacional (self.open() no final).
    assert fake_serial.dtr is True
    assert fake_serial.rts is False


def test_real_transport_send_wakeup_byte_sleeps_correct_total_duration():
    fake_serial = _FakeSerialForWakeup()

    with patch("astra_kline.transport.serial.Serial", return_value=fake_serial), \
         patch("astra_kline.transport.time.sleep") as sleep_mock:
        transport = RealSerialTransport(port="COM99")
        transport.send_wakeup_byte(0x01)

    total_slept = sum(call.args[0] for call in sleep_mock.call_args_list)
    # 10 bits (start + 8 dados + stop) a BAUD_5_BIT_PERIOD_SECONDS cada,
    # independente de quantos grupos consecutivos foram mesclados.
    assert total_slept == pytest.approx(10 * BAUD_5_BIT_PERIOD_SECONDS)


def test_real_transport_send_fast_init_pulse_toggles_break_condition():
    from astra_kline import timing

    fake_serial = _FakeSerialForWakeup()

    with patch("astra_kline.transport.serial.Serial", return_value=fake_serial), \
         patch("astra_kline.transport.time.sleep") as sleep_mock:
        transport = RealSerialTransport(port="COM99")
        transport.open()
        transport.send_fast_init_pulse()

    # baixa (break=True) por FAST_INIT_LOW_SECONDS, depois alta (break=False)
    assert fake_serial.break_condition_history == [True, False]
    total_slept = sum(call.args[0] for call in sleep_mock.call_args_list)
    assert total_slept == pytest.approx(
        timing.FAST_INIT_LOW_SECONDS + timing.FAST_INIT_HIGH_SECONDS + timing.FAST_INIT_SETTLE_SECONDS
    )
