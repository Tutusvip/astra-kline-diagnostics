"""
Inicialização (5-baud init), detecção de protocolo e tratamento robusto
de eco half-duplex para envio/recepção de frames na Linha K.
"""

import time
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

# Codigos de resposta negativa que NAO sao falhas reais, e sim sinais de
# "tente de novo" / "aguarde" (ISO 14230-3). Tratar esses como erro fatal
# quebraria interacoes legitimas com modulos reais que os usam sob carga.
NRC_BUSY_REPEAT_REQUEST = 0x21
NRC_RESPONSE_PENDING = 0x78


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


def fast_init(
    transport,
    target_address: int,
    source_address: int = 0xF1,
    use_addressing: bool = True,
) -> tuple[FrameCodec, ProtocolInfo]:
    """
    Executa o Fast Init (ISO 14230-4): pulso de wake-up seguido do
    StartCommunication (Service 0x81). Confirmado em campo (04/09/2026) como
    o metodo que a ECU do motor do Astra G realmente aceita, ao contrario do
    5-baud init (`slow_5baud_init`). So existe para KWP2000 -- KW82 nao tem
    Fast Init.

    `use_addressing` controla se o frame do StartCommunication usa
    enderecamento fisico (TGT+SRC) ou nao -- a captura real mostrou a ECU
    respondendo nos dois formatos em momentos diferentes, entao vale tentar
    `False` se `True` (o padrao) nao funcionar.
    """
    codec = KWP2000Frame(target_address=target_address, source_address=source_address, use_addressing=use_addressing)
    transport.send_fast_init_pulse()
    parsed = send_and_receive(transport, codec, payload=bytes([0x81]))
    if len(parsed.payload) < 3 or parsed.payload[0] != 0xC1:
        raise ProtocolInitError(
            f"Falha no Fast Init: esperada resposta positiva 0xC1 do StartCommunication, "
            f"recebido {parsed.payload.hex(' ').upper()}"
        )
    kb1, kb2 = parsed.payload[1], parsed.payload[2]
    return codec, ProtocolInfo(kind=ProtocolKind.KWP2000, kb1=kb1, kb2=kb2)


def send_and_receive(
    transport,
    codec: FrameCodec,
    payload: bytes,
    max_busy_retries: int = 3,
    max_pending_waits: int = 5,
) -> ParsedFrame:
    """
    Envia um frame e trata o eco half-duplex: primeiro drena e valida o
    eco do que foi enviado, depois lê a resposta real do módulo.

    Duas respostas negativas recebem tratamento especial em vez de virar
    erro na hora (baseado em como o freediag trata KWP2000 de verdade):
    - NRC_BUSY_REPEAT_REQUEST (0x21): reenvia a mensagem inteira do zero,
      até `max_busy_retries` vezes.
    - NRC_RESPONSE_PENDING (0x78): não reenvia nada, só continua lendo
      outra resposta (o módulo avisou que ainda está processando), até
      `max_pending_waits` vezes.
    """
    for busy_attempt in range(max_busy_retries + 1):
        frame = codec.build(payload)
        transport.write(frame)

        echo = transport.read(len(frame), timeout=timing.P4_MAX)
        if echo != frame:
            raise EchoMismatchError(expected=frame, received=echo)

        for _pending_attempt in range(max_pending_waits + 1):
            raw_response = codec.read_response(transport, timeout=timing.P2_MAX)
            if not raw_response:
                raise KLineTimeoutError(
                    "Nenhuma resposta recebida do modulo dentro do tempo esperado (P2)."
                )

            parsed = codec.parse(raw_response)
            if not parsed.is_negative:
                return parsed

            code = parsed.negative_code or 0
            if code == NRC_RESPONSE_PENDING:
                continue  # le outra resposta, sem reenviar a mensagem
            if code == NRC_BUSY_REPEAT_REQUEST:
                break  # sai do loop de pending, cai no proximo reenvio (busy_attempt)
            raise NegativeResponseError(code)
        else:
            # esgotou max_pending_waits sem resposta definitiva
            raise KLineTimeoutError(
                "Modulo continuou respondendo 'response pending' (0x78) alem do limite de tentativas."
            )

        if busy_attempt < max_busy_retries:
            time.sleep(timing.P3_MIN)

    raise NegativeResponseError(NRC_BUSY_REPEAT_REQUEST)


# Service 0x10 StartDiagnosticSession. 0x81 e o tipo de sessao "standard"
# mais comum em implementacoes KWP2000 de mercado (GM incluida), mas o valor
# exato usado pelos modulos do Astra e um PLACEHOLDER ate termos captura real.
DEFAULT_DIAGNOSTIC_SESSION_TYPE = 0x81


def start_diagnostic_session(
    transport, codec: FrameCodec, session_type: int = DEFAULT_DIAGNOSTIC_SESSION_TYPE
) -> None:
    """
    Envia StartDiagnosticSession (Service 0x10). Muitas ECUs KWP2000 reais
    exigem essa sessao ativa antes de aceitar outros servicos (Read DTC,
    Security Access, etc.) -- sem ela, alguns modulos respondem
    negativamente ou simplesmente ignoram os comandos seguintes. Baseado no
    fluxo real de conexao usado pelo freediag (diag_l2_iso14230.c).
    """
    send_and_receive(transport, codec, payload=bytes([0x10, session_type]))


def send_tester_present(transport, codec: FrameCodec) -> None:
    """
    Envia TesterPresent (Service 0x3E). Deve ser chamado periodicamente
    enquanto a ferramenta estiver conectada mas ociosa, para evitar que o
    modulo volte ao modo normal apos P3max (~5s) de inatividade e encerre a
    sessao de diagnostico -- prática padrao em qualquer ferramenta KWP2000
    real (freediag, por exemplo, faz keepalive automatico).
    """
    send_and_receive(transport, codec, payload=bytes([0x3E, 0x00]))
