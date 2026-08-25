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
