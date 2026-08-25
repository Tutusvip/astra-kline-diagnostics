from gui.app import MODULE_ADDRESSES, AstraApp


def _hidden_app() -> AstraApp:
    app = AstraApp()
    app.withdraw()
    return app


def test_connect_worker_in_simulated_mode_updates_status_and_output():
    app = _hidden_app()
    try:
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
    finally:
        app.destroy()


def test_connect_worker_uses_correct_module_address():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("alarme")

        app._connect_worker()
        app.update()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "alarme" in output_text
    finally:
        app.destroy()


def test_read_dtcs_worker_reports_fake_dtc():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("motor")
        app._connect_worker()
        app.update()
        app._poll_queues()

        app._read_dtcs_worker()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "P0300" in output_text
    finally:
        app.destroy()


def test_clear_then_read_dtcs_worker_reports_no_dtcs():
    app = _hidden_app()
    try:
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
    finally:
        app.destroy()


def test_pair_worker_reports_success():
    app = _hidden_app()
    try:
        app.sim_var.set(True)
        app.module_var.set("alarme")
        app._connect_worker()
        app.update()
        app._poll_queues()

        app._pair_worker()
        app._poll_queues()

        output_text = app.output_box.get("1.0", "end")
        assert "Security Access concluido" in output_text
        assert "Pareamento concluido" in output_text
    finally:
        app.destroy()
