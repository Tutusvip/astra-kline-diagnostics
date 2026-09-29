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
    KLineError,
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

# generalReject visto de forma intermitente e inconsistente em campo
# (05/09/2026) mesmo para requisicoes ja confirmadas como aceitas pela ECU
# (ex.: StartDiagnosticSession com session_type=0x92) -- sintoma de ruido na
# linha, nao de rejeicao deliberada. Usado so para decidir retry em
# `start_diagnostic_session`, nao alterado no tratamento geral de
# `send_and_receive` (onde uma rejeicao pode ser legitima para outros
# servicos).
NRC_GENERAL_REJECT = 0x10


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
    use_addressing: bool = False,
    max_attempts: int = 8,
) -> tuple[FrameCodec, ProtocolInfo]:
    """
    Executa o Fast Init (ISO 14230-4): pulso de wake-up seguido do
    StartCommunication (Service 0x81). Confirmado em campo (04-05/09/2026)
    como o metodo que a ECU do motor do Astra G realmente aceita, ao
    contrario do 5-baud init (`slow_5baud_init`). So existe para KWP2000 --
    KW82 nao tem Fast Init.

    Alterna entre os dois formatos de frame a cada tentativa, comecando por
    `use_addressing`. Captura de campo (05/09/2026) mostrou o formato SEM
    enderecamento sendo aceito com mais frequencia nesta sessao, mas
    referencias externas de ECUs GM/Opel equivalentes (mesmo TGT=0x11,
    SRC=0xF1, mesmo timing 25ms/25ms) documentam o formato COM
    enderecamento como o padrao esperado -- a leitura mais provavel dos
    dois fatos juntos e que o link e ruidoso o bastante pra corromper o
    frame maior (com TGT+SRC) com mais frequencia, nao que esse formato
    esteja errado. Por isso tentamos os dois em vez de descartar um.
    `max_attempts` alto porque o link fisico e nao-confiavel por natureza
    (mesmo pulso, mesmo request, resultado varia) -- repetimos o ciclo
    pulso+request inteiro do zero ate um ACK valido ou esgotar as
    tentativas, em vez de falhar na primeira falha isolada.
    """
    formats = [use_addressing, not use_addressing]
    last_error: Exception | None = None
    for attempt in range(max_attempts):
        addressing_this_attempt = formats[attempt % 2]
        codec = KWP2000Frame(
            target_address=target_address, source_address=source_address, use_addressing=addressing_this_attempt
        )
        transport.send_fast_init_pulse()
        try:
            parsed = send_and_receive(transport, codec, payload=bytes([0x81]))
        except (KLineTimeoutError, EchoMismatchError, NegativeResponseError) as err:
            last_error = err
            continue
        if len(parsed.payload) < 3 or parsed.payload[0] != 0xC1:
            last_error = ProtocolInitError(
                f"Resposta inesperada do StartCommunication: {parsed.payload.hex(' ').upper()}"
            )
            continue
        kb1, kb2 = parsed.payload[1], parsed.payload[2]
        return codec, ProtocolInfo(kind=ProtocolKind.KWP2000, kb1=kb1, kb2=kb2)

    raise ProtocolInitError(
        f"Falha no Fast Init apos {max_attempts} tentativas. Ultimo erro: {last_error}"
    )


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

        echo = transport.read(len(frame), timeout=timing.ECHO_READ_TIMEOUT)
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


def send_and_receive_with_retry(
    transport,
    codec: FrameCodec,
    payload: bytes,
    max_attempts: int = 5,
) -> ParsedFrame:
    """
    Como `send_and_receive`, mas repete o ciclo inteiro (write+leitura) do
    zero em caso de KLineTimeoutError, EchoMismatchError ou generalReject
    (NRC_GENERAL_REJECT). Captura de campo (05/09/2026) mostrou o link Fast
    Init deste veiculo perdendo respostas por completo, corrompendo bits
    isolados do proprio eco (ex.: `02` lido como `06`), ou devolvendo
    generalReject de forma intermitente mesmo para pedidos ja confirmados
    como aceitos pela ECU -- sintoma de ruido na linha, nao de rejeicao
    deliberada. Outros codigos de resposta negativa (ex.:
    securityAccessDenied) continuam propagando na hora, sem retry, por
    serem rejeicoes legitimas.
    """
    last_error: Exception | None = None
    for _attempt in range(max_attempts):
        try:
            return send_and_receive(transport, codec, payload=payload)
        except (KLineTimeoutError, EchoMismatchError) as err:
            last_error = err
        except NegativeResponseError as err:
            if err.code != NRC_GENERAL_REJECT:
                raise
            last_error = err
    raise KLineTimeoutError(
        f"Sem resposta valida apos {max_attempts} tentativas. Ultimo erro: {last_error}"
    )


# Service 0x10 StartDiagnosticSession. Confirmado em campo (05/09/2026,
# logs/2026-09-05_session_type_probe.txt) contra a ECU do motor do Astra G
# (0x11): 0x92 recebeu ACK positivo (0x50); todos os outros valores comuns
# testados (0x81, 0x85, 0x86, 0x01, 0x02) foram rejeitados com generalReject.
DEFAULT_DIAGNOSTIC_SESSION_TYPE = 0x92


def start_diagnostic_session(
    transport, codec: FrameCodec, session_type: int = DEFAULT_DIAGNOSTIC_SESSION_TYPE, max_attempts: int = 5
) -> None:
    """
    Envia StartDiagnosticSession (Service 0x10). Muitas ECUs KWP2000 reais
    exigem essa sessao ativa antes de aceitar outros servicos (Read DTC,
    Security Access, etc.) -- sem ela, alguns modulos respondem
    negativamente ou simplesmente ignoram os comandos seguintes. Baseado no
    fluxo real de conexao usado pelo freediag (diag_l2_iso14230.c).
    """
    send_and_receive_with_retry(transport, codec, payload=bytes([0x10, session_type]), max_attempts=max_attempts)


def send_tester_present(transport, codec: FrameCodec) -> None:
    """
    Envia TesterPresent (Service 0x3E). Deve ser chamado periodicamente
    enquanto a ferramenta estiver conectada mas ociosa, para evitar que o
    modulo volte ao modo normal apos P3max (~5s) de inatividade e encerre a
    sessao de diagnostico -- prática padrao em qualquer ferramenta KWP2000
    real (freediag, por exemplo, faz keepalive automatico).
    """
    send_and_receive(transport, codec, payload=bytes([0x3E, 0x00]))


def send_and_receive_with_keepalive(
    transport,
    codec: FrameCodec,
    payload: bytes,
    max_attempts: int = 5,
) -> ParsedFrame:
    """
    Como `send_and_receive_with_retry`, mas pra usar DEPOIS que uma sessao
    de diagnostico (StartDiagnosticSession) ja foi estabelecida -- ex.:
    ReadECUId, ReadDTC. Documentado como padrao real de falha do KWP2000
    (ver docs/pesquisa-e-evolucao-do-projeto.md secao 11): a ECU derruba a
    sessao sozinha se ficar sem nenhuma atividade de diagnostico por
    P3max (~5s), e o proximo pedido simplesmente para de responder -- sem
    nenhum erro explicito, parecendo problema de cabo/linha quando na
    verdade e so a sessao ter expirado.

    Em `KLineTimeoutError`, manda TesterPresent (Service 0x3E) antes de
    tentar o pedido original de novo, reforcando a sessao. Se a sessao ja
    tiver caido de vez, o proprio TesterPresent tambem nao recebe resposta
    -- isso e tratado como mais uma tentativa comum (nao quebra o loop),
    ate `max_attempts` esgotar. Nao usar isso pra `start_diagnostic_session`
    em si: TesterPresent so faz sentido depois que a sessao ja existe.
    """
    last_error: Exception | None = None
    for _attempt in range(max_attempts):
        try:
            return send_and_receive(transport, codec, payload=payload)
        except KLineTimeoutError as err:
            last_error = err
            try:
                send_tester_present(transport, codec)
            except KLineError:
                pass  # sessao provavelmente ja caiu -- deixa a proxima tentativa decidir
        except EchoMismatchError as err:
            last_error = err
    raise KLineTimeoutError(
        f"Sem resposta valida apos {max_attempts} tentativas (com TesterPresent de reforco "
        f"entre elas). Ultimo erro: {last_error}"
    )
