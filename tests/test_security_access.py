import pytest

from astra_kline import protocol, security_access
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import SecurityAccessDeniedError, SecurityAccessLockedError
from astra_kline.framing import KWP2000Frame
from astra_kline.security_access import XorSeedKeyAlgorithm
from astra_kline.transport import SimulatedTransport


def test_xor_algorithm_computes_key_from_seed():
    algorithm = XorSeedKeyAlgorithm(xor_value=0xFF)
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0xED, 0xCB])


def test_gm_algorithm_b_matches_documented_example_pair():
    from astra_kline.security_access import GmAlgorithmBSeedKeyAlgorithm

    # Par seed/key do post original da thread pcmhacking.net (via Wayback Machine),
    # que documenta o "Algorithm 0x0B" / "Class 2 algo B" usado por uma ECU
    # Corsa C / Barina XC tipo E55 (GM-Europa, mesma geracao da plataforma do Astra G).
    algorithm = GmAlgorithmBSeedKeyAlgorithm()
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0x89, 0x25])


def test_rotate_left_algorithm_rotates_bits_within_seed_width():
    from astra_kline.security_access import RotateLeftSeedKeyAlgorithm

    algorithm = RotateLeftSeedKeyAlgorithm(bits=4)
    # seed 0x1234 = 0001 0010 0011 0100 (16 bits), rotacionado 4 bits a esquerda:
    # 0010 0011 0100 0001 = 0x2341
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0x23, 0x41])


def test_rotate_right_algorithm_rotates_bits_within_seed_width():
    from astra_kline.security_access import RotateRightSeedKeyAlgorithm

    algorithm = RotateRightSeedKeyAlgorithm(bits=4)
    # seed 0x1234 rotacionado 4 bits a direita = 0x4123
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0x41, 0x23])


def test_rotate_left_and_right_are_inverses():
    from astra_kline.security_access import RotateLeftSeedKeyAlgorithm, RotateRightSeedKeyAlgorithm

    left = RotateLeftSeedKeyAlgorithm(bits=6)
    right = RotateRightSeedKeyAlgorithm(bits=6)
    seed = bytes([0xAB, 0xCD])
    assert right.compute_key(left.compute_key(seed)) == seed


def test_byte_swap_algorithm_reverses_byte_order():
    from astra_kline.security_access import ByteSwapSeedKeyAlgorithm

    algorithm = ByteSwapSeedKeyAlgorithm()
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0x34, 0x12])


def test_add_constant_algorithm_wraps_around_seed_width():
    from astra_kline.security_access import AddConstantSeedKeyAlgorithm

    algorithm = AddConstantSeedKeyAlgorithm(constant=0x1000)
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0x22, 0x34])
    # estoura o limite de 16 bits e da a volta (wrap-around)
    algorithm_overflow = AddConstantSeedKeyAlgorithm(constant=0xFFFF)
    assert algorithm_overflow.compute_key(bytes([0x00, 0x01])) == bytes([0x00, 0x00])


def test_available_algorithms_returns_named_candidates():
    from astra_kline.security_access import available_algorithms

    candidates = available_algorithms()
    assert "xor_0xFF" in candidates
    assert candidates["xor_0xFF"].compute_key(bytes([0x12, 0x34])) == bytes([0xED, 0xCB])
    assert len(candidates) >= 4


def test_xor_algorithm_is_its_own_inverse():
    algorithm = XorSeedKeyAlgorithm(xor_value=0xFF)
    seed = bytes([0x00, 0xAA, 0xFF])
    key = algorithm.compute_key(seed)
    assert algorithm.compute_key(key) == seed


def _connected():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    protocol.slow_5baud_init(transport, target_address=0x01)
    return transport, codec


def test_request_seed_returns_seed_bytes():
    transport, codec = _connected()
    seed = security_access.request_seed(transport, codec)
    assert seed == bytes([0x12, 0x34])


def test_unlock_with_correct_algorithm_succeeds():
    transport, codec = _connected()
    security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))  # nao deve levantar


def test_unlock_with_wrong_algorithm_raises_denied():
    transport, codec = _connected()
    with pytest.raises(SecurityAccessDeniedError):
        security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0x00))


def test_three_failed_unlocks_lock_the_module():
    transport, codec = _connected()
    wrong_algorithm = XorSeedKeyAlgorithm(0x00)
    for _ in range(2):
        with pytest.raises(SecurityAccessDeniedError):
            security_access.unlock(transport, codec, wrong_algorithm)
    with pytest.raises(SecurityAccessLockedError):
        security_access.unlock(transport, codec, wrong_algorithm)
