"""
ECU/módulo simulado: reage ao 5-baud init e aos serviços de diagnóstico
de forma plausível, para exercitar toda a pilha de protocolo sem o cabo
físico. Não busca ser fiel ao firmware real da GM/Opel.
"""

from astra_kline.framing import FrameCodec, encode_dtc
from astra_kline.security_access import SeedKeyAlgorithm, XorSeedKeyAlgorithm


class SimulatedECU:
    def __init__(
        self,
        codec: FrameCodec,
        kb1: int,
        kb2: int,
        target_address: int,
        security_algorithm: SeedKeyAlgorithm | None = None,
    ):
        self.codec = codec
        self.kb1 = kb1
        self.kb2 = kb2
        self.target_address = target_address
        self._state = "IDLE"
        self._dtcs: list[tuple[str, int]] = [("P0300", 0x08)]
        self._security_algorithm = security_algorithm or XorSeedKeyAlgorithm(0xFF)
        self._security_unlocked = False
        self._failed_attempts = 0
        self._last_seed: bytes | None = None

    def on_wakeup(self, address: int) -> bytes:
        self._state = "AWAITING_KEYBYTE_ACK"
        return bytes([0x55, self.kb1, self.kb2])

    def on_fast_init(self) -> None:
        """
        Fast Init (ISO 14230-4): ao contrario do 5-baud init, o pulso de
        wake-up nao gera uma resposta imediata (sem Sync Byte/KeyBytes) --
        a ECU so responde quando recebe a primeira mensagem real
        (StartCommunication, Service 0x81).
        """
        self._state = "READY"

    def on_bytes(self, data: bytes) -> bytes:
        if self._state == "AWAITING_KEYBYTE_ACK":
            return self._handle_keybyte_ack(data)
        if self._state == "READY":
            return self._handle_request(data)
        return b""

    def _handle_keybyte_ack(self, data: bytes) -> bytes:
        expected = bytes([self.kb2 ^ 0xFF])
        if data != expected:
            return b""
        self._state = "READY"
        return bytes([self.target_address ^ 0xFF])

    def _handle_request(self, raw: bytes) -> bytes:
        parsed = self.codec.parse(raw)
        service = parsed.payload[0]
        if service == 0x81:  # StartCommunication (Fast Init)
            return self.codec.build(bytes([0xC1, self.kb1, self.kb2]))
        if service == 0x10:
            session_type = parsed.payload[1] if len(parsed.payload) > 1 else 0
            return self.codec.build(bytes([0x50, session_type]))
        if service == 0x3E:
            sub = parsed.payload[1] if len(parsed.payload) > 1 else 0
            return self.codec.build(bytes([0x7E, sub]))
        if service == 0x1A:
            return self.codec.build(bytes([0x5A]) + b"ASTRA-SIM-ECU")
        if service == 0x18:
            return self._handle_read_dtc()
        if service == 0x14:
            self._dtcs = []
            return self.codec.build(bytes([0x54]))
        if service == 0x21:
            block_id = parsed.payload[1]
            return self._handle_measuring_block(block_id)
        if service == 0x27:
            return self._handle_security_access(parsed.payload)
        if service == 0x31:
            return self._handle_routine_control(parsed.payload)
        return self.codec.build(bytes([0x7F, service, 0x11]))  # 0x11 = serviceNotSupported

    def _handle_read_dtc(self) -> bytes:
        response = bytearray([0x58, len(self._dtcs)])
        for code, status in self._dtcs:
            b1, b2 = encode_dtc(code)
            response += bytes([b1, b2, status])
        return self.codec.build(bytes(response))

    def _handle_measuring_block(self, block_id: int) -> bytes:
        if block_id == 1:  # RPM, convencao raw = rpm / 0.25
            raw_rpm = int(3000 / 0.25).to_bytes(2, "big")
            return self.codec.build(bytes([0x61, block_id]) + raw_rpm)
        if block_id == 2:  # Temperatura do motor, convencao raw = temp + 40
            raw_temp = bytes([90 + 40])
            return self.codec.build(bytes([0x61, block_id]) + raw_temp)
        return self.codec.build(bytes([0x7F, 0x21, 0x31]))  # 0x31 = requestOutOfRange

    def _handle_security_access(self, payload: bytes) -> bytes:
        subfunction = payload[1]
        if subfunction % 2 == 1:  # subfunction impar = request seed
            self._last_seed = bytes([0x12, 0x34])
            return self.codec.build(bytes([0x67, subfunction]) + self._last_seed)

        # subfunction par = send key
        if self._failed_attempts >= 3:
            return self.codec.build(bytes([0x7F, 0x27, 0x36]))  # exceedNumberOfAttempts

        received_key = payload[2:]
        expected_key = self._security_algorithm.compute_key(self._last_seed or b"")
        if received_key == expected_key:
            self._security_unlocked = True
            self._failed_attempts = 0
            return self.codec.build(bytes([0x67, subfunction]))

        self._failed_attempts += 1
        if self._failed_attempts >= 3:
            return self.codec.build(bytes([0x7F, 0x27, 0x36]))
        return self.codec.build(bytes([0x7F, 0x27, 0x35]))  # invalidKey

    def _handle_routine_control(self, payload: bytes) -> bytes:
        routine_id = payload[1]
        if routine_id == 0xE0:  # PLACEHOLDER: id real de "aprender chave" desconhecido
            if not self._security_unlocked:
                return self.codec.build(bytes([0x7F, 0x31, 0x33]))  # securityAccessDenied
            self._security_unlocked = False
            return self.codec.build(bytes([0x71, 0xE0, 0x00]))
        return self.codec.build(bytes([0x7F, 0x31, 0x31]))  # requestOutOfRange
