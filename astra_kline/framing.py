"""
Codecs de frame para os protocolos KW82 e KWP2000 (ISO 14230), e
encode/decode de DTCs no formato SAE J2012 / ISO 15031-6.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


def checksum(data: bytes) -> int:
    """Checksum simples: soma dos bytes módulo 256."""
    return sum(data) & 0xFF


@dataclass
class ParsedFrame:
    payload: bytes
    is_negative: bool
    negative_code: int | None = None


class FrameCodec(ABC):
    @abstractmethod
    def build(self, payload: bytes) -> bytes:
        """Monta um frame completo (com checksum) a partir do payload do serviço."""

    @abstractmethod
    def parse(self, raw: bytes) -> ParsedFrame:
        """Interpreta um frame completo recebido, validando o checksum."""

    @abstractmethod
    def read_response(self, transport, timeout: float) -> bytes:
        """Lê do transporte os bytes de um frame de resposta completo."""


class KW82Frame(FrameCodec):
    """
    Formato simples: payload + 1 byte de checksum, sem cabeçalho de tamanho.
    Como não há campo de tamanho, a leitura de resposta usa um timeout entre
    bytes para saber quando o frame terminou.
    """

    def __init__(self, interbyte_timeout: float = 0.020):
        self.interbyte_timeout = interbyte_timeout

    def build(self, payload: bytes) -> bytes:
        return payload + bytes([checksum(payload)])

    def parse(self, raw: bytes) -> ParsedFrame:
        if len(raw) < 2:
            raise ValueError("Frame KW82 precisa de ao menos 2 bytes (payload + checksum)")
        data, received_checksum = raw[:-1], raw[-1]
        expected_checksum = checksum(data)
        if expected_checksum != received_checksum:
            raise ValueError(
                f"Checksum KW82 invalido: esperado 0x{expected_checksum:02X}, "
                f"recebido 0x{received_checksum:02X}"
            )
        is_negative = len(data) >= 1 and data[0] == 0x7F
        negative_code = data[2] if is_negative and len(data) >= 3 else None
        return ParsedFrame(payload=data, is_negative=is_negative, negative_code=negative_code)

    def read_response(self, transport, timeout: float) -> bytes:
        raw = bytearray()
        while True:
            chunk = transport.read(1, timeout=self.interbyte_timeout)
            if not chunk:
                break
            raw += chunk
        return bytes(raw)


class KWP2000Frame(FrameCodec):
    """
    Formato com cabeçalho de tamanho (ISO 14230-2). O bit 0x80 do FMT indica
    se o endereçamento físico (TGT + SRC) está presente:

    - Com endereçamento (`use_addressing=True`, padrão): FMT (0x80 | tamanho,
      ou 0x80 + byte de tamanho explícito se tamanho >= 64), TGT (endereço do
      módulo), SRC (endereço do tester), payload, checksum.
    - Sem endereçamento (`use_addressing=False`): FMT (tamanho, sem o bit
      0x80), payload, checksum -- sem TGT/SRC. Confirmado em captura real do
      motor do Astra G (04/09/2026): a ECU respondeu nos dois formatos
      dependendo da mensagem, então o parser precisa reconhecer ambos mesmo
      quando construímos sempre no formato endereçado.
    """

    def __init__(self, target_address: int, source_address: int = 0xF1, use_addressing: bool = True):
        self.target_address = target_address
        self.source_address = source_address
        self.use_addressing = use_addressing

    def build(self, payload: bytes) -> bytes:
        fmt_bit = 0x80 if self.use_addressing else 0x00
        fmt = fmt_bit | (len(payload) & 0x3F)
        header = bytes([fmt])
        if self.use_addressing:
            header += bytes([self.target_address, self.source_address])
        frame_wo_checksum = header + payload
        return frame_wo_checksum + bytes([checksum(frame_wo_checksum)])

    def parse(self, raw: bytes) -> ParsedFrame:
        if len(raw) < 3:
            raise ValueError("Frame KWP2000 precisa de ao menos 3 bytes")
        fmt = raw[0]
        has_addressing = bool(fmt & 0x80)
        length = fmt & 0x3F
        offset = 3 if has_addressing else 1
        if length == 0:
            length = raw[offset]
            offset += 1
        data = raw[offset:offset + length]
        frame_wo_checksum = raw[:-1]
        received_checksum = raw[-1]
        expected_checksum = checksum(frame_wo_checksum)
        if expected_checksum != received_checksum:
            raise ValueError(
                f"Checksum KWP2000 invalido: esperado 0x{expected_checksum:02X}, "
                f"recebido 0x{received_checksum:02X}"
            )
        is_negative = len(data) >= 1 and data[0] == 0x7F
        negative_code = data[2] if is_negative and len(data) >= 3 else None
        return ParsedFrame(payload=data, is_negative=is_negative, negative_code=negative_code)

    def read_response(self, transport, timeout: float) -> bytes:
        fmt_byte = transport.read(1, timeout=timeout)
        if not fmt_byte:
            return b""
        fmt = fmt_byte[0]
        has_addressing = bool(fmt & 0x80)
        length = fmt & 0x3F
        header_and_length_bytes = fmt_byte
        if length == 0:
            length_byte = transport.read(1, timeout=timeout)
            if not length_byte:
                return header_and_length_bytes
            length = length_byte[0]
            header_and_length_bytes += length_byte
        address_bytes = 2 if has_addressing else 0
        remaining = address_bytes + length + 1  # (target + source, se houver) + payload + checksum
        rest = transport.read(remaining, timeout=timeout)
        return header_and_length_bytes + rest


def decode_dtc(b1: int, b2: int) -> str:
    """Decodifica 2 bytes de DTC no formato SAE J2012 (ex.: 0x03 0x00 -> 'P0300')."""
    categories = {0b00: "P", 0b01: "C", 0b10: "B", 0b11: "U"}
    category = categories[(b1 >> 6) & 0b11]
    digit1 = (b1 >> 4) & 0b11
    digit2 = b1 & 0b1111
    digit3 = (b2 >> 4) & 0b1111
    digit4 = b2 & 0b1111
    return f"{category}{digit1}{digit2:X}{digit3:X}{digit4:X}"


def encode_dtc(code: str) -> tuple[int, int]:
    """Codifica uma string tipo 'P0300' de volta para os 2 bytes SAE J2012."""
    categories = {"P": 0b00, "C": 0b01, "B": 0b10, "U": 0b11}
    category = categories[code[0]]
    digit1 = int(code[1], 16)
    digit2 = int(code[2], 16)
    digit3 = int(code[3], 16)
    digit4 = int(code[4], 16)
    b1 = (category << 6) | (digit1 << 4) | digit2
    b2 = (digit3 << 4) | digit4
    return b1, b2
