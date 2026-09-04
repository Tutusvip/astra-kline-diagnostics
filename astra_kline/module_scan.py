"""
Escaneia varios modulos em sequencia (motor, alarme, imobilizador, ...),
conectando e lendo identificacao + DTCs de cada um. Inspirado no recurso
"Auto-Scan" de ferramentas como VCDS e FORScan, que varrem todos os modulos
de uma vez em vez de exigir selecionar um por vez.
"""

from dataclasses import dataclass
from typing import Callable

from astra_kline import protocol, services
from astra_kline.protocol import ProtocolKind
from astra_kline.transport import ITransport


@dataclass
class ModuleScanResult:
    module: str
    target_address: int
    success: bool
    protocol_kind: str | None = None
    ecu_id: str | None = None
    dtc_count: int | None = None
    error: str | None = None


def scan_modules(
    build_transport: Callable[[int], ITransport],
    module_addresses: dict[str, int],
    init_method: str = "slow",
) -> list[ModuleScanResult]:
    """
    Para cada modulo em `module_addresses`, abre um transporte novo (via
    `build_transport(target_address)`), conecta, le ECU ID e DTCs, e fecha
    o transporte antes de passar para o proximo -- cada modulo e uma sessao
    independente, do jeito que se faz na Linha K de verdade (nao da para
    manter duas sessoes de diagnostico abertas ao mesmo tempo no mesmo fio).

    `init_method` e `"slow"` (5-baud init, ISO 9141-2, padrao) ou `"fast"`
    (Fast Init, ISO 14230-4 -- confirmado em campo para o motor do Astra G
    em 04/09/2026, mas so vale para KWP2000, nao existe Fast Init em KW82).
    """
    results = []
    for module, target_address in module_addresses.items():
        transport = build_transport(target_address)
        transport.open()
        try:
            if init_method == "fast":
                codec, info = protocol.fast_init(transport, target_address)
            else:
                info = protocol.slow_5baud_init(transport, target_address)
                codec = protocol.make_codec(info, target_address)
            if info.kind is ProtocolKind.KWP2000:
                protocol.start_diagnostic_session(transport, codec)
            ecu_id = services.read_ecu_id(transport, codec)
            dtcs = services.read_dtcs(transport, codec)
            results.append(
                ModuleScanResult(
                    module=module,
                    target_address=target_address,
                    success=True,
                    protocol_kind=info.kind.value,
                    ecu_id=ecu_id,
                    dtc_count=len(dtcs),
                )
            )
        except Exception as err:
            results.append(
                ModuleScanResult(
                    module=module,
                    target_address=target_address,
                    success=False,
                    error=str(err),
                )
            )
        finally:
            transport.close()
    return results
