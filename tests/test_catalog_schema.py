import pytest


def test_apply_schema_creates_four_tables(clean_catalog_schema):
    with clean_catalog_schema.cursor() as cur:
        cur.execute(
            "SELECT table_name FROM information_schema.tables "
            "WHERE table_schema = 'public'"
        )
        tables = {row[0] for row in cur.fetchall()}
    assert {"vehicles", "parts", "tools", "part_tools"} <= tables


def test_can_insert_vehicle_part_tool_and_link(clean_catalog_schema):
    conn = clean_catalog_schema
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO vehicles (slug, display_name) VALUES (%s, %s) RETURNING id",
            ("astra_g", "Chevrolet/Opel Astra G (2001)"),
        )
        vehicle_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO parts (vehicle_id, name, part_code, weight_kg, size_description, category) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (vehicle_id, "Vela de ignicao", "12345-VELA", 0.05, "14mm", "motor"),
        )
        part_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO tools (name, tool_code, size_description, tool_type) "
            "VALUES (%s, %s, %s, %s) RETURNING id",
            ("Chave de vela", "TOOL-14MM", "14mm", "chave de soquete"),
        )
        tool_id = cur.fetchone()[0]

        cur.execute(
            "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
            (part_id, tool_id),
        )
    conn.commit()

    with conn.cursor() as cur:
        cur.execute(
            "SELECT p.name, t.name FROM part_tools pt "
            "JOIN parts p ON p.id = pt.part_id "
            "JOIN tools t ON t.id = pt.tool_id"
        )
        row = cur.fetchone()

    assert row == ("Vela de ignicao", "Chave de vela")


def test_part_requires_valid_vehicle_id(clean_catalog_schema):
    import psycopg

    conn = clean_catalog_schema
    with pytest.raises(psycopg.errors.ForeignKeyViolation):
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO parts (vehicle_id, name) VALUES (%s, %s)",
                (999999, "Peca orfa"),
            )
    conn.rollback()


def test_part_tools_rejects_duplicate_pair(clean_catalog_schema):
    import psycopg

    conn = clean_catalog_schema
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO vehicles (slug, display_name) VALUES (%s, %s) RETURNING id",
            ("astra_g", "Chevrolet/Opel Astra G (2001)"),
        )
        vehicle_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO parts (vehicle_id, name) VALUES (%s, %s) RETURNING id",
            (vehicle_id, "Peca X"),
        )
        part_id = cur.fetchone()[0]
        cur.execute("INSERT INTO tools (name) VALUES (%s) RETURNING id", ("Ferramenta Y",))
        tool_id = cur.fetchone()[0]
        cur.execute(
            "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
            (part_id, tool_id),
        )
    conn.commit()

    with pytest.raises(psycopg.errors.UniqueViolation):
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO part_tools (part_id, tool_id) VALUES (%s, %s)",
                (part_id, tool_id),
            )
    conn.rollback()
