"""
Inicialização (5-baud init), detecção de protocolo e tratamento robusto
de eco half-duplex para envio/recepção de frames na Linha K.
"""

from dataclasses import dataclass
from enum import Enum

from astra_kline import timing
from astra_kline.errors import (
    EchoMismatchError,
    KLineTimeoutError,
    NegativeResponseError,
    ProtocolInitError,
)
from astra_kline.framing import FrameCodec, KW82Frame, KWP2000Frame, ParsedFrame


class ProtocolKind(Enum):
    KW82 = "KW82"
    KWP2000 = "KWP2000"


@dataclass
class ProtocolInfo:
    kind: ProtocolKind
    kb1: int
    kb2: int


def detect_protocol(kb1: int, kb2: int) -> ProtocolKind:
    """
    Regra inicial: quando os dois KeyBytes são iguais, tratamos como KW82
    (observado em implementações simplificadas de alguns módulos de
    carroceria/alarme). Caso contrário, assumimos KWP2000 (ISO 14230), o
    caso mais comum em motor/imobilizador. Regra a ser ajustada quando
    tivermos capturas reais dos módulos do Astra.
    """
    if kb1 == kb2:
        return ProtocolKind.KW82
    return ProtocolKind.KWP2000


def slow_5baud_init(transport, target_address: int) -> ProtocolInfo:
    """Executa o 5-baud init (ISO 9141-2) e o handshake de KeyBytes."""
    transport.send_wakeup_byte(target_address)
    response = transport.read(3, timeout=timing.W1_MAX)
    if len(response) < 3 or response[0] != 0x55:
        raise ProtocolInitError(
            f"Falha no 5-baud init: esperado Sync Byte 0x55, recebido {response.hex(' ').upper()}"
        )
    kb1, kb2 = response[1], response[2]
    inv_kb2 = kb2 ^ 0xFF
    transport.write(bytes([inv_kb2]))
    echo = transport.read(1, timeout=timing.W4_MAX)
    if echo != bytes([inv_kb2]):
        raise EchoMismatchError(expected=bytes([inv_kb2]), received=echo)
    ack = transport.read(1, timeout=timing.W4_MAX)
    expected_ack = bytes([target_address ^ 0xFF])
    if ack != expected_ack:
        raise ProtocolInitError(
            f"Falha no handshake: esperado ACK {expected_ack.hex().upper()}, "
            f"recebido {ack.hex().upper()}"
        )
    return ProtocolInfo(kind=detect_protocol(kb1, kb2), kb1=kb1, kb2=kb2)


def make_codec(info: ProtocolInfo, target_address: int) -> FrameCodec:
    if info.kind is ProtocolKind.KW82:
        return KW82Frame()
    return KWP2000Frame(target_address=target_address)


def send_and_receive(transport, codec: FrameCodec, payload: bytes) -> ParsedFrame:
    """
    Envia um frame e trata o eco half-duplex: primeiro drena e valida o
    eco do que foi enviado, depois lê a resposta real do módulo.
    """
    frame = codec.build(payload)
    transport.write(frame)

    echo = transport.read(len(frame), timeout=timing.P4_MAX)
    if echo != frame:
        raise EchoMismatchError(expected=frame, received=echo)

    raw_response = codec.read_response(transport, timeout=timing.P2_MAX)
    if not raw_response:
        raise KLineTimeoutError("Nenhuma resposta recebida do modulo dentro do tempo esperado (P2).")

    parsed = codec.parse(raw_response)
    if parsed.is_negative:
        raise NegativeResponseError(parsed.negative_code or 0)
    return parsed
