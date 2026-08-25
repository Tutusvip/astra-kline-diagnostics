from gui.reference import REFERENCE_TEXT, open_reference_window


def test_reference_text_covers_pin_mapping():
    assert "Pino 7" in REFERENCE_TEXT
    assert "Pino 8" in REFERENCE_TEXT
    assert "Pino 12" in REFERENCE_TEXT


def test_reference_text_covers_services_used():
    for service in ["0x1A", "0x18", "0x14", "0x21", "0x27", "0x31"]:
        assert service in REFERENCE_TEXT


def test_reference_text_covers_negative_response_codes():
    for code in ["0x11", "0x31", "0x33", "0x35", "0x36"]:
        assert code in REFERENCE_TEXT


def test_reference_text_covers_dtc_format_example():
    assert "P0300" in REFERENCE_TEXT


def test_reference_text_warns_about_placeholders():
    assert "PLACEHOLDER" in REFERENCE_TEXT.upper()


def test_open_reference_window_shows_text_in_toplevel(app):
    window = open_reference_window(app)
    try:
        window.update()
        content = window.textbox.get("1.0", "end")
        assert "Pino 8" in content
        assert "0x27" in content
    finally:
        window.destroy()
