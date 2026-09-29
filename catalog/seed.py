"""
Popula a tabela `vehicles` a partir dos perfis ja conhecidos em
astra_kline/vehicles.py, para que o catalogo comece alinhado com os
veiculos que o scanner ja sabe diagnosticar. Idempotente: rodar mais de
uma vez nao cria duplicata (ON CONFLICT DO NOTHING na chave unica `slug`).
"""
from astra_kline.vehicles import VEHICLE_PROFILES


def seed_vehicles(conn) -> None:
    with conn.cursor() as cur:
        for profile in VEHICLE_PROFILES.values():
            cur.execute(
                """
                INSERT INTO vehicles (slug, display_name)
                VALUES (%s, %s)
                ON CONFLICT (slug) DO NOTHING
                """,
                (profile.name, profile.display_name),
            )
    conn.commit()


# Ferramentas reutilizadas por mais de uma peca (definidas uma unica vez,
# referenciadas por nome abaixo) -- exatamente o cenario de "uma chave
# serve varias pecas" que motivou a tabela de ligacao part_tools em vez de
# um FK direto entre parts e tools.
_TOOL_TORQUE_WRENCH = {
    "name": "Torquimetro",
    "size_description": None,
    "tool_type": "estalo, encaixe 3/8 ou 1/2",
    "avg_price_brl": 450.00,  # faixa Gedore/Tramontina profissional: R$400-600
}
_TOOL_SOCKET_SET = {
    "name": "Jogo de soquetes",
    "size_description": None,
    "tool_type": "jogo, encaixe 1/2, aco cromo-vanadio",
    "avg_price_brl": 180.00,  # faixa Tramontina/Gedore: R$74-280
}
_TOOL_COOLANT_TESTER = {
    "name": "Kit teste de arrefecimento (tampa/vazamento)",
    "size_description": None,
    "tool_type": "bomba pressurizadora + adaptadores",
    "avg_price_brl": 600.00,  # faixa Kitest/Vonder: R$499-850
}

# Precos e codigos pesquisados e cruzados entre fontes de pecas/ferramentas
# reais (Mercado Livre, Loja do Mecanico, lojas de pecas GM) em 13/09/2026
# -- nao inventados, ver commit para as fontes. Vela e filtro sao
# especificos do motor 1.6 16V (X16XEL) do Astra G; correia e pastilha
# valem para 1.8/2.0 8V tambem (ver `notes` de cada peca).
_ASTRA_G_SAMPLE_PARTS = [
    {
        "name": "Vela de ignicao",
        "part_code": "95519058",
        "size_description": "16mm",
        "category": "motor",
        "notes": "Especifico do motor 1.6 16V (X16XEL). Equivalentes: Bosch 0 242 235 666, NGK 7956.",
        "avg_price_brl": 19.00,
        "tools": [
            {
                "name": "Chave de vela 16mm",
                "size_description": "16mm",
                "tool_type": "soquete profundo hexagonal",
                "avg_price_brl": 33.90,
            },
        ],
    },
    {
        "name": "Filtro de oleo",
        "part_code": "55594651",
        "size_description": None,
        "category": "motor",
        "notes": "Codigo OEM GM/Opel para o Astra G.",
        "avg_price_brl": 17.00,
        "tools": [
            {
                "name": "Chave de filtro de oleo",
                "size_description": None,
                "tool_type": "cinta/garra",
                "avg_price_brl": 209.99,
            },
        ],
    },
    {
        "name": "Filtro de ar",
        "part_code": "Tecfil ARL8840",
        "size_description": None,
        "category": "motor",
        "notes": "Equivalente Wega FAP7007. Serve Astra/Vectra/Zafira.",
        "avg_price_brl": 100.00,  # faixa encontrada: R$45-250
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Correia do alternador (poli-V)",
        "part_code": "6PK1790",
        "size_description": None,
        "category": "motor",
        "notes": "Com ar-condicionado e sem direcao hidraulica assistida eletricamente. Marcas comuns: Continental, ContiTech, Dayco, Gates.",
        "avg_price_brl": 70.00,  # faixa encontrada: R$40,90-288,71, comum ~R$70-79
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Kit de embreagem completo (com atuador)",
        "part_code": "LUK 621 3066 09",
        "size_description": None,
        "category": "motor",
        "notes": "Astra/Vectra/Zafira 2.0 8V 2008-2011. Preco varia de R$210 a R$1198 dependendo da marca/versao.",
        "avg_price_brl": 650.00,  # baseado em 2 anuncios reais: R$638 e R$676,69
        "tools": [_TOOL_SOCKET_SET, _TOOL_TORQUE_WRENCH],
    },
    {
        "name": "Correia dentada (kit com tensor)",
        "part_code": "93353848+90570371",
        "size_description": None,
        "category": "motor",
        "notes": "Kit GM original (tensor 93353848 + correia 90570371) para 1.8/2.0 8V. Troca recomendada entre 40.000-60.000km.",
        "avg_price_brl": 250.00,  # faixa encontrada: R$215-325
        "tools": [_TOOL_TORQUE_WRENCH, _TOOL_SOCKET_SET],
    },
    {
        "name": "Pastilha de freio dianteira (jogo)",
        "part_code": None,
        "size_description": None,
        "category": "freios",
        "notes": "Preco varia bastante por marca (TRW, Bosch, ACDelco, Frasle); valor abaixo e a media entre elas.",
        "avg_price_brl": 120.00,  # faixa encontrada: R$41-249
        "tools": [_TOOL_TORQUE_WRENCH, _TOOL_SOCKET_SET],
    },
    {
        "name": "Disco de freio dianteiro (par)",
        "part_code": "19349217",
        "size_description": "256mm ventilado",
        "category": "freios",
        "notes": "ACDelco, par ventilado 256mm, para Astra 1999-2011. Tambem existe versao 280mm (ex.: Hipper HF25E 93339127) para outras versoes.",
        "avg_price_brl": 180.00,  # faixa encontrada: R$109-216
        "tools": [_TOOL_TORQUE_WRENCH, _TOOL_SOCKET_SET],
    },
    {
        "name": "Amortecedor dianteiro (unidade)",
        "part_code": "93300947",
        "size_description": None,
        "category": "suspensao",
        "notes": "Codigo GM (lado esquerdo, Astra 2002-2011). Aftermarket comum: Monroe GP32277/SP040. Preco varia bastante por marca (original vs Monroe/Cofap/KYB).",
        "avg_price_brl": 350.00,
        "tools": [
            {
                "name": "Compressor de mola",
                "size_description": None,
                "tool_type": "encolhedor de molas, par de garras",
                "avg_price_brl": 240.00,
            },
            _TOOL_SOCKET_SET,
        ],
    },
    {
        "name": "Terminal de direcao",
        "part_code": None,
        "size_description": None,
        "category": "suspensao",
        "notes": "Serve lado direito e esquerdo (Astra/Zafira/Vectra). Preco varia bastante por marca/qualidade (original, paralelo, recondicionado).",
        "avg_price_brl": 180.00,  # faixa encontrada: R$50-350
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Bieleta da barra estabilizadora",
        "part_code": None,
        "size_description": None,
        "category": "suspensao",
        "notes": "Preco varia por marca.",
        "avg_price_brl": 85.00,
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Bateria automotiva 60Ah",
        "part_code": None,
        "size_description": "60Ah",
        "category": "eletrica",
        "notes": "Marcas comuns: Moura, Heliar, Bosch. Preco costuma incluir sistema de troca (entrega da usada).",
        "avg_price_brl": 500.00,  # faixa encontrada: R$450-650
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Alternador 120A",
        "part_code": "93322958",
        "size_description": "120A",
        "category": "eletrica",
        "notes": "GM original, Astra 2.0 1999-2005. Tambem existe versao Bosch (codigos 0124515082/0124515186/0124515112/0124515109) para outras versoes/anos.",
        "avg_price_brl": 450.00,  # baseado em anuncio real de R$484,98 (usado/recondicionado)
        "tools": [
            {
                "name": "Multimetro/alicate amperimetro",
                "size_description": None,
                "tool_type": "medicao eletrica",
                "avg_price_brl": 150.00,
            },
            _TOOL_SOCKET_SET,
        ],
    },
    {
        "name": "Motor de partida",
        "part_code": None,
        "size_description": None,
        "category": "eletrica",
        "notes": "Preco de referencia encontrado para motor de partida generico compativel com Astra/Blazer/Monza/Vectra.",
        "avg_price_brl": 181.90,
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Radiador",
        "part_code": "Visconde RV-12575",
        "size_description": None,
        "category": "arrefecimento",
        "notes": "Serve Astra e Zafira 1999-2010. Tambem existe versao Valeo (~R$340) e outras marcas (Behr, Delphi, Mahle).",
        "avg_price_brl": 450.00,  # faixa encontrada: R$340-579
        "tools": [_TOOL_COOLANT_TESTER],
    },
    {
        "name": "Valvula termostatica",
        "part_code": None,
        "size_description": None,
        "category": "arrefecimento",
        "notes": "Especifico do motor 2.0. Preco varia por marca.",
        "avg_price_brl": 70.00,  # faixa encontrada: R$57-405 (405 provavelmente inclui carcaca)
        "tools": [_TOOL_SOCKET_SET, _TOOL_COOLANT_TESTER],
    },
    {
        "name": "Bomba d'agua",
        "part_code": None,
        "size_description": None,
        "category": "arrefecimento",
        "notes": "Serve Astra/Vectra/Zafira/Blazer/Omega/S10 2.0/2.2 8V (ex.: Schadek 20036).",
        "avg_price_brl": 112.99,
        "tools": [_TOOL_SOCKET_SET, _TOOL_COOLANT_TESTER],
    },
    {
        "name": "Oleo de cambio manual 75W85",
        "part_code": None,
        "size_description": "1 litro",
        "category": "cambio",
        "notes": "Marcas comuns: AcDelco, Motul. Astra usa cerca de 2 litros no total.",
        "avg_price_brl": 140.00,  # faixa encontrada: R$139,99-150
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Coxim do motor (lado direito)",
        "part_code": None,
        "size_description": None,
        "category": "motor",
        "notes": "Serve Astra 1.8/2.0 1999-2011, tambem Vectra/Zafira. Preco varia de R$137 a R$900 dependendo da marca/modelo.",
        "avg_price_brl": 170.00,
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Catalisador",
        "part_code": "Tuper 16605 (CTGMN042T)",
        "size_description": None,
        "category": "escapamento",
        "notes": "Astra 2.0 8V/16V 1998-2008. Preco varia bastante por marca/loja (encontrado entre R$708 e R$1380).",
        "avg_price_brl": 900.00,
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Compressor do ar condicionado",
        "part_code": None,
        "size_description": None,
        "category": "ar_condicionado",
        "notes": "Astra 1.8/2.0/2.4, tambem serve Vectra. Preco encontrado e de unidades recondicionadas/usadas; original novo pode ser mais caro.",
        "avg_price_brl": 1550.00,  # faixa encontrada: R$1495-1683
        "tools": [
            {
                "name": "Kit recarga de gas R134a (com manifold)",
                "size_description": None,
                "tool_type": "manifold + mangueiras + gas",
                "avg_price_brl": 200.00,  # faixa encontrada: R$190,95-319,90
            },
        ],
    },
    {
        "name": "Filtro de cabine (ar condicionado)",
        "part_code": "Tecfil ACP001",
        "size_description": None,
        "category": "ar_condicionado",
        "notes": "Astra 1999-2011. Nao exige ferramenta (acesso pelo porta-luvas). Preco encontrado (~R$230) pode incluir instalacao.",
        "avg_price_brl": 230.00,
        "tools": [],
    },
    {
        "name": "Palheta do limpador de para-brisa (par)",
        "part_code": None,
        "size_description": None,
        "category": "carroceria",
        "notes": "Marcas comuns: Bosch, Dyna, Vetor. Troca manual, sem ferramenta.",
        "avg_price_brl": 50.00,  # faixa encontrada: R$22,73-78,99
        "tools": [],
    },
    {
        "name": "Lampada de farol H7",
        "part_code": None,
        "size_description": "H7",
        "category": "carroceria",
        "notes": "Marcas comuns: Philips, Osram. Preco varia bastante por linha (padrao, Blue Vision, Crystal Vision). Troca manual, sem ferramenta.",
        "avg_price_brl": 40.00,  # faixa encontrada: R$30-79 (padrao/Blue Vision)
        "tools": [],
    },
    {
        "name": "Fluido de freio DOT4",
        "part_code": None,
        "size_description": "500ml",
        "category": "freios",
        "notes": "Preco varia por marca (ATE, ACDelco etc.); valor abaixo e a media entre elas.",
        "avg_price_brl": 30.00,  # faixa encontrada: R$15,50-59
        "tools": [
            {
                "name": "Sangrador de freio manual",
                "size_description": None,
                "tool_type": "bomba manual a vacuo",
                "avg_price_brl": 150.00,  # faixa encontrada: R$19-520, muito ampla; ~150 e um modelo manual decente
            },
        ],
    },
]


def _get_or_create(cur, table: str, lookup: dict, extra_fields: dict) -> int:
    """
    Busca uma linha por `lookup` (colunas que identificam o registro de
    forma unica na pratica, mesmo sem constraint UNIQUE no banco) e a
    cria com `lookup | extra_fields` se nao existir. Usado para manter
    `seed_sample_parts` idempotente sem exigir constraints novas no
    schema ja aprovado na Task 2.

    `lookup` nunca deve conter um valor None: `coluna = NULL` nunca da
    match em SQL (NULL = NULL e NULL, nao TRUE), o que quebraria a
    idempotencia -- por isso pecas sem `part_code` (ex.: pastilha de
    freio) sao identificadas por nome, nao por codigo.
    """
    where = " AND ".join(f"{col} = %s" for col in lookup)
    cur.execute(f"SELECT id FROM {table} WHERE {where}", tuple(lookup.values()))
    row = cur.fetchone()
    if row is not None:
        return row[0]

    fields = {**lookup, **extra_fields}
    columns = ", ".join(fields)
    placeholders = ", ".join(["%s"] * len(fields))
    cur.execute(
        f"INSERT INTO {table} ({columns}) VALUES ({placeholders}) RETURNING id",
        tuple(fields.values()),
    )
    return cur.fetchone()[0]


def _seed_parts_for_vehicle(conn, vehicle_slug: str, parts_data: list[dict]) -> None:
    """
    Popula peças/ferramentas de `parts_data` para o veículo `vehicle_slug`
    (já precisa existir em `vehicles`, ver `seed_vehicles`). Compartilhada
    por todos os `seed_*_parts` de veículo específico -- a mesma lógica de
    idempotência (`_get_or_create`) vale pra qualquer veículo, só muda a
    lista de peças.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM vehicles WHERE slug = %s", (vehicle_slug,))
        vehicle_id = cur.fetchone()[0]

        for entry in parts_data:
            part_id = _get_or_create(
                cur,
                "parts",
                lookup={"vehicle_id": vehicle_id, "name": entry["name"]},
                extra_fields={
                    "part_code": entry["part_code"],
                    "size_description": entry["size_description"],
                    "category": entry["category"],
                    "notes": entry["notes"],
                    "avg_price_brl": entry["avg_price_brl"],
                },
            )

            for tool in entry["tools"]:
                tool_id = _get_or_create(
                    cur,
                    "tools",
                    lookup={"name": tool["name"]},
                    extra_fields={
                        "size_description": tool["size_description"],
                        "tool_type": tool["tool_type"],
                        "avg_price_brl": tool["avg_price_brl"],
                    },
                )

                cur.execute(
                    "SELECT 1 FROM part_tools WHERE part_id = %s AND tool_id = %s",
                    (part_id, tool_id),
                )
                if cur.fetchone() is None:
                    cur.execute(
                        "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
                        (part_id, tool_id),
                    )
    conn.commit()


def seed_sample_parts(conn) -> None:
    """Popula as peças/ferramentas reais pesquisadas para o astra_g."""
    _seed_parts_for_vehicle(conn, "astra_g", _ASTRA_G_SAMPLE_PARTS)


# Precos e codigos pesquisados em fontes brasileiras (Mercado Livre, Loja do
# Mecanico, lojas de pecas GM) em 29/09/2026 -- nao inventados, nao
# reaproveitados do Astra G (mesmo quando a peca e conceitualmente parecida,
# o codigo/preco real do Corsa C e diferente e foi pesquisado a parte).
_CORSA_C_SAMPLE_PARTS = [
    {
        "name": "Filtro de oleo",
        "part_code": None,
        "size_description": None,
        "category": "motor",
        "notes": "Serve Corsa/Celta/Prisma/Agile 1.0/1.4 8V 2000-2016. Marcas comuns: Wega, Fram, Mahle, Tecfil.",
        "avg_price_brl": 20.00,  # faixa encontrada: R$14-30,40
        "tools": [
            {
                "name": "Chave de filtro de oleo",
                "size_description": None,
                "tool_type": "cinta/garra",
                "avg_price_brl": 209.99,
            },
        ],
    },
    {
        "name": "Jogo de velas de ignicao (4un)",
        "part_code": "NGK BPR6EYD",
        "size_description": None,
        "category": "motor",
        "notes": "Corsa/Celta 1.0/1.4/1.8 8V. Vendido como jogo de 4 velas, nao unidade.",
        "avg_price_brl": 72.00,  # anuncio real: R$71,99 (jogo)
        "tools": [_TOOL_SOCKET_SET],
    },
    {
        "name": "Kit correia dentada + tensor",
        "part_code": None,
        "size_description": None,
        "category": "motor",
        "notes": "Corsa 1.0/1.4/1.6 8V. Preco varia bastante por marca (Gates, Dayco, Zen, original GM).",
        "avg_price_brl": 150.00,  # faixa encontrada: R$98,88-245,58
        "tools": [_TOOL_TORQUE_WRENCH, _TOOL_SOCKET_SET],
    },
    {
        "name": "Pastilha de freio dianteira (jogo)",
        "part_code": None,
        "size_description": None,
        "category": "freios",
        "notes": "Corsa 1.0/1.4/1.8 1997-2012. Preco varia por marca (Cobreq, Jurid, TRW, Frasle); alguns modelos tem alarme de desgaste (mais caros).",
        "avg_price_brl": 45.00,  # faixa encontrada: R$34-107 (comum ~R$40-60)
        "tools": [_TOOL_TORQUE_WRENCH, _TOOL_SOCKET_SET],
    },
]


def seed_corsa_c_parts(conn) -> None:
    """Popula as peças/ferramentas reais pesquisadas para o corsa_c."""
    _seed_parts_for_vehicle(conn, "corsa_c", _CORSA_C_SAMPLE_PARTS)
