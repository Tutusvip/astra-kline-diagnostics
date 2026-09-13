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


# Primeiras entradas reais do catalogo, pesquisadas e cruzadas entre fontes
# de pecas originais (nao inventadas) -- ver commit para as fontes. Ambas
# especificas do motor 1.6 16V (X16XEL) do Astra G; outras motorizacoes
# (1.8/2.0) usam codigos diferentes, por isso a ressalva no `notes`.
_ASTRA_G_SAMPLE_PARTS = [
    {
        "name": "Vela de ignicao",
        "part_code": "95519058",
        "size_description": "16mm",
        "category": "motor",
        "notes": "Especifico do motor 1.6 16V (X16XEL). Equivalentes: Bosch 0 242 235 666, NGK 7956.",
        "tool": {
            "name": "Chave de vela 16mm",
            "size_description": "16mm",
            "tool_type": "soquete profundo hexagonal",
        },
    },
    {
        "name": "Filtro de oleo",
        "part_code": "55594651",
        "size_description": None,
        "category": "motor",
        "notes": "Codigo OEM GM/Opel para o Astra G.",
        "tool": {
            "name": "Chave de filtro de oleo",
            "size_description": None,
            "tool_type": "cinta/garra",
        },
    },
]


def _get_or_create(cur, table: str, lookup: dict, extra_fields: dict) -> int:
    """
    Busca uma linha por `lookup` (colunas que identificam o registro de
    forma unica na pratica, mesmo sem constraint UNIQUE no banco) e a
    cria com `lookup | extra_fields` se nao existir. Usado para manter
    `seed_sample_parts` idempotente sem exigir constraints novas no
    schema ja aprovado na Task 2.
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


def seed_sample_parts(conn) -> None:
    """
    Popula um primeiro conjunto de pecas/ferramentas reais (pesquisadas,
    nao inventadas) para o astra_g, para validar o fluxo completo
    peca->ferramenta antes de catalogar o restante do veiculo. Idempotente:
    rodar mais de uma vez nao duplica peca, ferramenta nem vinculo.
    """
    with conn.cursor() as cur:
        cur.execute("SELECT id FROM vehicles WHERE slug = %s", ("astra_g",))
        vehicle_id = cur.fetchone()[0]

        for entry in _ASTRA_G_SAMPLE_PARTS:
            part_id = _get_or_create(
                cur,
                "parts",
                lookup={"vehicle_id": vehicle_id, "part_code": entry["part_code"]},
                extra_fields={
                    "name": entry["name"],
                    "size_description": entry["size_description"],
                    "category": entry["category"],
                    "notes": entry["notes"],
                },
            )

            tool = entry["tool"]
            tool_id = _get_or_create(
                cur,
                "tools",
                lookup={"name": tool["name"]},
                extra_fields={
                    "size_description": tool["size_description"],
                    "tool_type": tool["tool_type"],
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
