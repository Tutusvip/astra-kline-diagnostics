"""
Perfis de veiculo: agrupa os valores especificos de cada carro (enderecos de
modulo, algoritmo seed/key sugerido) para que o core (transport/framing/
protocol) continue 100% generico -- ele nao sabe nada sobre nenhum veiculo
especifico, so fala K-Line/KWP2000/KW82.

Hoje so o perfil "astra_g" tem qualquer chance de estar correto (mesmo assim
sem confirmacao real, ver docs/fase1-core-protocolo.md e
docs/fase2-security-access.md). Os demais perfis sao PLACEHOLDERS
estruturais: existem para a arquitetura de "varios veiculos" já funcionar,
mas nao foram pesquisados especificamente -- reaproveitam os enderecos do
Astra G so para nao ficar vazio.
"""

from dataclasses import dataclass


@dataclass
class VehicleProfile:
    name: str
    display_name: str
    module_addresses: dict[str, int]
    default_security_algorithm: str
    notes: str = ""


VEHICLE_PROFILES: dict[str, VehicleProfile] = {
    "astra_g": VehicleProfile(
        name="astra_g",
        display_name="Chevrolet/Opel Astra G (2001)",
        module_addresses={"motor": 0x11, "alarme": 0xD0, "imobilizador": 0x13},
        default_security_algorithm="xor_0xFF",
        notes=(
            "Validado em hardware real em 04/09/2026: modulo do motor responde "
            "no endereco 0x11 via Fast Init (ISO 14230-2). Alarme e imobilizador "
            "aguardam teste com a chave seletora nos pinos 12/13."
        ),
    ),
    "corsa_c": VehicleProfile(
        name="corsa_c",
        display_name="Chevrolet/Opel Corsa C",
        module_addresses={"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11},
        default_security_algorithm="gm_algorithm_b_corsa_c",
        notes=(
            "PLACEHOLDER TOTAL: enderecos de modulo copiados do Astra G, sem "
            "nenhuma pesquisa especifica para o Corsa C -- servem so para a "
            "estrutura de multiplos veiculos existir. O algoritmo padrao aqui "
            "e o mais justificavel dos perfis, ja que foi documentado "
            "especificamente para uma ECU Corsa C/Barina XC tipo E55."
        ),
    ),
    "vectra_b": VehicleProfile(
        name="vectra_b",
        display_name="Chevrolet/Opel Vectra B",
        module_addresses={"motor": 0x01, "alarme": 0xD0, "imobilizador": 0x11},
        default_security_algorithm="xor_0xFF",
        notes=(
            "PLACEHOLDER TOTAL: nenhuma pesquisa especifica feita para o "
            "Vectra B ainda -- so estrutura, reaproveitando os valores do "
            "Astra G."
        ),
    ),
}


def get_profile(name: str) -> VehicleProfile:
    return VEHICLE_PROFILES[name]
