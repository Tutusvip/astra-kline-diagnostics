import pytest

from astra_kline import protocol
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import NegativeResponseError
from astra_kline.framing import KW82Frame, KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _kwp2000_setup():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    return transport, codec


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
