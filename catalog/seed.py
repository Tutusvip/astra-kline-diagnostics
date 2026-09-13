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
