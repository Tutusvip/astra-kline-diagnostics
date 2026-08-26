"""Ponto de entrada da GUI: python gui_main.py"""

import sys

from gui.app import AstraApp

# Identificador unico da aplicacao para o Windows. Sem isso, o Windows
# agrupa a janela sob o icone generico do processo (python.exe ou o proprio
# .exe sem essa identidade), o que atrapalha o icone/agrupamento correto na
# barra de tarefas e o comportamento de "fixar na barra de tarefas".
APP_USER_MODEL_ID = "AstraKLine.Diagnostics.GUI.1"


def _set_windows_app_user_model_id() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass  # falha aqui nao deve impedir a GUI de abrir


def main() -> None:
    _set_windows_app_user_model_id()
    app = AstraApp()
    app.mainloop()


if __name__ == "__main__":
    main()
