"""Exceções específicas para falhas de comunicação na Linha K."""


class KLineError(Exception):
    """Classe base para todos os erros de comunicação K-Line."""


class KLineTimeoutError(KLineError):
    """Nenhuma resposta recebida dentro do tempo esperado."""


class EchoMismatchError(KLineError):
    """O eco half-duplex lido não corresponde aos bytes enviados."""

    def __init__(self, expected: bytes, received: bytes):
        self.expected = expected
        self.received = received
        super().__init__(
            f"Echo mismatch: esperado {expected.hex(' ').upper()}, "
            f"recebido {received.hex(' ').upper()}"
        )


class NegativeResponseError(KLineError):
    """O módulo respondeu com Negative Response (0x7F) e um código de erro."""

    def __init__(self, code: int):
        self.code = code
        super().__init__(f"Resposta negativa do módulo, código de erro: 0x{code:02X}")


class ProtocolInitError(KLineError):
    """Falha durante o 5-baud init ou o handshake de KeyBytes."""


class SecurityAccessDeniedError(KLineError):
    """Chave incorreta enviada no Security Access (negative response 0x35)."""

    def __init__(self, code: int = 0x35):
        self.code = code
        super().__init__(f"Security Access negado (chave invalida), codigo: 0x{code:02X}")


class SecurityAccessLockedError(KLineError):
    """Modulo bloqueado por excesso de tentativas de Security Access (negative response 0x36)."""

    def __init__(self, code: int = 0x36):
        self.code = code
        super().__init__(
            f"Modulo bloqueado por excesso de tentativas de Security Access, codigo: 0x{code:02X}"
        )
