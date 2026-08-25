from astra_kline.errors import EchoMismatchError, NegativeResponseError


def test_echo_mismatch_error_message_shows_expected_and_received():
    err = EchoMismatchError(expected=bytes([0x01, 0x02]), received=bytes([0x01, 0x03]))
    assert "01 02" in str(err).upper()
    assert "01 03" in str(err).upper()


def test_negative_response_error_message_shows_code():
    err = NegativeResponseError(code=0x11)
    assert "11" in str(err)
