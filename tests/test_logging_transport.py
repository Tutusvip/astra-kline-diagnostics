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


def test_send_fast_init_pulse_delegates_without_crashing():
    # O pulso nao e um byte de dados -- so garante que delega para o
    # transporte interno sem logar nada bugado (e sem levantar excecao).
    transport, events = _make_logging_transport()
    transport.send_fast_init_pulse()
    assert events == []
