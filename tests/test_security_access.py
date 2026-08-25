from astra_kline.security_access import XorSeedKeyAlgorithm


def test_xor_algorithm_computes_key_from_seed():
    algorithm = XorSeedKeyAlgorithm(xor_value=0xFF)
    assert algorithm.compute_key(bytes([0x12, 0x34])) == bytes([0xED, 0xCB])


def test_xor_algorithm_is_its_own_inverse():
    algorithm = XorSeedKeyAlgorithm(xor_value=0xFF)
    seed = bytes([0x00, 0xAA, 0xFF])
    key = algorithm.compute_key(seed)
    assert algorithm.compute_key(key) == seed
