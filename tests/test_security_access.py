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
