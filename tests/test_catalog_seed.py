from decimal import Decimal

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
            SELECT p.name, p.part_code, p.avg_price_brl, t.name, t.size_description
            FROM part_tools pt
            JOIN parts p ON p.id = pt.part_id
            JOIN tools t ON t.id = pt.tool_id
            JOIN vehicles v ON v.id = p.vehicle_id
            WHERE v.slug = 'astra_g'
            ORDER BY p.name, t.name
            """
        )
        rows = cur.fetchall()

    assert rows == [
        ("Alternador 120A", "93322958", Decimal("450.00"), "Jogo de soquetes", None),
        ("Alternador 120A", "93322958", Decimal("450.00"), "Multimetro/alicate amperimetro", None),
        ("Amortecedor dianteiro (unidade)", "93300947", Decimal("350.00"), "Compressor de mola", None),
        ("Amortecedor dianteiro (unidade)", "93300947", Decimal("350.00"), "Jogo de soquetes", None),
        ("Bateria automotiva 60Ah", None, Decimal("500.00"), "Jogo de soquetes", None),
        ("Bieleta da barra estabilizadora", None, Decimal("85.00"), "Jogo de soquetes", None),
        ("Bomba d'agua", None, Decimal("112.99"), "Jogo de soquetes", None),
        ("Bomba d'agua", None, Decimal("112.99"), "Kit teste de arrefecimento (tampa/vazamento)", None),
        ("Catalisador", "Tuper 16605 (CTGMN042T)", Decimal("900.00"), "Jogo de soquetes", None),
        ("Compressor do ar condicionado", None, Decimal("1550.00"), "Kit recarga de gas R134a (com manifold)", None),
        ("Correia dentada (kit com tensor)", "93353848+90570371", Decimal("250.00"), "Jogo de soquetes", None),
        ("Correia dentada (kit com tensor)", "93353848+90570371", Decimal("250.00"), "Torquimetro", None),
        ("Correia do alternador (poli-V)", "6PK1790", Decimal("70.00"), "Jogo de soquetes", None),
        ("Coxim do motor (lado direito)", None, Decimal("170.00"), "Jogo de soquetes", None),
        ("Disco de freio dianteiro (par)", "19349217", Decimal("180.00"), "Jogo de soquetes", None),
        ("Disco de freio dianteiro (par)", "19349217", Decimal("180.00"), "Torquimetro", None),
        ("Filtro de ar", "Tecfil ARL8840", Decimal("100.00"), "Jogo de soquetes", None),
        ("Filtro de oleo", "55594651", Decimal("17.00"), "Chave de filtro de oleo", None),
        ("Fluido de freio DOT4", None, Decimal("30.00"), "Sangrador de freio manual", None),
        ("Kit de embreagem completo (com atuador)", "LUK 621 3066 09", Decimal("650.00"), "Jogo de soquetes", None),
        ("Kit de embreagem completo (com atuador)", "LUK 621 3066 09", Decimal("650.00"), "Torquimetro", None),
        ("Motor de partida", None, Decimal("181.90"), "Jogo de soquetes", None),
        ("Oleo de cambio manual 75W85", None, Decimal("140.00"), "Jogo de soquetes", None),
        ("Pastilha de freio dianteira (jogo)", None, Decimal("120.00"), "Jogo de soquetes", None),
        ("Pastilha de freio dianteira (jogo)", None, Decimal("120.00"), "Torquimetro", None),
        ("Radiador", "Visconde RV-12575", Decimal("450.00"), "Kit teste de arrefecimento (tampa/vazamento)", None),
        ("Terminal de direcao", None, Decimal("180.00"), "Jogo de soquetes", None),
        ("Valvula termostatica", None, Decimal("70.00"), "Jogo de soquetes", None),
        ("Valvula termostatica", None, Decimal("70.00"), "Kit teste de arrefecimento (tampa/vazamento)", None),
        ("Vela de ignicao", "95519058", Decimal("19.00"), "Chave de vela 16mm", "16mm"),
    ]


def test_seed_sample_parts_reuses_shared_tools_across_parts(clean_catalog_schema):
    """
    Torquimetro e Jogo de soquetes servem tanto pra correia dentada quanto
    pra pastilha de freio -- exatamente o cenario de "uma chave serve
    varias pecas" que motivou a tabela de ligacao part_tools em vez de um
    FK direto. Cada ferramenta deve existir uma unica vez em `tools`.
    """
    from catalog.seed import seed_sample_parts, seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM tools WHERE name = 'Torquimetro'")
        torque_wrench_count = cur.fetchone()[0]

        cur.execute(
            """
            SELECT p.name FROM part_tools pt
            JOIN parts p ON p.id = pt.part_id
            JOIN tools t ON t.id = pt.tool_id
            WHERE t.name = 'Torquimetro'
            ORDER BY p.name
            """
        )
        parts_using_torque_wrench = [row[0] for row in cur.fetchall()]

    assert torque_wrench_count == 1
    assert parts_using_torque_wrench == [
        "Correia dentada (kit com tensor)",
        "Disco de freio dianteiro (par)",
        "Kit de embreagem completo (com atuador)",
        "Pastilha de freio dianteira (jogo)",
    ]


def test_seed_sample_parts_socket_set_is_shared_across_many_parts(clean_catalog_schema):
    """
    Jogo de soquetes e a ferramenta mais reaproveitada do catalogo ate
    agora (motor, freios e suspensao todos usam) -- outra confirmacao real
    do cenario "uma ferramenta serve varias pecas".
    """
    from catalog.seed import seed_sample_parts, seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM tools WHERE name = 'Jogo de soquetes'")
        socket_set_count = cur.fetchone()[0]

        cur.execute(
            """
            SELECT COUNT(*) FROM part_tools pt
            JOIN tools t ON t.id = pt.tool_id
            WHERE t.name = 'Jogo de soquetes'
            """
        )
        parts_using_socket_set = cur.fetchone()[0]

    assert socket_set_count == 1
    assert parts_using_socket_set == 17


def test_seed_corsa_c_parts_does_not_touch_astra_g_parts(clean_catalog_schema):
    """
    Cada veiculo tem seu catalogo separado, mesmo quando as duas listas
    de seed rodam no mesmo banco -- confirma a decisao de design de nao
    deduplicar pecas entre veiculos.
    """
    from catalog.seed import seed_corsa_c_parts, seed_sample_parts, seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)  # astra_g
    seed_corsa_c_parts(conn)
    seed_corsa_c_parts(conn)  # roda 2x de proposito, para provar idempotencia

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT p.name, p.avg_price_brl FROM parts p
            JOIN vehicles v ON v.id = p.vehicle_id
            WHERE v.slug = 'corsa_c'
            ORDER BY p.name
            """
        )
        corsa_parts = cur.fetchall()

        cur.execute(
            "SELECT COUNT(*) FROM parts p JOIN vehicles v ON v.id = p.vehicle_id WHERE v.slug = 'astra_g'"
        )
        astra_part_count = cur.fetchone()[0]

    assert corsa_parts == [
        ("Filtro de oleo", Decimal("20.00")),
        ("Jogo de velas de ignicao (4un)", Decimal("72.00")),
        ("Kit correia dentada + tensor", Decimal("150.00")),
        ("Pastilha de freio dianteira (jogo)", Decimal("45.00")),
    ]
    assert astra_part_count == 25  # inalterado pelo seed do corsa_c


def test_seed_sample_parts_allows_a_part_with_no_tools(clean_catalog_schema):
    """
    Filtro de cabine, palheta e lampada de farol nao exigem ferramenta
    nenhuma (trocas manuais) -- confirma que `entry["tools"] = []`
    funciona: a peca e salva normalmente, so nao aparece em nenhum
    vinculo de part_tools.
    """
    from catalog.seed import seed_sample_parts, seed_vehicles

    conn = clean_catalog_schema
    seed_vehicles(conn)
    seed_sample_parts(conn)

    with conn.cursor() as cur:
        cur.execute(
            "SELECT part_code, avg_price_brl FROM parts WHERE name = 'Filtro de cabine (ar condicionado)'"
        )
        row = cur.fetchone()

        cur.execute(
            """
            SELECT COUNT(*) FROM part_tools pt
            JOIN parts p ON p.id = pt.part_id
            WHERE p.name IN (
                'Filtro de cabine (ar condicionado)',
                'Palheta do limpador de para-brisa (par)',
                'Lampada de farol H7'
            )
            """
        )
        tool_link_count = cur.fetchone()[0]

    assert row == ("Tecfil ACP001", Decimal("230.00"))
    assert tool_link_count == 0
