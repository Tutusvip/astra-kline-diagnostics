import pytest

from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import RealSerialTransport, SimulatedTransport, TransportNotOpenError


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
