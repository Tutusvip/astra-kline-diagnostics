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
    """
    PLACEHOLDER: XOR do seed com uma constante, byte a byte. Com xor_value=0xFF isso
    equivale a um NOT bit a bit do seed inteiro -- o mesmo que o "Algoritmo 0"
    documentado na familia de algoritmos seed/key da GM (ver projetos de comunidade
    como gm-2byte-calculator). Nao ha garantia de que seja o algoritmo real do Astro/Opel.
    """

    def __init__(self, xor_value: int = 0xFF):
        self.xor_value = xor_value

    def compute_key(self, seed: bytes) -> bytes:
        return bytes(b ^ self.xor_value for b in seed)


def _seed_to_int(seed: bytes) -> tuple[int, int]:
    return int.from_bytes(seed, "big"), len(seed) * 8


def _int_to_bytes(value: int, num_bytes: int) -> bytes:
    return (value & ((1 << (num_bytes * 8)) - 1)).to_bytes(num_bytes, "big")


class RotateLeftSeedKeyAlgorithm(SeedKeyAlgorithm):
    """
    PLACEHOLDER: rotaciona os bits do seed (tratado como inteiro big-endian) para a
    esquerda. Rotacao de bits e um dos blocos de construcao documentados na familia de
    algoritmos seed/key da GM -- o numero exato de bits usado pelos modulos do Astra e
    desconhecido ate termos uma captura real do handshake 0x27.
    """

    def __init__(self, bits: int):
        self.bits = bits

    def compute_key(self, seed: bytes) -> bytes:
        value, width = _seed_to_int(seed)
        bits = self.bits % width
        mask = (1 << width) - 1
        rotated = ((value << bits) | (value >> (width - bits))) & mask
        return _int_to_bytes(rotated, len(seed))


class RotateRightSeedKeyAlgorithm(SeedKeyAlgorithm):
    """PLACEHOLDER: mesma ideia do RotateLeftSeedKeyAlgorithm, rotacionando para a direita."""

    def __init__(self, bits: int):
        self.bits = bits

    def compute_key(self, seed: bytes) -> bytes:
        value, width = _seed_to_int(seed)
        bits = self.bits % width
        mask = (1 << width) - 1
        rotated = ((value >> bits) | (value << (width - bits))) & mask
        return _int_to_bytes(rotated, len(seed))


class ByteSwapSeedKeyAlgorithm(SeedKeyAlgorithm):
    """PLACEHOLDER: inverte a ordem dos bytes do seed (ex.: 0x12 0x34 -> 0x34 0x12)."""

    def compute_key(self, seed: bytes) -> bytes:
        return bytes(reversed(seed))


class AddConstantSeedKeyAlgorithm(SeedKeyAlgorithm):
    """PLACEHOLDER: soma uma constante ao seed (tratado como inteiro), com wrap-around."""

    def __init__(self, constant: int):
        self.constant = constant

    def compute_key(self, seed: bytes) -> bytes:
        value, width = _seed_to_int(seed)
        result = (value + self.constant) & ((1 << width) - 1)
        return _int_to_bytes(result, len(seed))


class GmAlgorithmBSeedKeyAlgorithm(SeedKeyAlgorithm):
    """
    Algoritmo real documentado pela comunidade como "Algorithm 0x0B" / "Class 2
    algo B" (thread pcmhacking.net "Gm Seed key algorithms", post de usuario
    "ironduke", confirmado por outro usuario como usado por uma ECU Corsa C /
    Barina XC tipo E55 -- GM-Europa, mesma geracao de plataforma do Astra G).
    Fonte (pcmhacking bloqueia acesso direto, recuperado via Wayback Machine):
    https://web.archive.org/web/20210516120728/https://pcmhacking.net/forums/viewtopic.php?f=4&t=5876&start=30

    Passos (seed/key de 2 bytes, tratados como inteiro de 16 bits):
        tempseed1 = seed << 2
        tempseed2 = seed >> 14
        seed = tempseed1 | tempseed2
        seed += 0xB6B6
        seed = byte_swap(seed)
        seed -= 0xFDDA

    Verificado matematicamente contra o par de exemplo do post original
    (seed 0x1234 -> key 0x8925). NAO confirmado como o algoritmo do Astra G
    especificamente -- e o candidato mais concreto encontrado ate agora (de
    uma ECU contemporanea da mesma plataforma GM-Europa), nao uma garantia.
    """

    def compute_key(self, seed: bytes) -> bytes:
        value, width = _seed_to_int(seed)
        mask = (1 << width) - 1
        tempseed1 = (value << 2) & mask
        tempseed2 = (value >> 14) & mask
        combined = (tempseed1 | tempseed2) & mask
        combined = (combined + 0xB6B6) & mask
        swapped = bytes(reversed(_int_to_bytes(combined, len(seed))))
        swapped_value, _ = _seed_to_int(swapped)
        result = (swapped_value - 0xFDDA) & mask
        return _int_to_bytes(result, len(seed))


def available_algorithms() -> dict[str, SeedKeyAlgorithm]:
    """
    Candidatos de algoritmo prontos para testar quando o cabo fisico chegar
    (via captura real de seed/key). Nenhum foi validado contra hardware --
    sao blocos de construcao documentados na familia de algoritmos GM, nao
    garantias de que algum deles seja o algoritmo real do Astra/Opel.
    """
    return {
        "xor_0xFF": XorSeedKeyAlgorithm(0xFF),
        "rotate_left_4": RotateLeftSeedKeyAlgorithm(4),
        "rotate_right_4": RotateRightSeedKeyAlgorithm(4),
        "byte_swap": ByteSwapSeedKeyAlgorithm(),
        "add_constant_0x1234": AddConstantSeedKeyAlgorithm(0x1234),
        "gm_algorithm_b_corsa_c": GmAlgorithmBSeedKeyAlgorithm(),
    }


def request_seed(transport, codec: FrameCodec, subfunction: int = 0x01) -> bytes:
    parsed = protocol.send_and_receive_with_keepalive(transport, codec, payload=bytes([0x27, subfunction]))
    return parsed.payload[2:]


def send_key(transport, codec: FrameCodec, subfunction: int, key: bytes) -> None:
    try:
        protocol.send_and_receive_with_keepalive(transport, codec, payload=bytes([0x27, subfunction]) + key)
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
