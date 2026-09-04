from unittest.mock import patch

import pytest

from astra_kline import protocol
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import KLineTimeoutError, NegativeResponseError
from astra_kline.framing import KW82Frame, KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _kwp2000_setup():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    return transport, codec


def test_fast_init_returns_codec_and_protocol_info():
    codec_for_ecu = KWP2000Frame(target_address=0x11)
    ecu = SimulatedECU(codec=codec_for_ecu, kb1=0x6B, kb2=0x8F, target_address=0x11)
    transport = SimulatedTransport(ecu)
    transport.open()

    codec, info = protocol.fast_init(transport, target_address=0x11)

    assert info.kind is protocol.ProtocolKind.KWP2000
    assert (info.kb1, info.kb2) == (0x6B, 0x8F)

    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]))
    assert parsed.payload[0] == 0x5A


def test_slow_5baud_init_detects_kwp2000_when_keybytes_differ():
    transport, _ = _kwp2000_setup()
    info = protocol.slow_5baud_init(transport, target_address=0x01)
    assert info.kind is protocol.ProtocolKind.KWP2000
    assert (info.kb1, info.kb2) == (0x6B, 0x8F)


def test_slow_5baud_init_detects_kw82_when_keybytes_match():
    codec = KW82Frame()
    ecu = SimulatedECU(codec=codec, kb1=0x8F, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    info = protocol.slow_5baud_init(transport, target_address=0x01)
    assert info.kind is protocol.ProtocolKind.KW82


def test_send_and_receive_reads_ecu_id():
    transport, codec = _kwp2000_setup()
    protocol.slow_5baud_init(transport, target_address=0x01)
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]))
    assert parsed.payload[0] == 0x5A


def test_send_and_receive_raises_negative_response_for_unsupported_service():
    transport, codec = _kwp2000_setup()
    protocol.slow_5baud_init(transport, target_address=0x01)
    with pytest.raises(NegativeResponseError):
        protocol.send_and_receive(transport, codec, payload=bytes([0x99]))


def test_make_codec_returns_kwp2000_for_kwp2000_info():
    info = protocol.ProtocolInfo(kind=protocol.ProtocolKind.KWP2000, kb1=0x6B, kb2=0x8F)
    codec = protocol.make_codec(info, target_address=0x01)
    assert isinstance(codec, KWP2000Frame)


def test_make_codec_returns_kw82_for_kw82_info():
    info = protocol.ProtocolInfo(kind=protocol.ProtocolKind.KW82, kb1=0x8F, kb2=0x8F)
    codec = protocol.make_codec(info, target_address=0x01)
    assert isinstance(codec, KW82Frame)


def test_start_diagnostic_session_succeeds_after_init():
    transport, codec = _kwp2000_setup()
    protocol.slow_5baud_init(transport, target_address=0x01)
    protocol.start_diagnostic_session(transport, codec)  # nao deve levantar


def test_send_tester_present_succeeds_after_init():
    transport, codec = _kwp2000_setup()
    protocol.slow_5baud_init(transport, target_address=0x01)
    protocol.send_tester_present(transport, codec)  # nao deve levantar


class _EchoTransport:
    """Fake transport minimo: read() sempre devolve o ultimo write() (eco)."""

    def __init__(self):
        self._last_written = b""
        self.write_count = 0

    def write(self, data: bytes) -> None:
        self.write_count += 1
        self._last_written = data

    def read(self, size: int, timeout: float | None = None) -> bytes:
        return self._last_written


class _ScriptedCodec:
    """Envolve um FrameCodec real, mas com read_response programavel via script,
    para testar a logica de retry/pending de send_and_receive isoladamente."""

    def __init__(self, real_codec, responses: list[bytes]):
        self._real_codec = real_codec
        self._responses = list(responses)
        self.read_response_calls = 0

    def build(self, payload: bytes) -> bytes:
        return self._real_codec.build(payload)

    def parse(self, raw: bytes):
        return self._real_codec.parse(raw)

    def read_response(self, transport, timeout: float):
        self.read_response_calls += 1
        return self._responses.pop(0)


def _build_negative(real_codec, code: int) -> bytes:
    return real_codec.build(bytes([0x7F, 0x99, code]))


def _build_positive(real_codec) -> bytes:
    return real_codec.build(bytes([0x5A]) + b"OK")


def test_send_and_receive_reads_another_response_on_pending_without_resending():
    real_codec = KWP2000Frame(target_address=0x01)
    responses = [
        _build_negative(real_codec, protocol.NRC_RESPONSE_PENDING),
        _build_negative(real_codec, protocol.NRC_RESPONSE_PENDING),
        _build_positive(real_codec),
    ]
    codec = _ScriptedCodec(real_codec, responses)
    transport = _EchoTransport()

    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]))

    assert parsed.payload[0] == 0x5A
    assert transport.write_count == 1  # nenhum reenvio, so esperou mais
    assert codec.read_response_calls == 3


def test_send_and_receive_resends_frame_on_busy_repeat_request():
    real_codec = KWP2000Frame(target_address=0x01)
    responses = [
        _build_negative(real_codec, protocol.NRC_BUSY_REPEAT_REQUEST),
        _build_negative(real_codec, protocol.NRC_BUSY_REPEAT_REQUEST),
        _build_positive(real_codec),
    ]
    codec = _ScriptedCodec(real_codec, responses)
    transport = _EchoTransport()

    with patch("astra_kline.protocol.time.sleep"):
        parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]))

    assert parsed.payload[0] == 0x5A
    assert transport.write_count == 3  # reenviou a cada busyRepeatRequest


def test_send_and_receive_gives_up_after_max_busy_retries():
    real_codec = KWP2000Frame(target_address=0x01)
    responses = [_build_negative(real_codec, protocol.NRC_BUSY_REPEAT_REQUEST)] * 10
    codec = _ScriptedCodec(real_codec, responses)
    transport = _EchoTransport()

    with patch("astra_kline.protocol.time.sleep"), pytest.raises(NegativeResponseError):
        protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]), max_busy_retries=2)

    assert transport.write_count == 3  # tentativa inicial + 2 retries


def test_send_and_receive_gives_up_after_max_pending_waits():
    real_codec = KWP2000Frame(target_address=0x01)
    responses = [_build_negative(real_codec, protocol.NRC_RESPONSE_PENDING)] * 10
    codec = _ScriptedCodec(real_codec, responses)
    transport = _EchoTransport()

    with pytest.raises(KLineTimeoutError):
        protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]), max_pending_waits=2)

    assert transport.write_count == 1  # nunca reenviou, so esgotou a espera
