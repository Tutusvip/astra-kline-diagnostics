import pytest

from astra_kline import protocol, remote_pairing, security_access
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import SecurityAccessDeniedError
from astra_kline.framing import KWP2000Frame
from astra_kline.security_access import XorSeedKeyAlgorithm
from astra_kline.transport import SimulatedTransport


def _connected():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    protocol.slow_5baud_init(transport, target_address=0x01)
    return transport, codec


def test_learn_new_key_without_authentication_raises_denied():
    transport, codec = _connected()
    with pytest.raises(SecurityAccessDeniedError):
        remote_pairing.learn_new_key(transport, codec)


def test_learn_new_key_after_authentication_succeeds():
    transport, codec = _connected()
    security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))
    remote_pairing.learn_new_key(transport, codec)  # nao deve levantar
