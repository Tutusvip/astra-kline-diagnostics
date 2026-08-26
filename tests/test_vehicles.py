import pytest

from astra_kline.security_access import available_algorithms
from astra_kline.vehicles import VEHICLE_PROFILES, get_profile


def test_astra_g_profile_has_expected_modules():
    profile = get_profile("astra_g")
    assert profile.module_addresses == {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}


def test_get_profile_raises_for_unknown_vehicle():
    with pytest.raises(KeyError):
        get_profile("carro_inexistente")


def test_all_profiles_reference_a_valid_security_algorithm():
    candidates = available_algorithms()
    for profile in VEHICLE_PROFILES.values():
        assert profile.default_security_algorithm in candidates


def test_all_profiles_have_at_least_one_module():
    for profile in VEHICLE_PROFILES.values():
        assert len(profile.module_addresses) > 0


def test_at_least_astra_g_and_two_other_placeholder_profiles_exist():
    assert "astra_g" in VEHICLE_PROFILES
    assert len(VEHICLE_PROFILES) >= 3
