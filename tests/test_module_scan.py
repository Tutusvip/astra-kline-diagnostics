from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.module_scan import scan_modules
from astra_kline.transport import SimulatedTransport


def _build_transport(target_address: int) -> SimulatedTransport:
    codec = KWP2000Frame(target_address=target_address)
    ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
    return SimulatedTransport(ecu)


def test_scan_modules_reports_success_for_each_module():
    module_addresses = {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}

    results = scan_modules(_build_transport, module_addresses)

    assert [r.module for r in results] == ["motor", "alarme", "imobilizador"]
    for result in results:
        assert result.success is True
        assert result.protocol_kind == "KWP2000"
        assert result.ecu_id == "ASTRA-SIM-ECU"
        assert result.dtc_count == 1
        assert result.error is None


def test_scan_modules_supports_fast_init():
    module_addresses = {"motor": 0x11, "alarme": 0xD0}

    results = scan_modules(_build_transport, module_addresses, init_method="fast")

    assert [r.module for r in results] == ["motor", "alarme"]
    for result in results:
        assert result.success is True
        assert result.protocol_kind == "KWP2000"
        assert result.ecu_id == "ASTRA-SIM-ECU"


def test_scan_modules_reports_failure_without_crashing_the_whole_scan():
    def _build_transport_failing_for_alarm(target_address: int):
        if target_address == 0xD0:
            # endereco propositalmente incompativel com os KeyBytes da ECU simulada,
            # para forcar uma falha no handshake e verificar que o scan continua
            codec = KWP2000Frame(target_address=target_address)
            ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=0x99)
            return SimulatedTransport(ecu)
        return _build_transport(target_address)

    module_addresses = {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}

    results = scan_modules(_build_transport_failing_for_alarm, module_addresses)

    assert results[0].success is True
    assert results[1].module == "alarme"
    assert results[1].success is False
    assert results[1].error is not None
    assert results[2].success is True
