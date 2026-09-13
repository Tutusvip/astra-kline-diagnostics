from astra_kline.vehicles import VEHICLE_PROFILES


def test_seed_vehicles_inserts_all_three_and_is_idempotent(clean_catalog_schema):
    from catalog.seed import seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_vehicles(conn)  # roda 2x de proposito, para provar idempotencia

    with conn.cursor() as cur:
        cur.execute("SELECT slug, display_name FROM vehicles ORDER BY slug")
        rows = cur.fetchall()

    expected = sorted(
        (profile.name, profile.display_name) for profile in VEHICLE_PROFILES.values()
    )
    assert rows == expected


def test_seed_sample_parts_links_astra_g_parts_to_their_tools(clean_catalog_schema):
    from catalog.seed import seed_sample_parts, seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)
    seed_sample_parts(conn)  # roda 2x de proposito, para provar idempotencia

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p.name, p.part_code, t.name, t.size_description
            FROM part_tools pt
            JOIN parts p ON p.id = pt.part_id
            JOIN tools t ON t.id = pt.tool_id
            JOIN vehicles v ON v.id = p.vehicle_id
            WHERE v.slug = 'astra_g'
            ORDER BY p.name
            """
        )
        rows = cur.fetchall()

    assert rows == [
        ("Filtro de oleo", "55594651", "Chave de filtro de oleo", None),
        ("Vela de ignicao", "95519058", "Chave de vela 16mm", "16mm"),
    ]
