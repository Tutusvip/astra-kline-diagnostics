from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame


def _make_ecu():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    return ecu, codec


def test_on_wakeup_returns_sync_and_keybytes():
    ecu, _ = _make_ecu()
    response = ecu.on_wakeup(0x01)
    assert response == bytes([0x55, 0x6B, 0x8F])


def test_keybyte_ack_accepts_correct_complement():
    ecu, _ = _make_ecu()
    ecu.on_wakeup(0x01)
    ack = ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    assert ack == bytes([0x01 ^ 0xFF])


def test_keybyte_ack_ignores_wrong_complement():
    ecu, _ = _make_ecu()
    ecu.on_wakeup(0x01)
    ack = ecu.on_bytes(bytes([0x00]))
    assert ack == b""


def test_read_dtc_returns_one_fake_dtc():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    request = codec.build(bytes([0x18, 0x00]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload[0] == 0x58
    assert parsed.payload[1] == 1


def test_clear_dtc_empties_dtc_list():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    ecu.on_bytes(codec.build(bytes([0x14, 0xFF, 0x00])))
    raw_response = ecu.on_bytes(codec.build(bytes([0x18, 0x00])))
    parsed = codec.parse(raw_response)
    assert parsed.payload[1] == 0


def test_unsupported_service_returns_negative_response():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    raw_response = ecu.on_bytes(codec.build(bytes([0x99])))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x11
