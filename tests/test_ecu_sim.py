from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.security_access import XorSeedKeyAlgorithm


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


def test_on_fast_init_produces_no_immediate_response():
    ecu, _ = _make_ecu()
    assert ecu.on_fast_init() is None


def test_start_communication_after_fast_init_returns_positive_response():
    ecu, codec = _make_ecu()
    ecu.on_fast_init()
    request = codec.build(bytes([0x81]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload == bytes([0xC1, 0x6B, 0x8F])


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


def _ready_ecu():
    """ECU apos o handshake de KeyBytes, pronta para receber requisicoes de servico
    (ainda nao autenticada via Security Access)."""
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    return ecu, codec


def test_start_diagnostic_session_returns_positive_response():
    ecu, codec = _ready_ecu()
    request = codec.build(bytes([0x10, 0x81]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload == bytes([0x50, 0x81])


def test_tester_present_returns_positive_response():
    ecu, codec = _ready_ecu()
    request = codec.build(bytes([0x3E, 0x00]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload == bytes([0x7E, 0x00])


def test_request_seed_returns_fixed_seed():
    ecu, codec = _ready_ecu()
    request = codec.build(bytes([0x27, 0x01]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload == bytes([0x67, 0x01, 0x12, 0x34])


def test_send_correct_key_unlocks_and_allows_pairing():
    ecu, codec = _ready_ecu()
    ecu.on_bytes(codec.build(bytes([0x27, 0x01])))
    algorithm = XorSeedKeyAlgorithm(0xFF)
    key = algorithm.compute_key(bytes([0x12, 0x34]))
    raw_response = ecu.on_bytes(codec.build(bytes([0x27, 0x02]) + key))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is False

    raw_pair_response = ecu.on_bytes(codec.build(bytes([0x31, 0xE0])))
    parsed_pair = codec.parse(raw_pair_response)
    assert parsed_pair.payload == bytes([0x71, 0xE0, 0x00])


def test_send_wrong_key_returns_invalid_key_negative_response():
    ecu, codec = _ready_ecu()
    ecu.on_bytes(codec.build(bytes([0x27, 0x01])))
    wrong_key = bytes([0x00, 0x00])
    raw_response = ecu.on_bytes(codec.build(bytes([0x27, 0x02]) + wrong_key))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x35


def test_three_failed_key_attempts_lock_the_module():
    ecu, codec = _ready_ecu()
    wrong_key = bytes([0x00, 0x00])
    for _ in range(3):
        ecu.on_bytes(codec.build(bytes([0x27, 0x01])))
        raw_response = ecu.on_bytes(codec.build(bytes([0x27, 0x02]) + wrong_key))
    parsed = codec.parse(raw_response)
    assert parsed.negative_code == 0x36


def test_pairing_routine_without_unlock_is_denied():
    ecu, codec = _ready_ecu()
    raw_response = ecu.on_bytes(codec.build(bytes([0x31, 0xE0])))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x33
