"""
Security Access (KWP2000 Service 0x27): fluxo Request Seed -> Compute Key -> Send Key.

O algoritmo real de calculo de chave usado pelos modulos GM/Opel do Astra e
proprietario e desconhecido ate termos uma captura real do handshake 0x27 do
veiculo (o cabo fisico ainda nao esta disponivel). `XorSeedKeyAlgorithm` abaixo
e um PLACEHOLDER que serve apenas para exercitar o fluxo de ponta a ponta contra
a ECU simulada -- substituir por uma implementacao real quando tivermos os dados
da captura.
"""

from abc import ABC, abstractmethod

from astra_kline import protocol
from astra_kline.errors import NegativeResponseError, SecurityAccessDeniedError, SecurityAccessLockedError
from astra_kline.framing import FrameCodec


class SeedKeyAlgorithm(ABC):
    @abstractmethod
    def compute_key(self, seed: bytes) -> bytes:
        """Calcula a chave a partir do seed recebido da ECU."""


class XorSeedKeyAlgorithm(SeedKeyAlgorithm):
    """PLACEHOLDER: XOR do seed com uma constante. Nao e o algoritmo real do Astra/Opel."""

    def __init__(self, xor_value: int = 0xFF):
        self.xor_value = xor_value

    def compute_key(self, seed: bytes) -> bytes:
        return bytes(b ^ self.xor_value for b in seed)


def request_seed(transport, codec: FrameCodec, subfunction: int = 0x01) -> bytes:
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x27, subfunction]))
    return parsed.payload[2:]


def send_key(transport, codec: FrameCodec, subfunction: int, key: bytes) -> None:
    try:
        protocol.send_and_receive(transport, codec, payload=bytes([0x27, subfunction]) + key)
    except NegativeResponseError as err:
        if err.code == 0x36:
            raise SecurityAccessLockedError(err.code) from err
        raise SecurityAccessDeniedError(err.code) from err


def unlock(
    transport,
    codec: FrameCodec,
    algorithm: SeedKeyAlgorithm,
    request_subfunction: int = 0x01,
) -> None:
    """Executa o fluxo completo: pede o seed, calcula a chave e a envia."""
    seed = request_seed(transport, codec, request_subfunction)
    key = algorithm.compute_key(seed)
    send_key(transport, codec, request_subfunction + 1, key)
