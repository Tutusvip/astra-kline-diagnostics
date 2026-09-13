def test_apply_schema_creates_four_tables(clean_catalog_schema):
    with clean_catalog_schema.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'"
        )
        tables = {row[0] for row in cur.fetchall()}
    assert {"vehicles", "parts", "tools", "part_tools"} <= tables
