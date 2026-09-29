"""
Pareamento de telecomando/chave no módulo de Alarme (Pino 8).

O ID de rotina usado abaixo (0xE0) e o formato exato dos parametros sao
PLACEHOLDERS -- o comando real de "aprender nova chave" usado pelo modulo de
alarme do Astra e desconhecido ate termos uma captura real do barramento
(cabo fisico ainda nao disponivel). Requer Security Access previo
(astra_kline.security_access.unlock).
"""

from astra_kline import protocol
from astra_kline.errors import NegativeResponseError, SecurityAccessDeniedError
from astra_kline.framing import FrameCodec

LEARN_NEW_KEY_ROUTINE_ID = 0xE0  # PLACEHOLDER: id real desconhecido, pendente de captura


def learn_new_key(transport, codec: FrameCodec) -> None:
    try:
        protocol.send_and_receive_with_keepalive(
            transport, codec, payload=bytes([0x31, LEARN_NEW_KEY_ROUTINE_ID])
        )
    except NegativeResponseError as err:
        if err.code == 0x33:
            raise SecurityAccessDeniedError(err.code) from err
        raise
