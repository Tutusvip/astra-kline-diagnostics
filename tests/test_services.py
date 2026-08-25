from astra_kline import protocol, services
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _connected():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    protocol.slow_5baud_init(transport, target_address=0x01)
    return transport, codec


def test_read_ecu_id_returns_decoded_string():
    transport, codec = _connected()
    ecu_id = services.read_ecu_id(transport, codec)
    assert ecu_id == "ASTRA-SIM-ECU"


def test_full_dtc_read_clear_cycle():
    transport, codec = _connected()
    dtcs = services.read_dtcs(transport, codec)
    assert dtcs == [services.DTC(code="P0300", status=0x08)]

    services.clear_dtcs(transport, codec)

    dtcs_after_clear = services.read_dtcs(transport, codec)
    assert dtcs_after_clear == []


def test_read_measuring_block_rpm():
    transport, codec = _connected()
    raw = services.read_measuring_block(transport, codec, block_id=1)
    assert services.decode_rpm(raw) == 3000.0


def test_read_measuring_block_coolant_temp():
    transport, codec = _connected()
    raw = services.read_measuring_block(transport, codec, block_id=2)
    assert services.decode_coolant_temp(raw) == 90
