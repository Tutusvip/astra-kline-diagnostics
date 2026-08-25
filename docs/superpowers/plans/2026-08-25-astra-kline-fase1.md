# Astra K-Line Fase 1: Core de Protocolo + Serviços de Diagnóstico — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Substituir o script único `astra_kline.py` por um pacote `astra_kline/` modular e testável sem hardware real, cobrindo 5-baud init, detecção de protocolo (KW82/KWP2000), tratamento robusto de eco half-duplex, e os serviços Read DTC / Clear DTC / Read Measuring Block / Read ECU Identification.

**Architecture:** Camadas independentes por responsabilidade: `transport` (ITransport + implementação real via pyserial + implementação simulada), `framing` (checksum, encode/decode de frames KW82 e KWP2000, encode/decode de DTC), `ecu_sim` (módulo fake que reage ao 5-baud init e aos serviços, usado pela implementação simulada de transporte), `protocol` (5-baud init, detecção de protocolo, envio/recepção com validação de eco) e `services` (funções de alto nível que a futura GUI vai chamar). Todas as camadas acima de `transport` são agnósticas a hardware — os mesmos testes rodam com `SimulatedTransport` hoje e, quando o cabo chegar, com `RealSerialTransport`.

**Tech Stack:** Python 3.11+, pyserial, pytest.

**Spec:** [docs/superpowers/specs/2026-08-25-astra-kline-fase1-design.md](../specs/2026-08-25-astra-kline-fase1-design.md)

## Global Constraints

- Toda a funcionalidade desta fase deve ser exercitável de ponta a ponta via `SimulatedTransport`, sem hardware real (o cabo ainda não está disponível).
- Checksum = soma dos bytes módulo 256 (`sum(data) & 0xFF`) para KW82 e KWP2000.
- Identificadores de código (classes, funções, variáveis) em inglês; mensagens de log/print, docstrings e comentários em português — mesmo estilo do script original `astra_kline.py`.
- Sem Security Access/PIN, pareamento de telecomando ou GUI nesta fase — isso fica para as Fases 2 e 3.
- Testes automatizados com pytest, determinísticos, sem depender de tempo real de espera (o `SimulatedTransport` responde de forma síncrona).
- Regra de detecção de protocolo (KB1 == KB2 → KW82, senão KWP2000) é um placeholder documentado, ajustável quando houver capturas reais dos módulos do Astra — não travar o design em torno dela.

---

### Task 1: Fundações do pacote — erros, timings e setup de projeto

**Files:**
- Create: `astra_kline/__init__.py`
- Create: `astra_kline/errors.py`
- Create: `astra_kline/timing.py`
- Create: `requirements.txt`
- Create: `conftest.py`
- Test: `tests/test_errors.py`

**Interfaces:**
- Produces: `KLineError`, `KLineTimeoutError`, `EchoMismatchError(expected: bytes, received: bytes)`, `NegativeResponseError(code: int)`, `ProtocolInitError` (todas em `astra_kline/errors.py`); constantes `P1_MIN, P1_MAX, P2_MIN, P2_MAX, P3_MIN, P3_MAX, P4_MIN, P4_MAX, W1_MAX, W4_MAX, W5_MIN, KW82_INTERBYTE_TIMEOUT` (todas em segundos, em `astra_kline/timing.py`).

- [ ] **Step 1: Criar estrutura de pacote e arquivo de teste com o primeiro caso falhando**

Criar `astra_kline/__init__.py` vazio.

Criar `conftest.py` na raiz do projeto:

```python
# Garante que o pacote astra_kline (na raiz do projeto) seja importável pelos testes,
# independente de onde o pytest for invocado.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
```

Criar `tests/test_errors.py`:

```python
from astra_kline.errors import EchoMismatchError, NegativeResponseError


def test_echo_mismatch_error_message_shows_expected_and_received():
    err = EchoMismatchError(expected=bytes([0x01, 0x02]), received=bytes([0x01, 0x03]))
    assert "01 02" in str(err).upper()
    assert "01 03" in str(err).upper()


def test_negative_response_error_message_shows_code():
    err = NegativeResponseError(code=0x11)
    assert "11" in str(err)
```

- [ ] **Step 2: Rodar o teste e confirmar que falha**

Run: `pytest tests/test_errors.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.errors'`

- [ ] **Step 3: Implementar `astra_kline/errors.py`**

```python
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
```

- [ ] **Step 4: Rodar o teste e confirmar que passa**

Run: `pytest tests/test_errors.py -v`
Expected: PASS (2 testes)

- [ ] **Step 5: Criar `astra_kline/timing.py` e `requirements.txt`**

Criar `astra_kline/timing.py`:

```python
"""
Constantes de tempo das normas ISO 9141-2 e ISO 14230-2 (KWP2000).
Todos os valores em segundos.
"""

# ISO 14230-2 (KWP2000)
P1_MIN = 0.000   # tempo mínimo entre bytes de uma mensagem da ECU
P1_MAX = 0.020   # tempo máximo entre bytes de uma mensagem da ECU
P2_MIN = 0.025   # tempo mínimo antes da ECU responder ao tester
P2_MAX = 0.050   # tempo máximo antes da ECU responder ao tester
P3_MIN = 0.055   # tempo mínimo entre o fim de uma resposta e a próxima mensagem do tester
P3_MAX = 5.000   # tempo máximo antes da ECU voltar ao modo não-diagnóstico
P4_MIN = 0.005   # tempo mínimo entre bytes de uma mensagem do tester
P4_MAX = 0.020   # tempo máximo entre bytes de uma mensagem do tester

# ISO 9141-2 (sequência de 5-baud init)
W1_MAX = 0.300   # tempo máximo entre o fim do wake-up e o Sync Byte (0x55)
W4_MAX = 0.050   # tempo máximo entre o último KeyByte e a confirmação do tester
W5_MIN = 0.300   # tempo mínimo de espera antes de tentar um novo wake-up

# Timeout usado para "fechar" a leitura de uma resposta KW82 por ausência de novos bytes
# (KW82 não tem um campo de tamanho explícito no cabeçalho).
KW82_INTERBYTE_TIMEOUT = 0.020
```

Criar `requirements.txt`:

```
pyserial>=3.5
pytest>=8.0
```

- [ ] **Step 6: Commit**

```bash
git add astra_kline/__init__.py astra_kline/errors.py astra_kline/timing.py requirements.txt conftest.py tests/test_errors.py
git commit -m "feat: fundacoes do pacote astra_kline (erros e timings)"
```

---

### Task 2: `framing.py` — checksum, frames KW82/KWP2000 e encode/decode de DTC

**Files:**
- Create: `astra_kline/framing.py`
- Test: `tests/test_framing.py`

**Interfaces:**
- Consumes: nada (módulo independente, sem dependências internas).
- Produces: `checksum(data: bytes) -> int`; `ParsedFrame(payload: bytes, is_negative: bool, negative_code: int | None)`; `FrameCodec` (ABC com `build(payload: bytes) -> bytes`, `parse(raw: bytes) -> ParsedFrame`, `read_response(transport, timeout: float) -> bytes`); `KW82Frame()`; `KWP2000Frame(target_address: int, source_address: int = 0xF1)`; `decode_dtc(b1: int, b2: int) -> str`; `encode_dtc(code: str) -> tuple[int, int]`.

- [ ] **Step 1: Escrever os testes de checksum e round-trip de frames (falhando)**

Criar `tests/test_framing.py`:

```python
import pytest

from astra_kline.framing import (
    KW82Frame,
    KWP2000Frame,
    checksum,
    decode_dtc,
    encode_dtc,
)


def test_checksum_is_sum_modulo_256():
    assert checksum(bytes([0x10, 0x20, 0x30])) == 0x60
    assert checksum(bytes([0xFF, 0xFF])) == 0xFE


def test_kw82_build_appends_checksum():
    codec = KW82Frame()
    frame = codec.build(bytes([0x1A, 0x80]))
    assert frame == bytes([0x1A, 0x80, 0x1A + 0x80])


def test_kw82_parse_round_trip():
    codec = KW82Frame()
    frame = codec.build(bytes([0x5A, 0x41, 0x42]))
    parsed = codec.parse(frame)
    assert parsed.payload == bytes([0x5A, 0x41, 0x42])
    assert parsed.is_negative is False


def test_kw82_parse_rejects_bad_checksum():
    codec = KW82Frame()
    with pytest.raises(ValueError):
        codec.parse(bytes([0x5A, 0x41, 0x00]))


def test_kw82_parse_detects_negative_response():
    codec = KW82Frame()
    frame = codec.build(bytes([0x7F, 0x18, 0x11]))
    parsed = codec.parse(frame)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x11


def test_kwp2000_build_and_parse_round_trip():
    codec = KWP2000Frame(target_address=0x01, source_address=0xF1)
    frame = codec.build(bytes([0x1A, 0x80]))
    assert frame[0] == 0x80 | 2  # formato: sem endereco extra, length=2
    assert frame[1] == 0x01
    assert frame[2] == 0xF1
    parsed = codec.parse(frame)
    assert parsed.payload == bytes([0x1A, 0x80])
    assert parsed.is_negative is False


def test_kwp2000_parse_rejects_bad_checksum():
    codec = KWP2000Frame(target_address=0x01)
    frame = bytearray(codec.build(bytes([0x1A, 0x80])))
    frame[-1] ^= 0xFF
    with pytest.raises(ValueError):
        codec.parse(bytes(frame))


def test_kwp2000_parse_detects_negative_response():
    codec = KWP2000Frame(target_address=0x01)
    frame = codec.build(bytes([0x7F, 0x18, 0x11]))
    parsed = codec.parse(frame)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x11


def test_decode_dtc_p0300():
    assert decode_dtc(0x03, 0x00) == "P0300"


def test_encode_dtc_is_inverse_of_decode():
    b1, b2 = encode_dtc("P0300")
    assert (b1, b2) == (0x03, 0x00)
    assert decode_dtc(b1, b2) == "P0300"
```

- [ ] **Step 2: Rodar os testes e confirmar que falham**

Run: `pytest tests/test_framing.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.framing'`

- [ ] **Step 3: Implementar `astra_kline/framing.py`**

```python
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
    Formato com cabeçalho de tamanho (ISO 14230-2, endereçamento físico):
    FMT (0x80 | tamanho, ou 0x80 + byte de tamanho explícito se tamanho >= 64),
    TGT (endereço do módulo), SRC (endereço do tester), payload, checksum.
    """

    def __init__(self, target_address: int, source_address: int = 0xF1):
        self.target_address = target_address
        self.source_address = source_address

    def build(self, payload: bytes) -> bytes:
        fmt = 0x80 | (len(payload) & 0x3F)
        header = bytes([fmt, self.target_address, self.source_address])
        frame_wo_checksum = header + payload
        return frame_wo_checksum + bytes([checksum(frame_wo_checksum)])

    def parse(self, raw: bytes) -> ParsedFrame:
        if len(raw) < 5:
            raise ValueError("Frame KWP2000 precisa de ao menos 5 bytes")
        fmt = raw[0]
        length = fmt & 0x3F
        offset = 3
        if length == 0:
            length = raw[3]
            offset = 4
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
        length = fmt & 0x3F
        header_and_length_bytes = fmt_byte
        if length == 0:
            length_byte = transport.read(1, timeout=timeout)
            if not length_byte:
                return header_and_length_bytes
            length = length_byte[0]
            header_and_length_bytes += length_byte
        remaining = 2 + length + 1  # target + source + payload + checksum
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
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_framing.py -v`
Expected: PASS (9 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/framing.py tests/test_framing.py
git commit -m "feat: codecs de frame KW82/KWP2000 e encode/decode de DTC"
```

---

### Task 3: `transport.py` — `ITransport` e `RealSerialTransport`

**Files:**
- Create: `astra_kline/transport.py`
- Test: `tests/test_transport.py`

**Interfaces:**
- Consumes: nada (usa apenas `pyserial`, dependência externa).
- Produces: `ITransport` (ABC com `open()`, `close()`, `write(data: bytes)`, `read(size: int, timeout: float | None = None) -> bytes`, `read_available() -> bytes`, `send_wakeup_byte(address: int) -> None`); `TransportNotOpenError`; `RealSerialTransport(port: str, baudrate: int = 10400)`.

- [ ] **Step 1: Escrever os testes de contrato "não aberto" (falhando)**

Criar `tests/test_transport.py`:

```python
import pytest

from astra_kline.transport import RealSerialTransport, TransportNotOpenError


def test_write_without_open_raises():
    transport = RealSerialTransport(port="COM99")
    with pytest.raises(TransportNotOpenError):
        transport.write(b"\x01")


def test_read_without_open_raises():
    transport = RealSerialTransport(port="COM99")
    with pytest.raises(TransportNotOpenError):
        transport.read(1)
```

- [ ] **Step 2: Rodar os testes e confirmar que falham**

Run: `pytest tests/test_transport.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.transport'`

- [ ] **Step 3: Implementar `astra_kline/transport.py` (interface + implementação real)**

```python
"""
Camada de transporte: abstrai o acesso físico à Linha K atrás de uma
interface comum, para que o restante do sistema não precise saber se
está falando com o cabo real ou com uma ECU simulada.
"""

import time
from abc import ABC, abstractmethod

import serial


class TransportNotOpenError(RuntimeError):
    """A porta/transporte não foi aberta antes do uso."""


class ITransport(ABC):
    @abstractmethod
    def open(self) -> None: ...

    @abstractmethod
    def close(self) -> None: ...

    @abstractmethod
    def write(self, data: bytes) -> None: ...

    @abstractmethod
    def read(self, size: int, timeout: float | None = None) -> bytes: ...

    @abstractmethod
    def read_available(self) -> bytes: ...

    @abstractmethod
    def send_wakeup_byte(self, address: int) -> None:
        """Executa o wake-up a 5 baud e retorna à velocidade operacional."""


class RealSerialTransport(ITransport):
    """Transporte real via cabo KKL 409.1 (FTDI FT232RL) usando pyserial."""

    def __init__(self, port: str, baudrate: int = 10400):
        self.port = port
        self.baudrate = baudrate
        self._ser: serial.Serial | None = None

    def open(self) -> None:
        self._ser = serial.Serial(
            port=self.port,
            baudrate=self.baudrate,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=2.0,
        )
        self._ser.reset_input_buffer()
        self._ser.reset_output_buffer()

    def close(self) -> None:
        if self._ser and self._ser.is_open:
            self._ser.close()
        self._ser = None

    def _require_open(self) -> serial.Serial:
        if self._ser is None or not self._ser.is_open:
            raise TransportNotOpenError("Porta serial nao esta aberta. Chame open() primeiro.")
        return self._ser

    def write(self, data: bytes) -> None:
        ser = self._require_open()
        ser.write(data)
        ser.flush()

    def read(self, size: int, timeout: float | None = None) -> bytes:
        ser = self._require_open()
        if timeout is not None:
            ser.timeout = timeout
        return ser.read(size)

    def read_available(self) -> bytes:
        ser = self._require_open()
        return ser.read(ser.in_waiting or 0)

    def send_wakeup_byte(self, address: int) -> None:
        self.close()
        wakeup_ser = serial.Serial(
            port=self.port,
            baudrate=5,
            bytesize=serial.EIGHTBITS,
            parity=serial.PARITY_NONE,
            stopbits=serial.STOPBITS_ONE,
            timeout=3.0,
        )
        wakeup_ser.write(bytes([address]))
        wakeup_ser.flush()
        time.sleep(0.5)
        wakeup_ser.close()
        self.open()
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_transport.py -v`
Expected: PASS (2 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/transport.py tests/test_transport.py
git commit -m "feat: interface ITransport e implementacao real via pyserial"
```

---

### Task 4: `ecu_sim.py` — ECU simulada

**Files:**
- Create: `astra_kline/ecu_sim.py`
- Test: `tests/test_ecu_sim.py`

**Interfaces:**
- Consumes: `FrameCodec`, `encode_dtc` de `astra_kline/framing.py` (Task 2).
- Produces: `SimulatedECU(codec: FrameCodec, kb1: int, kb2: int, target_address: int)` com métodos `on_wakeup(address: int) -> bytes` e `on_bytes(data: bytes) -> bytes`. Comportamento: responde a wake-up com `0x55, kb1, kb2`; espera o complemento de `kb2` para liberar o handshake (retorna o complemento do endereço); depois disso, responde aos serviços `0x1A` (Read ECU ID), `0x18` (Read DTC), `0x14` (Clear DTC) e `0x21` (Read Measuring Block, blocos `1`=RPM e `2`=temperatura do motor); qualquer outro serviço gera Negative Response `0x7F <service> 0x11`.

- [ ] **Step 1: Escrever os testes do comportamento da ECU simulada (falhando)**

Criar `tests/test_ecu_sim.py`:

```python
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame


def _make_ecu():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    return ecu, codec


def test_on_wakeup_returns_sync_and_keybytes():
    ecu, _ = _make_ecu()
    response = ecu.on_wakeup(0x01)
    assert response == bytes([0x55, 0x6B, 0x8F])


def test_keybyte_ack_accepts_correct_complement():
    ecu, _ = _make_ecu()
    ecu.on_wakeup(0x01)
    ack = ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    assert ack == bytes([0x01 ^ 0xFF])


def test_keybyte_ack_ignores_wrong_complement():
    ecu, _ = _make_ecu()
    ecu.on_wakeup(0x01)
    ack = ecu.on_bytes(bytes([0x00]))
    assert ack == b""


def test_read_dtc_returns_one_fake_dtc():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    request = codec.build(bytes([0x18, 0x00]))
    raw_response = ecu.on_bytes(request)
    parsed = codec.parse(raw_response)
    assert parsed.payload[0] == 0x58
    assert parsed.payload[1] == 1


def test_clear_dtc_empties_dtc_list():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    ecu.on_bytes(codec.build(bytes([0x14, 0xFF, 0x00])))
    raw_response = ecu.on_bytes(codec.build(bytes([0x18, 0x00])))
    parsed = codec.parse(raw_response)
    assert parsed.payload[1] == 0


def test_unsupported_service_returns_negative_response():
    ecu, codec = _make_ecu()
    ecu.on_wakeup(0x01)
    ecu.on_bytes(bytes([0x8F ^ 0xFF]))
    raw_response = ecu.on_bytes(codec.build(bytes([0x99])))
    parsed = codec.parse(raw_response)
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x11
```

- [ ] **Step 2: Rodar os testes e confirmar que falham**

Run: `pytest tests/test_ecu_sim.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.ecu_sim'`

- [ ] **Step 3: Implementar `astra_kline/ecu_sim.py`**

```python
"""
ECU/módulo simulado: reage ao 5-baud init e aos serviços de diagnóstico
de forma plausível, para exercitar toda a pilha de protocolo sem o cabo
físico. Não busca ser fiel ao firmware real da GM/Opel.
"""

from astra_kline.framing import FrameCodec, encode_dtc


class SimulatedECU:
    def __init__(self, codec: FrameCodec, kb1: int, kb2: int, target_address: int):
        self.codec = codec
        self.kb1 = kb1
        self.kb2 = kb2
        self.target_address = target_address
        self._state = "IDLE"
        self._dtcs: list[tuple[str, int]] = [("P0300", 0x08)]

    def on_wakeup(self, address: int) -> bytes:
        self._state = "AWAITING_KEYBYTE_ACK"
        return bytes([0x55, self.kb1, self.kb2])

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
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_ecu_sim.py -v`
Expected: PASS (6 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/ecu_sim.py tests/test_ecu_sim.py
git commit -m "feat: ecu simulada para desenvolvimento sem o cabo fisico"
```

---

### Task 5: `SimulatedTransport` em `transport.py`

**Files:**
- Modify: `astra_kline/transport.py`
- Modify: `tests/test_transport.py`

**Interfaces:**
- Consumes: `ITransport`, `TransportNotOpenError` (Task 3, mesmo arquivo); duck-types um objeto ECU com `on_wakeup(address: int) -> bytes` e `on_bytes(data: bytes) -> bytes` (implementado por `SimulatedECU`, Task 4, mas sem import direto — tipagem estrutural).
- Produces: `SimulatedTransport(ecu)`, implementando `ITransport` por completo.

- [ ] **Step 1: Escrever os testes do `SimulatedTransport` (falhando)**

Adicionar ao final de `tests/test_transport.py`:

```python
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _make_simulated_transport():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    return SimulatedTransport(ecu)


def test_simulated_transport_echoes_written_bytes():
    transport = _make_simulated_transport()
    transport.open()
    transport.write(bytes([0xAA]))
    assert transport.read(1) == bytes([0xAA])


def test_simulated_transport_wakeup_then_ack_flow():
    transport = _make_simulated_transport()
    transport.open()
    transport.send_wakeup_byte(0x01)
    assert transport.read(3) == bytes([0x55, 0x6B, 0x8F])
    transport.write(bytes([0x8F ^ 0xFF]))
    echo = transport.read(1)
    ack = transport.read(1)
    assert echo == bytes([0x8F ^ 0xFF])
    assert ack == bytes([0x01 ^ 0xFF])


def test_simulated_transport_write_before_open_raises():
    transport = _make_simulated_transport()
    with pytest.raises(TransportNotOpenError):
        transport.write(b"\x01")
```

- [ ] **Step 2: Rodar os testes e confirmar que falham**

Run: `pytest tests/test_transport.py -v`
Expected: FAIL com `ImportError: cannot import name 'SimulatedTransport'`

- [ ] **Step 3: Implementar `SimulatedTransport` (adicionar ao final de `astra_kline/transport.py`)**

```python
from typing import Any


class SimulatedTransport(ITransport):
    """
    Transporte simulado: não usa hardware nenhum. Todo `write()` gera
    automaticamente o eco half-duplex, seguido (se houver) da resposta
    da ECU simulada, ambos disponíveis para leitura via `read()`.
    """

    def __init__(self, ecu: Any):
        self._ecu = ecu
        self._rx = bytearray()
        self._open = False

    def open(self) -> None:
        self._open = True

    def close(self) -> None:
        self._open = False

    def _require_open(self) -> None:
        if not self._open:
            raise TransportNotOpenError("Transporte simulado nao esta aberto. Chame open() primeiro.")

    def write(self, data: bytes) -> None:
        self._require_open()
        self._rx += data  # eco half-duplex
        reply = self._ecu.on_bytes(data)
        if reply:
            self._rx += reply

    def read(self, size: int, timeout: float | None = None) -> bytes:
        self._require_open()
        n = min(size, len(self._rx))
        chunk = bytes(self._rx[:n])
        del self._rx[:n]
        return chunk

    def read_available(self) -> bytes:
        self._require_open()
        chunk = bytes(self._rx)
        self._rx.clear()
        return chunk

    def send_wakeup_byte(self, address: int) -> None:
        self._require_open()
        self._rx += self._ecu.on_wakeup(address)
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_transport.py -v`
Expected: PASS (5 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/transport.py tests/test_transport.py
git commit -m "feat: transporte simulado para desenvolvimento sem o cabo fisico"
```

---

### Task 6: `protocol.py` — 5-baud init, detecção de protocolo e envio/recepção

**Files:**
- Create: `astra_kline/protocol.py`
- Test: `tests/test_protocol.py`

**Interfaces:**
- Consumes: `astra_kline.timing` (Task 1); `EchoMismatchError, KLineTimeoutError, NegativeResponseError, ProtocolInitError` (Task 1); `FrameCodec, KW82Frame, KWP2000Frame` (Task 2); `ITransport`-compatível (Task 3/5); `SimulatedECU`, `SimulatedTransport` (Tasks 4/5, usados só nos testes).
- Produces: `ProtocolKind` (Enum: `KW82`, `KWP2000`); `ProtocolInfo(kind, kb1, kb2)`; `detect_protocol(kb1: int, kb2: int) -> ProtocolKind`; `slow_5baud_init(transport, target_address: int) -> ProtocolInfo`; `make_codec(info: ProtocolInfo, target_address: int) -> FrameCodec`; `send_and_receive(transport, codec: FrameCodec, payload: bytes) -> ParsedFrame`.

- [ ] **Step 1: Escrever os testes de init e envio/recepção (falhando)**

Criar `tests/test_protocol.py`:

```python
import pytest

from astra_kline import protocol
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.errors import NegativeResponseError
from astra_kline.framing import KW82Frame, KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _kwp2000_setup():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    return transport, codec


def test_slow_5baud_init_detects_kwp2000_when_keybytes_differ():
    transport, _ = _kwp2000_setup()
    info = protocol.slow_5baud_init(transport, target_address=0x01)
    assert info.kind is protocol.ProtocolKind.KWP2000
    assert (info.kb1, info.kb2) == (0x6B, 0x8F)


def test_slow_5baud_init_detects_kw82_when_keybytes_match():
    codec = KW82Frame()
    ecu = SimulatedECU(codec=codec, kb1=0x8F, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    info = protocol.slow_5baud_init(transport, target_address=0x01)
    assert info.kind is protocol.ProtocolKind.KW82


def test_send_and_receive_reads_ecu_id():
    transport, codec = _kwp2000_setup()
    protocol.slow_5baud_init(transport, target_address=0x01)
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]))
    assert parsed.payload[0] == 0x5A


def test_send_and_receive_raises_negative_response_for_unsupported_service():
    transport, codec = _kwp2000_setup()
    protocol.slow_5baud_init(transport, target_address=0x01)
    with pytest.raises(NegativeResponseError):
        protocol.send_and_receive(transport, codec, payload=bytes([0x99]))


def test_make_codec_returns_kwp2000_for_kwp2000_info():
    info = protocol.ProtocolInfo(kind=protocol.ProtocolKind.KWP2000, kb1=0x6B, kb2=0x8F)
    codec = protocol.make_codec(info, target_address=0x01)
    assert isinstance(codec, KWP2000Frame)


def test_make_codec_returns_kw82_for_kw82_info():
    info = protocol.ProtocolInfo(kind=protocol.ProtocolKind.KW82, kb1=0x8F, kb2=0x8F)
    codec = protocol.make_codec(info, target_address=0x01)
    assert isinstance(codec, KW82Frame)
```

- [ ] **Step 2: Rodar os testes e confirmar que falham**

Run: `pytest tests/test_protocol.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.protocol'`

- [ ] **Step 3: Implementar `astra_kline/protocol.py`**

```python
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
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_protocol.py -v`
Expected: PASS (6 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/protocol.py tests/test_protocol.py
git commit -m "feat: 5-baud init, deteccao de protocolo e envio/recepcao com validacao de eco"
```

---

### Task 7: `services.py` — DTC, Clear DTC, Measuring Blocks e ECU ID

**Files:**
- Create: `astra_kline/services.py`
- Test: `tests/test_services.py`

**Interfaces:**
- Consumes: `astra_kline.protocol.send_and_receive`, `astra_kline.protocol.slow_5baud_init` (Task 6); `FrameCodec`, `decode_dtc` (Task 2); `SimulatedECU`, `SimulatedTransport`, `KWP2000Frame` (usados só nos testes).
- Produces: `DTC(code: str, status: int)` (dataclass); `read_ecu_id(transport, codec) -> str`; `read_dtcs(transport, codec) -> list[DTC]`; `clear_dtcs(transport, codec) -> None`; `read_measuring_block(transport, codec, block_id: int) -> bytes`; `decode_rpm(raw: bytes) -> float`; `decode_coolant_temp(raw: bytes) -> float`.

- [ ] **Step 1: Escrever os testes do fluxo completo de diagnóstico (falhando)**

Criar `tests/test_services.py`:

```python
from astra_kline import protocol, services
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import SimulatedTransport


def _connected():
    codec = KWP2000Frame(target_address=0x01)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x01)
    transport = SimulatedTransport(ecu)
    transport.open()
    protocol.slow_5baud_init(transport, target_address=0x01)
    return transport, codec


def test_read_ecu_id_returns_decoded_string():
    transport, codec = _connected()
    ecu_id = services.read_ecu_id(transport, codec)
    assert ecu_id == "ASTRA-SIM-ECU"


def test_full_dtc_read_clear_cycle():
    transport, codec = _connected()
    dtcs = services.read_dtcs(transport, codec)
    assert dtcs == [services.DTC(code="P0300", status=0x08)]

    services.clear_dtcs(transport, codec)

    dtcs_after_clear = services.read_dtcs(transport, codec)
    assert dtcs_after_clear == []


def test_read_measuring_block_rpm():
    transport, codec = _connected()
    raw = services.read_measuring_block(transport, codec, block_id=1)
    assert services.decode_rpm(raw) == 3000.0


def test_read_measuring_block_coolant_temp():
    transport, codec = _connected()
    raw = services.read_measuring_block(transport, codec, block_id=2)
    assert services.decode_coolant_temp(raw) == 90
```

- [ ] **Step 2: Rodar os testes e confirmar que falham**

Run: `pytest tests/test_services.py -v`
Expected: FAIL com `ModuleNotFoundError: No module named 'astra_kline.services'`

- [ ] **Step 3: Implementar `astra_kline/services.py`**

```python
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
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x1A, 0x80]))
    return parsed.payload[1:].decode("ascii", errors="replace")


def read_dtcs(transport, codec: FrameCodec) -> list[DTC]:
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x18, 0x00]))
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
    protocol.send_and_receive(transport, codec, payload=bytes([0x14, 0xFF, 0x00]))


def read_measuring_block(transport, codec: FrameCodec, block_id: int) -> bytes:
    parsed = protocol.send_and_receive(transport, codec, payload=bytes([0x21, block_id]))
    return parsed.payload[2:]


def decode_rpm(raw: bytes) -> float:
    """Convenção VAG/GM: RPM = valor_bruto * 0.25."""
    return int.from_bytes(raw[:2], "big") * 0.25


def decode_coolant_temp(raw: bytes) -> float:
    """Convenção VAG/GM: temperatura em °C = valor_bruto - 40."""
    return raw[0] - 40
```

- [ ] **Step 4: Rodar os testes e confirmar que passam**

Run: `pytest tests/test_services.py -v`
Expected: PASS (4 testes)

- [ ] **Step 5: Commit**

```bash
git add astra_kline/services.py tests/test_services.py
git commit -m "feat: servicos de diagnostico (read/clear DTC, measuring blocks, ecu id)"
```

---

### Task 8: CLI (`main.py`), retirada do script antigo e documentação da Fase 1

**Files:**
- Create: `main.py`
- Delete: `astra_kline.py`
- Create: `docs/fase1-core-protocolo.md`

**Interfaces:**
- Consumes: `protocol.slow_5baud_init`, `protocol.make_codec` (Task 6); `services.read_ecu_id`, `services.read_dtcs` (Task 7); `RealSerialTransport`, `SimulatedTransport` (Tasks 3/5); `SimulatedECU` (Task 4); `KWP2000Frame` (Task 2).
- Produces: script executável `main.py` com `--sim`, `--port` e `--module {motor,alarme,imobilizador}`.

- [ ] **Step 1: Rodar a suíte completa antes de mexer no script antigo, para confirmar a base está verde**

Run: `pytest -v`
Expected: PASS (todos os testes das Tasks 1-7)

- [ ] **Step 2: Criar `main.py`**

```python
"""
CLI de diagnóstico da Linha K do Astra G. Roda tanto contra o cabo real
quanto contra um módulo simulado (--sim), útil enquanto o cabo físico
não está disponível.
"""

import argparse

from astra_kline import protocol, services
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.transport import RealSerialTransport, SimulatedTransport

MODULE_ADDRESSES = {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}


def build_transport(args):
    if args.sim:
        target_address = MODULE_ADDRESSES[args.module]
        codec = KWP2000Frame(target_address=target_address)
        ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
        transport = SimulatedTransport(ecu)
    else:
        transport = RealSerialTransport(port=args.port)
    transport.open()
    return transport


def main():
    parser = argparse.ArgumentParser(description="Astra G K-Line Diagnostics CLI")
    parser.add_argument("--sim", action="store_true", help="Usa transporte simulado (sem cabo fisico)")
    parser.add_argument("--port", default="COM3", help="Porta serial do cabo (ex: COM3)")
    parser.add_argument("--module", default="motor", choices=list(MODULE_ADDRESSES.keys()))
    args = parser.parse_args()

    target_address = MODULE_ADDRESSES[args.module]
    transport = build_transport(args)

    print(f"[*] Conectando ao modulo '{args.module}' (endereco 0x{target_address:02X})...")
    info = protocol.slow_5baud_init(transport, target_address=target_address)
    print(f"[+] Protocolo detectado: {info.kind.value} (KB1=0x{info.kb1:02X}, KB2=0x{info.kb2:02X})")

    codec = protocol.make_codec(info, target_address=target_address)

    ecu_id = services.read_ecu_id(transport, codec)
    print(f"[+] Identificacao do modulo: {ecu_id}")

    dtcs = services.read_dtcs(transport, codec)
    if dtcs:
        print(f"[+] {len(dtcs)} DTC(s) encontrado(s):")
        for dtc in dtcs:
            print(f"    - {dtc.code} (status 0x{dtc.status:02X})")
    else:
        print("[+] Nenhum DTC encontrado.")

    transport.close()


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Testar a CLI manualmente em modo simulado**

Run: `python main.py --sim --module motor`
Expected: saída mostrando protocolo detectado (KWP2000), identificação `ASTRA-SIM-ECU` e 1 DTC (`P0300`), sem erros.

- [ ] **Step 4: Remover o script antigo `astra_kline.py`**

O conteúdo foi totalmente reimplementado, de forma modular e testada, no pacote `astra_kline/`. Remover o arquivo raiz redundante:

```bash
git rm astra_kline.py
```

- [ ] **Step 5: Escrever `docs/fase1-core-protocolo.md`**

```markdown
# Fase 1 — Core de Protocolo + Serviços de Diagnóstico

## O que foi implementado

- Pacote `astra_kline/` substituindo o script único `astra_kline.py`.
- `transport.py`: interface `ITransport` com duas implementações —
  `RealSerialTransport` (pyserial, cabo KKL 409.1) e `SimulatedTransport`
  (ECU falsa em memória, sem hardware). Ambas expõem a mesma interface,
  então protocolo e serviços não sabem qual está por trás.
- `framing.py`: checksum (soma módulo 256), `KW82Frame` (payload +
  checksum, leitura por timeout entre bytes) e `KWP2000Frame` (cabeçalho
  com formato/tamanho, endereçamento físico, leitura por tamanho
  explícito), além de encode/decode de DTC no formato SAE J2012.
- `ecu_sim.py`: `SimulatedECU`, um módulo fake que responde ao 5-baud
  init e aos serviços 0x1A (ECU ID), 0x18 (Read DTC), 0x14 (Clear DTC) e
  0x21 (Measuring Blocks — RPM e temperatura do motor).
- `protocol.py`: 5-baud init (ISO 9141-2), detecção de protocolo a
  partir dos KeyBytes, e `send_and_receive` — que trata o eco half-duplex
  de forma robusta (drena e valida o eco antes de interpretar a resposta
  real, levantando `EchoMismatchError` em caso de divergência).
- `services.py`: `read_ecu_id`, `read_dtcs`, `clear_dtcs`,
  `read_measuring_block` — a camada que a GUI (Fase 3) vai chamar.

## Por que um transporte simulado

O cabo físico ainda não chegou. Para não travar o desenvolvimento,
`SimulatedTransport` + `SimulatedECU` reproduzem o comportamento de uma
ECU respondendo ao 5-baud init e aos serviços de diagnóstico, permitindo
testar toda a lógica de framing, timing e tratamento de eco sem
hardware. Quando o cabo chegar, a troca é só de configuração: usar
`RealSerialTransport(port="COM3")` no lugar de `SimulatedTransport(...)`
— nenhuma linha de `protocol.py` ou `services.py` muda.

## Detecção de protocolo (KW82 vs KWP2000)

A regra atual (`protocol.detect_protocol`) é um placeholder: KeyBytes
iguais → KW82, KeyBytes diferentes → KWP2000. Isso ainda não foi
validado contra os módulos reais do Astra G — quando tivermos capturas
reais (com o cabo em mãos), essa regra deve ser revisada.

## Como rodar os testes automatizados

```bash
pip install -r requirements.txt
pytest -v
```

Todos os testes rodam contra `SimulatedTransport`, sem precisar do cabo.

## Como rodar a CLI manualmente

Modo simulado (sem cabo):

```bash
python main.py --sim --module motor
python main.py --sim --module alarme
python main.py --sim --module imobilizador
```

Modo real (quando o cabo estiver conectado, chave seletora na posição
correta):

```bash
python main.py --port COM3 --module motor
```

## Próximos passos

- Fase 2: Security Access (Seed/Key) e rotinas de pareamento de
  telecomando/chave no módulo de alarme.
- Fase 3: GUI em CustomTkinter/Tkinter com sniffer/logger em tempo real.
```

- [ ] **Step 6: Rodar a suíte completa novamente**

Run: `pytest -v`
Expected: PASS (todos os testes das Tasks 1-7, inalterados)

- [ ] **Step 7: Commit**

```bash
git add main.py docs/fase1-core-protocolo.md
git commit -m "feat: CLI de diagnostico, documentacao da fase 1 e remocao do script antigo"
```

---

### Task 9: Dockerfile + docker-compose para dev/testes

**Files:**
- Create: `docker/Dockerfile`
- Create: `docker-compose.yml`
- Modify: `docs/fase1-core-protocolo.md`

**Interfaces:**
- Consumes: `requirements.txt` (Task 1), `main.py` (Task 8), suíte `pytest` (Tasks 1-7).
- Produces: imagem Docker `astra` capaz de rodar `pytest -v` e `python main.py --sim ...` sem instalar nada localmente. Não cobre o modo `--port` (hardware real) — isso continua exigindo execução fora do container (ver nota na documentação).

- [ ] **Step 1: Criar `docker/Dockerfile`**

```dockerfile
FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD ["pytest", "-v"]
```

- [ ] **Step 2: Criar `docker-compose.yml`**

```yaml
services:
  astra:
    build:
      context: .
      dockerfile: docker/Dockerfile
    volumes:
      - .:/app
    working_dir: /app
```

- [ ] **Step 3: Rodar a suíte de testes dentro do container**

Run: `docker compose run --rm astra pytest -v`
Expected: PASS (todos os testes das Tasks 1-7, mesmos resultados que rodando localmente)

- [ ] **Step 4: Rodar a CLI em modo simulado dentro do container**

Run: `docker compose run --rm astra python main.py --sim --module motor`
Expected: mesma saída do Step 3 da Task 8 (protocolo KWP2000 detectado, `ASTRA-SIM-ECU`, 1 DTC `P0300`)

- [ ] **Step 5: Documentar o uso do Docker em `docs/fase1-core-protocolo.md`**

Adicionar a seguinte seção, logo antes de "## Próximos passos":

```markdown
## Rodando via Docker (opcional)

Para não precisar instalar Python/pyserial localmente, o modo `--sim` e
os testes automatizados também rodam em um container:

```bash
docker compose build
docker compose run --rm astra pytest -v
docker compose run --rm astra python main.py --sim --module motor
```

**Isso não cobre o modo com o cabo real (`--port COM3`).** Passar uma
porta serial USB para dentro de um container no Windows exige passos
extras (ex.: `usbipd` + WSL2) que não valem a pena enquanto estamos sem
o cabo. Quando o cabo chegar, rode `main.py --port COM3 ...` direto no
host, fora do Docker.
```

- [ ] **Step 6: Commit**

```bash
git add docker/Dockerfile docker-compose.yml docs/fase1-core-protocolo.md
git commit -m "feat: dockerfile e docker-compose para rodar testes e CLI simulada"
```
