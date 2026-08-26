from astra_kline.dtc_descriptions import DTC_DESCRIPTIONS, describe_dtc


def test_describe_dtc_returns_known_description():
    assert describe_dtc("P0300") == "Falha de ignicao detectada (multiplos cilindros ou aleatoria)"


def test_describe_dtc_returns_fallback_for_unknown_code():
    assert describe_dtc("P9999") == "Codigo nao catalogado"


def test_all_descriptions_are_non_empty_strings():
    for code, description in DTC_DESCRIPTIONS.items():
        assert isinstance(description, str)
        assert len(description) > 0


def test_has_a_substantial_number_of_common_codes():
    assert len(DTC_DESCRIPTIONS) >= 50


def test_covers_all_four_dtc_categories():
    categories = {code[0] for code in DTC_DESCRIPTIONS}
    assert categories == {"P", "B", "C", "U"}
