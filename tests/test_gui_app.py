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
