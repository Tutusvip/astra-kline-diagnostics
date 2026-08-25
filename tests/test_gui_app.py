# As fixtures `app` (janela Tk compartilhada) e `_reset_app_state` (reset entre
# testes) vivem em conftest.py, para serem reaproveitadas por outros modulos de
# teste de GUI (ex.: tests/test_reference.py) sem recriar a janela.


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


def test_read_dtcs_worker_reports_fake_dtc(app):
    app.sim_var.set(True)
    app.module_var.set("motor")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._read_dtcs_worker()
    app._poll_queues()

    output_text = app.output_box.get("1.0", "end")
    assert "P0300" in output_text


def test_clear_then_read_dtcs_worker_reports_no_dtcs(app):
    app.sim_var.set(True)
    app.module_var.set("motor")
    app._connect_worker()
    app.update()
    app._poll_queues()

    app._clear_dtcs_worker()
    app._poll_queues()
    app._read_dtcs_worker()
    app._poll_queues()

    output_text = app.output_box.get("1.0", "end")
    assert "Nenhum DTC encontrado" in output_text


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
