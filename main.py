"""
CLI de diagnóstico da Linha K. Roda tanto contra o cabo real quanto contra
um módulo simulado (--sim), útil enquanto o cabo físico não está
disponível. Suporta múltiplos veículos via --vehicle (ver
astra_kline/vehicles.py) -- hoje só o perfil "astra_g" tem qualquer
pesquisa dedicada, os demais são placeholders estruturais.
"""

import argparse

from astra_kline import protocol, remote_pairing, security_access, services
from astra_kline.ecu_sim import SimulatedECU
from astra_kline.framing import KWP2000Frame
from astra_kline.module_scan import scan_modules
from astra_kline.security_access import available_algorithms
from astra_kline.transport import RealSerialTransport, SimulatedTransport
from astra_kline.vehicles import VEHICLE_PROFILES, get_profile


def build_transport(args, target_address: int):
    if args.sim:
        codec = KWP2000Frame(target_address=target_address)
        ecu = SimulatedECU(codec=codec, kb1=0x6B, kb2=0x8F, target_address=target_address)
        transport = SimulatedTransport(ecu)
    else:
        transport = RealSerialTransport(port=args.port)
    transport.open()
    return transport


def main():
    parser = argparse.ArgumentParser(description="Astra K-Line Diagnostics CLI")
    parser.add_argument("--sim", action="store_true", help="Usa transporte simulado (sem cabo fisico)")
    parser.add_argument("--port", default="COM3", help="Porta serial do cabo (ex: COM3)")
    parser.add_argument(
        "--vehicle", default="astra_g", choices=list(VEHICLE_PROFILES.keys()), help="Perfil de veiculo"
    )
    parser.add_argument("--module", default="motor", help="Modulo do veiculo selecionado (ex: motor, alarme)")
    parser.add_argument(
        "--pair",
        action="store_true",
        help="Executa Security Access + pareamento de nova chave/telecomando (modulo 'alarme')",
    )
    parser.add_argument(
        "--scan-all",
        action="store_true",
        help="Escaneia todos os modulos do veiculo selecionado em sequencia",
    )
    parser.add_argument(
        "--init",
        default="fast",
        choices=["slow", "fast"],
        help=(
            "Metodo de inicializacao: 'fast' (Fast Init, ISO 14230-4 -- confirmado em campo "
            "para o motor do Astra G em 04/09/2026, padrao) ou 'slow' (5-baud init, ISO 9141-2, "
            "necessario para KW82)"
        ),
    )
    args = parser.parse_args()

    profile = get_profile(args.vehicle)
    if args.module not in profile.module_addresses:
        parser.error(
            f"Modulo '{args.module}' nao existe no perfil '{args.vehicle}'. "
            f"Modulos disponiveis: {', '.join(profile.module_addresses)}"
        )

    if args.scan_all:
        def _build(target_address: int):
            return build_transport(args, target_address)

        print(f"[*] Escaneando todos os modulos de '{profile.display_name}' (init={args.init})...")
        for result in scan_modules(_build, profile.module_addresses, init_method=args.init):
            if result.success:
                print(
                    f"[+] {result.module} (0x{result.target_address:02X}): "
                    f"{result.protocol_kind}, ECU ID='{result.ecu_id}', "
                    f"{result.dtc_count} DTC(s)"
                )
            else:
                print(f"[-] {result.module} (0x{result.target_address:02X}): falhou -- {result.error}")
        return

    target_address = profile.module_addresses[args.module]
    transport = build_transport(args, target_address)

    print(f"[*] Veiculo: {profile.display_name}")
    print(f"[*] Conectando ao modulo '{args.module}' (endereco 0x{target_address:02X}, init={args.init})...")
    if args.init == "fast":
        codec, info = protocol.fast_init(transport, target_address=target_address)
    else:
        info = protocol.slow_5baud_init(transport, target_address=target_address)
        codec = protocol.make_codec(info, target_address=target_address)
    print(f"[+] Protocolo detectado: {info.kind.value} (KB1=0x{info.kb1:02X}, KB2=0x{info.kb2:02X})")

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
        algorithm = available_algorithms()[profile.default_security_algorithm]
        print(f"[*] Executando Security Access (algoritmo '{profile.default_security_algorithm}')...")
        try:
            security_access.unlock(transport, codec, algorithm)
            print("[+] Security Access concluido com sucesso.")
            remote_pairing.learn_new_key(transport, codec)
            print("[+] Rotina de pareamento executada com sucesso.")
        except Exception as err:
            print(f"[-] Falha no pareamento: {err}")

    transport.close()


if __name__ == "__main__":
    main()
