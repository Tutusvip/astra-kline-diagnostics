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


def test_kwp2000_parse_handles_addressed_frame_from_real_ecu_capture():
    # Captura real do motor do Astra G (04/09/2026): frame COM enderecamento
    # fisico (bit 0x80 do FMT setado -> TGT+SRC presentes).
    codec = KWP2000Frame(target_address=0x11)
    raw = bytes([0x83, 0x00, 0x11, 0x7F, 0xF0, 0x10, 0x13])
    parsed = codec.parse(raw)
    assert parsed.payload == bytes([0x7F, 0xF0, 0x10])
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x10


def test_kwp2000_parse_handles_second_addressed_frame_from_real_ecu_capture():
    codec = KWP2000Frame(target_address=0x11)
    raw = bytes([0x83, 0x00, 0x11, 0x7F, 0x82, 0x10, 0xA5])
    parsed = codec.parse(raw)
    assert parsed.payload == bytes([0x7F, 0x82, 0x10])
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x10


def test_kwp2000_parse_handles_unaddressed_frame_from_real_ecu_capture():
    # Mesma captura: um frame SEM enderecamento (bit 0x80 do FMT zerado --
    # sem TGT/SRC, so FMT+dados+checksum). O parser antigo assumia sempre
    # 2 bytes de endereco e quebrava nesse caso.
    codec = KWP2000Frame(target_address=0x11)
    raw = bytes([0x03, 0x7F, 0xFF, 0x10, 0x91])
    parsed = codec.parse(raw)
    assert parsed.payload == bytes([0x7F, 0xFF, 0x10])
    assert parsed.is_negative is True
    assert parsed.negative_code == 0x10


def test_kwp2000_build_without_addressing():
    codec = KWP2000Frame(target_address=0x11, use_addressing=False)
    frame = codec.build(bytes([0x7F, 0xFF, 0x10]))
    assert frame == bytes([0x03, 0x7F, 0xFF, 0x10, 0x91])


class _BufferTransport:
    """Fake transport minimo: devolve bytes de um buffer preset, tamanho por
    tamanho, para testar read_response() sem hardware nem SimulatedECU."""

    def __init__(self, data: bytes):
        self._buffer = bytearray(data)

    def read(self, size: int, timeout: float | None = None) -> bytes:
        chunk = bytes(self._buffer[:size])
        del self._buffer[:size]
        return chunk


def test_kwp2000_read_response_reads_correct_length_for_addressed_frame():
    # Bytes extras depois do frame provam que read_response para no lugar
    # certo (nao um "sobrou o que sobrou" por o buffer ter acabado).
    codec = KWP2000Frame(target_address=0x11)
    raw = bytes([0x83, 0x00, 0x11, 0x7F, 0xF0, 0x10, 0x13])
    trailer = bytes([0xAA, 0xBB])
    transport = _BufferTransport(raw + trailer)
    result = codec.read_response(transport, timeout=1.0)
    assert result == raw


def test_kwp2000_read_response_reads_correct_length_for_unaddressed_frame():
    codec = KWP2000Frame(target_address=0x11)
    raw = bytes([0x03, 0x7F, 0xFF, 0x10, 0x91])
    trailer = bytes([0xAA, 0xBB])
    transport = _BufferTransport(raw + trailer)
    result = codec.read_response(transport, timeout=1.0)
    assert result == raw


def test_decode_dtc_p0300():
    assert decode_dtc(0x03, 0x00) == "P0300"


def test_encode_dtc_is_inverse_of_decode():
    b1, b2 = encode_dtc("P0300")
    assert (b1, b2) == (0x03, 0x00)
    assert decode_dtc(b1, b2) == "P0300"
