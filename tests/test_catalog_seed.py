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
