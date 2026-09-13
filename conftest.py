# Garante que o pacote astra_kline (na raiz do projeto) seja importável pelos testes,
# independente de onde o pytest for invocado.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

import pytest  # noqa: E402


@pytest.fixture(scope="session")
def app():
    """
    Uma unica janela Tk reutilizada por todos os testes de GUI da sessao. Criar e
    destruir uma janela Tk por teste e instavel (callbacks internos do customtkinter
    agendados via `after` continuam pendentes brevemente apos o destroy e podem
    colidir com a criacao da proxima janela no mesmo processo) -- reaproveitar a
    janela e resetar o estado entre testes evita isso por completo.
    """
    from gui.app import AstraApp

    instance = AstraApp()
    instance.withdraw()
    yield instance
    instance.destroy()


@pytest.fixture(autouse=True)
def _reset_app_state(request):
    if "app" not in request.fixturenames:
        yield
        return
    app_instance = request.getfixturevalue("app")
    app_instance._disconnect()
    for box in (app_instance.output_box, app_instance.traffic_box):
        box.configure(state="normal")
        box.delete("1.0", "end")
        box.configure(state="disabled")
    for row in app_instance.dtc_table.get_children():
        app_instance.dtc_table.delete(row)
    app_instance.vehicle_var.set("astra_g")
    app_instance._on_vehicle_changed()
    app_instance.init_var.set("fast")
    yield


import psycopg


@pytest.fixture(scope="session")
def db_connection():
    from catalog.db import get_connection

    try:
        conn = get_connection()
    except psycopg.OperationalError as err:
        pytest.skip(
            "Postgres nao disponivel -- rode 'docker compose up -d postgres' "
            f"antes de rodar os testes de catalogo: {err}"
        )
    yield conn
    conn.close()


@pytest.fixture
def clean_catalog_schema(db_connection):
    from catalog.apply_schema import apply_schema

    with db_connection.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS part_tools, parts, tools, vehicles CASCADE")
    db_connection.commit()
    apply_schema(db_connection)
    yield db_connection
