"""
CLI de diagnóstico da Linha K do Astra G. Roda tanto contra o cabo real
quanto contra um módulo simulado (--sim), útil enquanto o cabo físico
não está disponível.
"""

import argparse

from astra_kline import protocol, remote_pairing, security_access, services
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.module_scan import scan_modules
from astra_kline.security_access import XorSeedKeyAlgorithm
from astra_kline.transport import RealSerialTransport, SimulatedTransport

MODULE_ADDRESSES = {"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11}


def build_transport(args):
    if args.sim:
        target_address = MODULE_ADDRESSES[args.module]
        codec = KWP2000Frame(target_address=target_address)
        ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
        transport = SimulatedTransport(ecu)
    else:
        transport = RealSerialTransport(port=args.port)
    transport.open()
    return transport


def main():
    parser = argparse.ArgumentParser(description="Astra G K-Line Diagnostics CLI")
    parser.add_argument("--sim", action="store_true", help="Usa transporte simulado (sem cabo fisico)")
    parser.add_argument("--port", default="COM3", help="Porta serial do cabo (ex: COM3)")
    parser.add_argument("--module", default="motor", choices=list(MODULE_ADDRESSES.keys()))
    parser.add_argument(
        "--pair",
        action="store_true",
        help="Executa Security Access + pareamento de nova chave/telecomando (modulo 'alarme')",
    )
    parser.add_argument(
        "--scan-all",
        action="store_true",
        help="Escaneia todos os modulos configurados (motor, alarme, imobilizador) em sequencia",
    )
    args = parser.parse_args()

    if args.scan_all:
        def _build(target_address: int):
            if args.sim:
                codec = KWP2000Frame(target_address=target_address)
                ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
                return SimulatedTransport(ecu)
            return RealSerialTransport(port=args.port)

        print("[*] Escaneando todos os modulos...")
        for result in scan_modules(_build, MODULE_ADDRESSES):
            if result.success:
                print(
                    f"[+] {result.module} (0x{result.target_address:02X}): "
                    f"{result.protocol_kind}, ECU ID='{result.ecu_id}', "
                    f"{result.dtc_count} DTC(s)"
                )
            else:
                print(f"[-] {result.module} (0x{result.target_address:02X}): falhou -- {result.error}")
        return

    target_address = MODULE_ADDRESSES[args.module]
    transport = build_transport(args)

    print(f"[*] Conectando ao modulo '{args.module}' (endereco 0x{target_address:02X})...")
    info = protocol.slow_5baud_init(transport, target_address=target_address)
    print(f"[+] Protocolo detectado: {info.kind.value} (KB1=0x{info.kb1:02X}, KB2=0x{info.kb2:02X})")

    codec = protocol.make_codec(info, target_address=target_address)
    if info.kind is protocol.ProtocolKind.KWP2000:
        protocol.start_diagnostic_session(transport, codec)
        print("[+] Sessao de diagnostico (Service 0x10) iniciada.")

    ecu_id = services.read_ecu_id(transport, codec)
    print(f"[+] Identificacao do modulo: {ecu_id}")

    dtcs = services.read_dtcs(transport, codec)
    if dtcs:
        print(f"[+] {len(dtcs)} DTC(s) encontrado(s):")
        for dtc in dtcs:
            print(f"    - {dtc.code} (status 0x{dtc.status:02X})")
    else:
        print("[+] Nenhum DTC encontrado.")

    if args.pair:
        print("[*] Executando Security Access (algoritmo placeholder, XOR)...")
        try:
            security_access.unlock(transport, codec, XorSeedKeyAlgorithm(0xFF))
            print("[+] Security Access concluido com sucesso.")
            remote_pairing.learn_new_key(transport, codec)
            print("[+] Rotina de pareamento executada com sucesso.")
        except Exception as err:
            print(f"[-] Falha no pareamento: {err}")

    transport.close()


if __name__ == "__main__":
    main()
