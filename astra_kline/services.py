"""
Serviços de diagnóstico de alto nível: leitura de identificação, DTCs,
limpeza de DTCs e blocos de medição. Esta é a camada que a futura GUI
(Fase 3) vai chamar diretamente.
"""

from dataclasses import dataclass

from astra_kline import protocol
from astra_kline.framing import FrameCodec, decode_dtc


@dataclass
class DTC:
    code: str
    status: int


def read_ecu_id(transport, codec: FrameCodec) -> str:
    parsed = protocol.send_and_receive_with_keepalive(transport, codec, payload=bytes([0x1A, 0x80]))
    return parsed.payload[1:].decode("ascii", errors="replace")


def read_dtcs(transport, codec: FrameCodec) -> list[DTC]:
    parsed = protocol.send_and_receive_with_keepalive(transport, codec, payload=bytes([0x18, 0x00]))
    data = parsed.payload
    count = data[1]
    dtcs = []
    idx = 2
    for _ in range(count):
        b1, b2, status = data[idx], data[idx + 1], data[idx + 2]
        idx += 3
        dtcs.append(DTC(code=decode_dtc(b1, b2), status=status))
    return dtcs


def clear_dtcs(transport, codec: FrameCodec) -> None:
    protocol.send_and_receive_with_keepalive(transport, codec, payload=bytes([0x14, 0xFF, 0x00]))


def read_measuring_block(transport, codec: FrameCodec, block_id: int) -> bytes:
    parsed = protocol.send_and_receive_with_keepalive(transport, codec, payload=bytes([0x21, block_id]))
    return parsed.payload[2:]


def decode_rpm(raw: bytes) -> float:
    """Convenção VAG/GM: RPM = valor_bruto * 0.25."""
    return int.from_bytes(raw[:2], "big") * 0.25


def decode_coolant_temp(raw: bytes) -> float:
    """Convenção VAG/GM: temperatura em °C = valor_bruto - 40."""
    return raw[0] - 40
