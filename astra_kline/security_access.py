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
