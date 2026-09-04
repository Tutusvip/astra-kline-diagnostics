# As fixtures `app` (janela Tk compartilhada) e `_reset_app_state` (reset entre
# testes) vivem em conftest.py, para serem reaproveitadas por outros modulos de
# teste de GUI (ex.: tests/test_reference.py) sem recriar a janela.


def test_changing_vehicle_updates_module_options(app):
    app.vehicle_var.set("astra_g")
    app._on_vehicle_changed()
    assert app.module_menu.cget("values") == ["motor", "alarme", "imobilizador"]
    assert app.module_var.get() == "motor"

    app.vehicle_var.set("corsa_c")
    app._on_vehicle_changed()
    assert app.module_var.get() in app.module_menu.cget("values")


def test_connect_worker_supports_slow_init(app):
    app.sim_var.set(True)
    app.module_var.set("motor")
    app.init_var.set("slow")

    app._connect_worker()
    app.update()
    app._poll_queues()

    assert app.status_label.cget("text") == "Conectado"
    output_text = app.output_box.get("1.0", "end")
    assert "init=slow" in output_text


def test_reference_button_opens_reference_window(app):
    window = app._on_reference_clicked()
    try:
        window.update()
        assert "Pino 8" in window.textbox.get("1.0", "end")
    finally:
        window.destroy()


def test_connect_worker_in_simulated_mode_updates_status_and_output(app):
    app.sim_var.set(True)
    app.module_var.set("motor")

    app._connect_worker()
    app.update()
    app._poll_queues()

    assert app.status_label.cget("text") == "Conectado"
    output_text = app.output_box.get("1.0", "end")
    assert "KWP2000" in output_text
    for button in app.action_buttons:
        assert button.cget("state") == "normal"


def test_connect_worker_uses_correct_module_address(app):
    app.sim_var.set(True)
    app.module_var.set("alarme")

    app._connect_worker()
    app.update()
    app._poll_queues()

    output_text = app.output_box.get("1.0", "end")
    assert "alarme" in output_text


def test_read_dtcs_worker_populates_dtc_table(app):
    app.sim_var.set(True)
    app.module_var.set("motor")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._read_dtcs_worker()
    app._poll_queues()

    rows = app.dtc_table.get_children()
    assert len(rows) == 1
    assert app.dtc_table.item(rows[0], "values") == (
        "P0300",
        "0x08",
        "Falha de ignicao detectada (multiplos cilindros ou aleatoria)",
    )
    output_text = app.output_box.get("1.0", "end")
    assert "1 DTC" in output_text


def test_clear_then_read_dtcs_worker_empties_dtc_table(app):
    app.sim_var.set(True)
    app.module_var.set("motor")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._clear_dtcs_worker()
    app._poll_queues()
    app._read_dtcs_worker()
    app._poll_queues()

    assert app.dtc_table.get_children() == ()
    output_text = app.output_box.get("1.0", "end")
    assert "Nenhum DTC encontrado" in output_text


def test_toggle_traffic_hides_and_shows_traffic_frame(app):
    assert app.show_traffic_var.get() is True
    assert app.traffic_frame.winfo_manager() == "pack"

    app.show_traffic_var.set(False)
    app._on_toggle_traffic()
    assert app.traffic_frame.winfo_manager() == ""

    app.show_traffic_var.set(True)
    app._on_toggle_traffic()
    assert app.traffic_frame.winfo_manager() == "pack"


def test_scan_all_worker_reports_all_modules(app):
    app.sim_var.set(True)

    app._scan_all_worker()
    app._poll_queues()

    output_text = app.output_box.get("1.0", "end")
    assert "motor: KWP2000" in output_text
    assert "alarme: KWP2000" in output_text
    assert "imobilizador: KWP2000" in output_text
    assert "ASTRA-SIM-ECU" in output_text


def test_maybe_send_keepalive_sends_tester_present_when_idle(app):
    import time

    from gui.app import KEEPALIVE_IDLE_SECONDS

    app.sim_var.set(True)
    app.module_var.set("motor")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._last_activity_at = time.monotonic() - KEEPALIVE_IDLE_SECONDS - 1
    app._keepalive_worker()  # chama direto (sincrono), sem passar pela thread real
    app._poll_queues()

    traffic_text = app.traffic_box.get("1.0", "end")
    assert "3E 00" in traffic_text


def test_maybe_send_keepalive_does_nothing_when_recently_active(app):
    import time

    app.sim_var.set(True)
    app.module_var.set("motor")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._last_activity_at = time.monotonic()
    app._maybe_send_keepalive()
    assert app._keepalive_in_flight is False


def test_pair_worker_reports_success(app):
    app.sim_var.set(True)
    app.module_var.set("alarme")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._pair_worker()
    app._poll_queues()

    output_text = app.output_box.get("1.0", "end")
    assert "Seed recebido: 12 34" in output_text
    assert "Key calculada" in output_text
    assert "Security Access concluido" in output_text
    assert "Pareamento concluido" in output_text
