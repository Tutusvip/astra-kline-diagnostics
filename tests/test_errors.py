from astra_kline.errors import (
    EchoMismatchError,
    NegativeResponseError,
    SecurityAccessDeniedError,
    SecurityAccessLockedError,
)


def test_echo_mismatch_error_message_shows_expected_and_received():
    err = EchoMismatchError(expected=bytes([0x01, 0x02]), received=bytes([0x01, 0x03]))
    assert "01 02" in str(err).upper()
    assert "01 03" in str(err).upper()


def test_negative_response_error_message_shows_code():
    err = NegativeResponseError(code=0x11)
    assert "11" in str(err)


def test_security_access_denied_error_message_shows_code():
    err = SecurityAccessDeniedError(code=0x35)
    assert "35" in str(err)


def test_security_access_locked_error_message_shows_code():
    err = SecurityAccessLockedError(code=0x36)
    assert "36" in str(err)
